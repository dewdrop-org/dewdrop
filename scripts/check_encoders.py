"""Standalone encoder-only tests. No Dew program or compiler backend is built."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile

from generate_encoder_catalogs import FIELD, FORM, Form, Operand
from check_wasm_leb import check_wasm_leb
from check_native_encoder_corpus import load_corpus, match_known_answers
from check_typed_encoders import check_typed_encoders


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "encoders" / "tables"
ARTIFACTS = ROOT / "build" / "encoders"
CASE = struct.Struct("<IBBB")


def run(*args, env=None, stdin=None):
    result = subprocess.run(args, cwd=ROOT, input=stdin, env=env, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"{args}: {result.stderr.decode()}\n{result.stdout.decode()}")
    return result.stdout


def read_catalog(path):
    data = path.read_bytes()
    count = struct.unpack_from("<I", data, 4)[0]
    for offset, in struct.iter_unpack("<I", data[8 : 8 + 4 * count]):
        name_len, width, argc, value, fixed = FORM.unpack_from(data, offset)
        cursor = offset + FORM.size
        name = data[cursor : cursor + name_len].decode()
        cursor += name_len
        fields = []
        for _ in range(argc):
            size, forbid, mask, bad = FIELD.unpack_from(data, cursor)
            cursor += FIELD.size
            fields.append(Operand(data[cursor : cursor + size].decode(), mask, bad if forbid else None))
            cursor += size
        yield Form(name, width, value, fixed, tuple(fields))


def encode_case(index, operands=(), expected=b"", imm=b""):
    return CASE.pack(index, len(expected), len(operands), len(imm)) + b"".join(
        struct.pack("<Q", operand) for operand in operands
    ) + imm + expected


def uleb(value):
    chunks = [value & 127]
    while value > 127:
        value //= 128
        chunks.append(value & 127)
    return bytes(chunk | (128 if i < len(chunks) - 1 else 0) for i, chunk in enumerate(chunks))


def opcode(form):
    return bytes([form.fixed]) + uleb(form.value) if form.fixed else bytes([form.value])


def baseline_cases(forms, stream):
    """Exercise every bit of every field, combinations, overflow, and forbidden values."""
    rng = random.Random(0xD3)
    count = 0
    for index, form in enumerate(forms):
        if not form.width:
            for imm in (b"", b"\x00", b"\x80\x01", b"\xff" * 16):
                stream.write(encode_case(index, expected=opcode(form) + imm, imm=imm))
                count += 1
            stream.write(encode_case(index))  # Machine encoder rejects Wasm forms.
            count += 1
            continue
        positions = [[bit for bit in range(32) if field.mask >> bit & 1] for field in form.fields]
        maxima = [(1 << len(bits)) - 1 for bits in positions]
        zeros = [1 if field.forbidden == 0 else 0 for field in form.fields]
        ones = [maximum - (maximum == field.forbidden) for maximum, field in zip(maxima, form.fields)]
        vectors = {tuple(zeros), tuple(ones)}
        for field_index, maximum in enumerate(maxima):
            field = form.fields[field_index]
            for operand in [maximum, *[1 << bit for bit in range(len(positions[field_index]))]]:
                if operand == field.forbidden:
                    continue
                for base in (zeros, ones):
                    inputs = base.copy()
                    inputs[field_index] = operand
                    vectors.add(tuple(inputs))
            invalid = zeros.copy()
            invalid[field_index] = maximum + 1
            stream.write(encode_case(index, invalid))
            count += 1
            if field.forbidden is not None:
                invalid[field_index] = field.forbidden
                stream.write(encode_case(index, invalid))
                count += 1
        for _ in range(32):
            values = [rng.randrange(maximum + 1) for maximum in maxima]
            values = [zeros[i] if value == form.fields[i].forbidden else value for i, value in enumerate(values)]
            vectors.add(tuple(values))
        for vector in sorted(vectors):
            append_word(stream, index, form, vector, positions)
        count += len(vectors)
        stream.write(encode_case(index, (*zeros, 0)))
        count += 1
    return count


def append_word(stream, index, form, operands, positions):
    packed = sum(1 << stored for value, bits in zip(operands, positions)
                 for logical, stored in enumerate(bits) if value >> logical & 1)
    stream.write(encode_case(index, operands, (form.value | packed).to_bytes(form.width, "little")))


def compile_assembly(args, directory, triple, name, text, features=()):
    assembly = directory / (name + ".s")
    obj = directory / (name + ".o")
    binary = directory / (name + ".bin")
    assembly.write_text(text)
    run(args.llvm_mc, f"-triple={triple}", *features, "-filetype=obj", assembly, "-o", obj)
    run(args.llvm_objcopy, "--only-section=.text", "-O", "binary", obj, binary)
    return binary


def aarch64_matrix():
    rng = random.Random(505)
    for _ in range(640):
        dst, left, right = rng.sample(range(31), 3)
        wide = rng.randrange(2)
        integer = "x" if wide else "w"
        lane = rng.randrange(4)
        vector = "bhsd"[lane]
        for mnemonic in ("add", "sub"):
            imm = rng.choice((0, 1, 2048, 4094, 4095, rng.randrange(4096)))
            shift = rng.randrange(2)
            code = f"{mnemonic} {integer}{dst}, {integer}{left}, #{imm}, lsl #{12 * shift}"
            yield mnemonic + "_addsub_imm", code, dict(sf=wide, sh=shift, imm12=imm, Rn=left, Rd=dst)
        shift = rng.randrange(4)
        kind = ("lsl", "lsr", "asr", "ror")[shift]
        amount = rng.randrange(64 if wide else 32)
        yield "eor_log_shift", f"eor {integer}{dst}, {integer}{left}, {integer}{right}, {kind} #{amount}", dict(
            sf=wide, shift=shift, Rm=right, imm6=amount, Rn=left, Rd=dst)
        floating = "d" if wide else "s"
        yield "fadd_float", f"fadd {floating}{dst}, {floating}{left}, {floating}{right}", dict(
            ftype=wide, Rm=right, Rn=left, Rd=dst)
        yield "aese_advsimd", f"aese v{dst}.16b, v{left}.16b", dict(Rd=dst, Rn=left)
        yield "crc32", f"crc32x w{dst}, w{left}, x{right}", dict(sf=1, sz=3, Rm=right, Rn=left, Rd=dst)
        yield "ldadd", f"ldaddal w{right}, w{dst}, [x{left}]", dict(A=1, R=1, Rs=right, Rn=left, Rt=dst)
        yield "add_z_zz", f"add z{dst}.{vector}, z{left}.{vector}, z{right}.{vector}", dict(
            size=lane, Zm=right, Zn=left, Zd=dst)
        pred = rng.randrange(16)
        yield "ptrue_p_s", f"ptrue p{pred}.{vector}", dict(size=lane, pattern=31, Pd=pred)


def riscv_matrix():
    rng = random.Random(506)
    for _ in range(640):
        dst, left, right = rng.sample(range(1, 32), 3)
        for form, mnemonic in (("rv_i:add", "add"), ("rv_m:mul", "mul"), ("rv_zbb:andn", "andn")):
            yield form, f"{mnemonic} x{dst}, x{left}, x{right}", dict(rd=dst, rs1=left, rs2=right)
        imm = rng.choice((-2048, -1, 0, 1, 2047, rng.randrange(-2048, 2048)))
        yield "rv_i:addi", f"addi x{dst}, x{left}, {imm}", dict(rd=dst, rs1=left, imm12=imm & 4095)
        yield "rv64_i:ld", f"ld x{dst}, {imm}(x{left})", dict(rd=dst, rs1=left, imm12=imm & 4095)
        yield "rv_a:amoadd.w", f"amoadd.w.aqrl x{dst}, x{right}, (x{left})", dict(
            rd=dst, rs1=left, rs2=right, aq=1, rl=1)
        rm = rng.randrange(5)
        token = ("rne", "rtz", "rdn", "rup", "rmm")[rm]
        for arch, ty in (("rv_f", "s"), ("rv_d", "d")):
            mnemonic = "fadd." + ty
            yield f"{arch}:{mnemonic}", f"{mnemonic} f{dst}, f{left}, f{right}, {token}", dict(
                fd=dst, fs1=left, fs2=right, rm=rm)
        yield "rv_zicsr:csrrw", f"csrrw x{dst}, 0x340, x{left}", dict(rd=dst, rs1=left, csr=0x340)
        yield "rv_v:vadd.vv", f"vadd.vv v{dst}, v{left}, v{right}", dict(vm=1, vs2=left, vs1=right, vd=dst)
        yield "rv_c:c.add", f"c.add x{dst}, x{right}", dict(rd_rs1_n0=dst, c_rs2_n0=right)
        target, base = rng.randrange(8), rng.randrange(8)
        disp = rng.randrange(32) * 8
        yield "rv64_c:c.ld", f"c.ld x{target + 8}, {disp}(x{base + 8})", dict(
            rd_p=target, rs1_p=base, c_uimm8lo=disp >> 6, c_uimm8hi=(disp >> 3) & 7)


def match_assembly(args, directory, name, forms, stream):
    if name == "aarch64":
        triple, matrix = name, list(aarch64_matrix())
        prefix, features = ".text\n", ("-mattr=+aes,+crc,+lse,+sve",)
    else:
        triple, matrix = "riscv64", list(riscv_matrix())
        # Enable C for explicit compressed forms while keeping ordinary forms uncompressed.
        prefix, features = ".text\n.option norelax\n.option norvc\n", (
            "-mattr=+m,+a,+f,+d,+c,+v,+zbb,+zicsr",
        )
    def line(key, assembly):
        if name == "riscv" and ":c." in key:
            return f".option rvc\n{assembly}\n.option norvc"
        return assembly
    instructions = (line(key, asm) for key, asm, _ in matrix)
    raw = compile_assembly(args, directory, triple, name + "-matrix", prefix + "\n".join(instructions) + "\n",
                           features).read_bytes()
    catalog = {form.name: (index, form) for index, form in enumerate(forms)}
    offset = 0
    for key, _, operands in matrix:
        index, form = catalog[key]
        if set(operands) != {field.name for field in form.fields}:
            raise ValueError(f"{key}: matrix fields do not match catalog")
        here = raw[offset : offset + form.width]
        stream.write(encode_case(index, [operands[field.name] for field in form.fields], here))
        offset += form.width
    if offset != len(raw):
        raise ValueError(f"{name}: unexpected assembler length")
    return len(matrix), {key for key, _, _ in matrix}


def read_uleb(data, offset):
    result = 0
    shift = 0
    while True:
        value = data[offset]
        offset += 1
        result |= (value & 127) << shift
        if value < 128:
            return result, offset
        shift += 7


def first_instruction(module):
    offset = 8
    while offset < len(module):
        section = module[offset]
        size, start = read_uleb(module, offset + 1)
        if section == 10:
            _, cursor = read_uleb(module, start)
            length, cursor = read_uleb(module, cursor)
            end = cursor + length
            locals_count, cursor = read_uleb(module, cursor)
            if locals_count != 0:
                raise ValueError("oracle fixture unexpectedly declared locals")
            return module[cursor : end - 1]
        offset = start + size
    raise ValueError("oracle encoding did not contain a code section")


def wasm_asm(name):
    if ":" in name:
        return "select (result i32)" if name.startswith("select:") else None
    type_index = {"struct": 0, "array": 1}
    base = name.split(".")[0]
    if base in type_index:
        idx = type_index[base]
        if name in ("array.len",):
            return name
        if name.startswith("struct.get") or name == "struct.set":
            return f"{name} {idx} 0"
        if name in ("array.new_fixed", "array.new_elem", "array.new_data", "array.init_data", "array.init_elem"):
            return f"{name} {idx} 0"
        if name == "array.copy":
            return f"{name} {idx} {idx}"
        return f"{name} {idx}"
    if name in ("ref.test", "ref.cast"):
        return f"{name} (ref eq)"
    if name in ("ref.test_null", "ref.cast_null"):
        return f"{name.removesuffix('_null')} (ref null eq)"
    if name == "ref.null":
        return "ref.null any"
    if name in ("br_on_cast", "br_on_cast_fail"):
        return f"{name} 0 anyref (ref eq)"
    if name in ("i32.const", "i64.const"):
        return f"{name} -624485"
    if name in ("f32.const", "f64.const"):
        return f"{name} 1.5"
    if name == "v128.const":
        return "v128.const i32x4 0 1 2 3"
    if name == "i8x16.shuffle":
        return f"{name} " + " ".join(map(str, range(16)))
    if name.endswith("_lane") or re.search(r'\.extract_lane_[su]$', name):
        return f"{name} 0"
    if name in ("block", "loop", "if"):
        return f"{name} end"
    if name in ("br_table", "br", "br_if", "call", "return_call", "ref.func", "call_ref", "return_call_ref",
                "br_on_null", "br_on_non_null", "local.get", "local.set", "local.tee", "global.get",
                "global.set", "table.get", "table.set", "table.grow", "table.size", "table.fill",
                "data.drop", "elem.drop", "memory.init", "throw", "rethrow"):
        return f"{name} 0"
    if name in ("call_indirect", "return_call_indirect"):
        return f"{name} (type 2)"
    if name in ("table.init", "table.copy"):
        return f"{name} 0 0"
    return name


def reference_wasm(args, forms, stream):
    """Use wasm-tools, independent of the WABT table, for its supported spellings."""
    sections = {
        "block": ("block end", 0, 2),
        "loop": ("loop end", 0, 2),
        "if": ("if else nop end", 0, 2),
        "else": ("if else nop end", 2, 3),
        "end": ("block end", 2, 3),
        "try": ("try catch 0 end", 0, 2),
        "catch": ("try catch 0 end", 2, 4),
        "catch_all": ("try catch_all end", 2, 3),
        "delegate": ("try delegate 0", 2, 4),
        "try_table": ("try_table end", 0, 3),
    }

    def assemble(pair):
        index, form = pair
        assembly, start, end = sections.get(form.name, (wasm_asm(form.name), 0, None))
        if not assembly:
            return None
        wat = f"(module (type (struct (field i32))) (type (array (mut i32))) (type (func)) (tag (type 2)) (func {assembly}))"
        result = subprocess.run(
            [args.wasm_tools, "parse", "-"], input=wat.encode(), capture_output=True
        )
        if result.returncode:
            return None
        expected = first_instruction(result.stdout)[start:end]
        prefix_len = len(opcode(form))
        if len(expected) < prefix_len:
            return None
        return encode_case(index, expected=expected, imm=expected[prefix_len:])

    count = 0
    uncovered = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for form, result in zip(forms, pool.map(assemble, enumerate(forms))):
            if result is not None:
                stream.write(result)
                count += 1
            else:
                uncovered.append(form.name)
    if uncovered:
        raise ValueError(f"wasm-tools could not check these operands: {', '.join(uncovered)}")
    return count


def x86_assembly():
    names64 = ("rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi", *[f"r{i}" for i in range(8, 16)])
    names32 = ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi", *[f"r{i}d" for i in range(8, 16)])
    yield ".text"
    for left in range(16):
        for right in range(16):
            for suffix, registers in (("l", names32), ("q", names64)):
                for mnemonic in ("add", "sub", "and", "or", "xor", "cmp", "imul", "mov", "adc", "sbb"):
                    yield f"{mnemonic}{suffix} %{registers[left]}, %{registers[right]}"
                for mnemonic in ("cmovne", "bt", "bsf", "bsr", "xadd"):
                    yield f"{mnemonic}{suffix} %{registers[left]}, %{registers[right]}"
            for mnemonic in ("paddd", "pxor", "psubb", "pcmpeqd", "addps", "addsd", "sqrtsd", "movaps"):
                yield f"{mnemonic} %xmm{left}, %xmm{right}"
            yield f"vpaddd %ymm{left}, %ymm{right}, %ymm{(left + right) % 16}"
            yield f"vpxord %zmm{left + 16}, %zmm{right}, %zmm{(left + right) % 32} {{%k3}}{{z}}"
            yield f"movq -129(%{names64[left]},%r10,4), %{names64[right]}"
            yield f"movq %{names64[right]}, 127(%{names64[left]},%r11,2)"


def check_wasm_sections(args, directory):
    wat = r'''(module
      (type (func (param i32) (result i64)))
      (type (func))
      (import "env" "log" (func (type 1)))
      (func (type 1)
        i32.const 0
        i32.const 0
        i32.const 1
        memory.init 0
        data.drop 0)
      (table 1 funcref)
      (memory 1 2)
      (tag (type 1))
      (global i32 (i32.const -1))
      (export "boot" (func 1))
      (start 1)
      (elem (i32.const 0) func 1)
      (data "abc")
      (@custom "pre" (before first) "\fe\cd")
    '''
    for size in (127, 128, 16383, 16384):
        wat += f'(@custom "post" (after data) "{"a" * (size - 5)}")\n'
    path = directory / "wasm-sections.wasm"
    expected = run(args.wasm_tools, "parse", "-", stdin=(wat + ")").encode())
    if path.read_bytes() != expected:
        raise AssertionError("Wasm full module framing differs from wasm-tools")
    run(args.wasm_tools, "validate", path)
    return "Wasm module: all 13 standard section types and custom section length boundaries matched wasm-tools"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--goose", default="goose")
    parser.add_argument("--llvm-mc", default="llvm-mc")
    parser.add_argument("--llvm-objcopy", default="llvm-objcopy")
    parser.add_argument("--wasm-tools", default="wasm-tools")
    parser.add_argument("--wasm-validate", default="wasm-validate")
    parser.add_argument("--cargo", default="cargo")
    args = parser.parse_args()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    report = []
    native_corpus = load_corpus(TABLES / "native-llvm-known-answers.json.gz")
    with tempfile.TemporaryDirectory(prefix="dew-encoders-", dir=ARTIFACTS) as path:
        directory = Path(path)
        catalog_runner = directory / "catalog-check"
        scalar_runner = directory / "scalar-check"
        run(args.goose, "build", "compiler/check_encoder_catalogs.goose", "-O2", "-o", catalog_runner)
        run(args.goose, "build", "compiler/check_encoders.goose", "-O2", "-o", scalar_runner)
        run(scalar_runner, directory)
        for arch, triple, flags in (
            ("x86", "x86_64", ()),
            ("riscv", "riscv64", ("-mattr=+m,-c",)),
            ("aarch64", "aarch64", ()),
        ):
            source = ROOT / "fixtures" / "encoders" / f"{arch}.s"
            expected = compile_assembly(args, directory, triple, f"{arch}-scalar", source.read_text(), flags)
            if expected.read_bytes() != (directory / f"{arch}.bin").read_bytes():
                raise AssertionError(f"{arch} scalar encodings differ from assembly")
        run(args.wasm_validate, directory / "encoder.wasm")
        report.append(check_wasm_sections(args, directory))
        report += check_typed_encoders(args, directory, run, compile_assembly)
        wasm_text = """(module (memory 0) (memory i64 0) (func
            i64.const -9223372036854775808
            f32.const 1.5
            f64.const -0.0
            ref.null eq
            i64.load 1 offset=4294967296 align=8
            v128.const i32x4 0 1 2 3
            i8x16.shuffle 31 15 30 14 29 13 28 12 27 11 26 10 25 9 24 8))"""
        immediate_expected = first_instruction(run(args.wasm_tools, "parse", "-", stdin=wasm_text.encode()))
        if (directory / "wasm-immediates.bin").read_bytes() != immediate_expected:
            raise AssertionError("Wasm numeric, heap, memory64 or SIMD immediate differed from wasm-tools")
        report.append(check_wasm_leb(args, directory, run, first_instruction))
        for name in ("aarch64", "riscv", "wasm"):
            path = TABLES / (name + ".dec")
            forms = list(read_catalog(path))
            if len(forms) < {"aarch64": 3500, "riscv": 1000, "wasm": 570}[name]:
                raise AssertionError(f"unexpected loss of {name} opcode coverage")
            cases = directory / (name + ".cases")
            with cases.open("wb") as stream:
                count = baseline_cases(forms, stream)
                if name == "wasm":
                    oracle = reference_wasm(args, forms, stream)
                else:
                    oracle, live_forms = match_assembly(args, directory, name, forms, stream)
                    message, distinct, matched = match_known_answers(
                        name, native_corpus, forms, stream, encode_case, live_forms, ARTIFACTS
                    )
                    minimum_forms, minimum_vectors = {"aarch64": (3290, 24158), "riscv": (895, 3475)}[name]
                    if distinct < minimum_forms or matched < minimum_vectors:
                        raise AssertionError(f"{name} LLVM corpus coverage unexpectedly low: {message}")
                    report.append(message)
            verified = run(catalog_runner, path, cases).decode().strip()
            report.append(f"{name}: {verified}; {count} field/opcode cases and {oracle} explicit-operand assembly cases")
        oracle_path = compile_assembly(args, directory, "x86_64", "x86-matrix", "\n".join(x86_assembly()) + "\n")
        corpus = directory / "x86.csv"
        corpus.write_bytes(gzip.decompress((TABLES / "x86-known-answers.csv.gz").read_bytes()))
        x64_corpus = directory / "llvm-x64.tsv"
        x64_corpus.write_text("".join(
            f"{hexadecimal}\t{mnemonic}\t{source}\n"
            for mnemonic, hexadecimal, source in native_corpus["vectors"]["x86_64"]
        ))
        env = dict(os.environ, CARGO_TARGET_DIR=str(ARTIFACTS / "cargo"),
                   DEWDROP_X64_LLVM_CORPUS=str(x64_corpus),
                   DEWDROP_X64_LLVM_GAPS=str(ARTIFACTS / "x86-64-unverified-llvm-vectors.tsv"),
                   DEWDROP_X86_CORPUS=str(corpus), DEWDROP_X86_ORACLE=str(oracle_path))
        cargo = Path(args.cargo)
        if cargo.is_absolute() and (cargo.parent / "rustc").is_file():
            env["PATH"] = str(cargo.parent) + os.pathsep + env.get("PATH", "")
        rust = run(args.cargo, "test", "--locked", "--manifest-path", "encoders/x86_full/Cargo.toml", "--",
                   "--nocapture", env=env)
        report += [line for line in rust.decode().splitlines() if line.startswith(("x86:", "x86-64:", "x86-64 LLVM corpus:"))]
    report += ["Standalone Wasm module validated; handwritten scalar fixtures matched LLVM.",
               "Wasm signed LEB, float bits, heap type, memory64, and SIMD immediates matched wasm-tools."]
    assembler = run(args.llvm_mc, "--version").decode().splitlines()[1].strip()
    wasm_tools = run(args.wasm_tools, "--version").decode().strip()
    result = "\n".join([assembler, wasm_tools, "", *report]) + "\n"
    (ARTIFACTS / "encoder-report.txt").write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
