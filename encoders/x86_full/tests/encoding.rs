use dewdrop_x86_encoder::{Code, Instruction, MemoryOperand, Register, Writer};
use iced_x86::{Decoder, DecoderOptions};
use std::collections::HashSet;
use std::fs::File;
use std::io::{BufRead, BufReader};

const IP: u64 = 0x1234_5678_9abc_def0;

fn hex(text: &str) -> Vec<u8> {
    let digits: Vec<_> = text
        .bytes()
        .filter(|digit| !digit.is_ascii_whitespace())
        .collect();
    assert_eq!(digits.len() % 2, 0);
    digits
        .chunks_exact(2)
        .map(|pair| {
            let high = char::from(pair[0]).to_digit(16).expect("high nibble");
            let low = char::from(pair[1]).to_digit(16).expect("low nibble");
            ((high << 4) | low) as u8
        })
        .collect()
}

#[test]
fn constructed_operands_and_atomic_failure() {
    let mut writer = Writer::new(64).unwrap();
    let mut result = Vec::new();
    let operand =
        MemoryOperand::with_base_index_scale_displ_size(Register::R13, Register::R10, 4, -128, 1);
    for instruction in [
        Instruction::with2(Code::Mov_r64_rm64, Register::R15, operand).unwrap(),
        Instruction::with3(
            Code::VEX_Vpaddd_ymm_ymm_ymmm256,
            Register::YMM11,
            Register::YMM12,
            Register::YMM13,
        )
        .unwrap(),
        Instruction::with_branch(Code::Jne_rel32_64, IP + 4096).unwrap(),
    ] {
        let start = result.len();
        writer.write(&instruction, IP, &mut result).unwrap();
        assert_eq!(
            Decoder::with_ip(64, &result[start..], IP, DecoderOptions::NONE)
                .decode()
                .code(),
            instruction.code()
        );
    }
    let previous = result.clone();
    let far = Instruction::with_branch(Code::Jne_rel8_64, IP + 4096).unwrap();
    assert!(writer.write(&far, IP, &mut result).is_err());
    assert!(writer
        .write(&Instruction::default(), IP, &mut result)
        .is_err());
    assert_eq!(previous, result);
    assert!(Writer::new(48).is_err());
}

#[test]
fn pinned_known_answers() {
    let path = std::env::var("DEWDROP_X86_CORPUS").expect("provide the extracted x86 fixture");
    let file = BufReader::new(File::open(path).unwrap());
    let mut writers = [
        Writer::new(16).unwrap(),
        Writer::new(32).unwrap(),
        Writer::new(64).unwrap(),
    ];
    let mut output = Vec::new();
    let mut instructions = [0; 3];
    let mut covered = HashSet::new();
    let mut x64_covered = HashSet::new();
    for (index, row) in file.lines().enumerate() {
        let row = row.unwrap();
        let mut fields = row.split(',');
        let bitness: u32 = fields.next().unwrap().parse().unwrap();
        let mode = match bitness {
            16 => 0,
            32 => 1,
            64 => 2,
            _ => panic!("invalid fixture mode"),
        };
        let input = hex(fields.next().unwrap());
        let form = fields.next().unwrap();
        let expected = hex(fields.next().unwrap());
        assert!(fields.next().is_none());
        let mut decoder = Decoder::with_ip(bitness, &input, IP, DecoderOptions::NONE);
        let instruction = decoder.decode();
        assert!(
            !instruction.is_invalid() && !decoder.can_decode(),
            "row {}",
            index + 1
        );
        assert_eq!(
            format!("{:?}", instruction.code()),
            form,
            "row {}",
            index + 1
        );
        output.clear();
        writers[mode]
            .write(&instruction, IP, &mut output)
            .unwrap_or_else(|error| panic!("row {} {form}: {error}", index + 1));
        assert_eq!(output, expected, "row {} {form}", index + 1);
        covered.insert(instruction.code());
        if bitness == 64 {
            x64_covered.insert(instruction.code());
        }
        instructions[mode] += 1;
    }
    let supported = writers[2].forms().count();
    assert!(instructions[2] > 20_000 && covered.len() > 2_500);
    println!("x86: {} known answers {:?}; {} distinct forms tested, {} in x86-64; {supported} x86-64 forms exposed",
             instructions.iter().sum::<usize>(), instructions, covered.len(), x64_covered.len());
}

#[test]
fn independent_assembler_matrix() {
    let path = std::env::var("DEWDROP_X86_ORACLE").expect("provide LLVM-assembled bytes");
    let encoded = std::fs::read(path).unwrap();
    let mut decoder = Decoder::with_ip(64, &encoded, IP, DecoderOptions::NONE);
    let mut writer = Writer::new(64).unwrap();
    let mut out = Vec::new();
    let mut cases = 0;
    while decoder.can_decode() {
        let start = decoder.position();
        let instruction = decoder.decode();
        assert!(
            !instruction.is_invalid(),
            "LLVM instruction at byte {start}"
        );
        out.clear();
        writer
            .write(&instruction, instruction.ip(), &mut out)
            .unwrap();
        assert_eq!(
            out,
            encoded[start..decoder.position()],
            "LLVM instruction at byte {start}, {:?}",
            instruction.code()
        );
        cases += 1;
    }
    assert!(cases > 10_000);
    println!("x86-64: {cases} independent LLVM instructions");
}

#[test]
fn llvm_known_answers_64() {
    use std::fmt::Write;
    let path = std::env::var("DEWDROP_X64_LLVM_CORPUS").expect("provide pinned LLVM corpus");
    let gaps = std::env::var("DEWDROP_X64_LLVM_GAPS").expect("provide a diagnostic output path");
    let rows = BufReader::new(File::open(path).unwrap());
    let mut writer = Writer::new(64).unwrap();
    let mut out = Vec::new();
    let mut exact = 0;
    let mut canonical = 0;
    let mut undecoded = 0;
    let mut unverified = 0;
    let mut exact_forms = HashSet::new();
    let mut failures = String::new();
    for row in rows.lines() {
        let row = row.unwrap();
        let mut parts = row.splitn(3, '\t');
        let bytes = hex(parts.next().unwrap());
        let _mnemonic = parts.next().unwrap();
        let _source = parts.next().unwrap();
        let mut decoder = Decoder::with_ip(64, &bytes, IP, DecoderOptions::NONE);
        let mut original = decoder.decode();
        if original.is_invalid() || decoder.can_decode() {
            undecoded += 1;
            writeln!(failures, "decode\t{row}").unwrap();
            continue;
        }
        out.clear();
        if writer.write(&original, IP, &mut out).is_err() {
            unverified += 1;
            writeln!(failures, "encode\t{row}").unwrap();
            continue;
        }
        if out == bytes {
            exact += 1;
            exact_forms.insert(original.code());
            continue;
        }
        let mut emitted = Decoder::with_ip(64, &out, IP, DecoderOptions::NONE).decode();
        original.set_memory_displ_size(0);
        emitted.set_memory_displ_size(0);
        if original == emitted {
            canonical += 1;
        } else {
            unverified += 1;
            writeln!(failures, "canonicalization\t{row}").unwrap();
        }
    }
    std::fs::write(&gaps, failures).unwrap();
    println!(
        "x86-64 LLVM corpus: {exact} byte-identical vectors across {} forms, {canonical} equivalent canonical encodings, {undecoded} outside decoder coverage, {unverified} other unverified",
        exact_forms.len()
    );
    assert_eq!(unverified, 0, "inspect {gaps} for encoder mismatches");
    assert!(exact >= 56_941 && exact_forms.len() >= 3_838);
}
