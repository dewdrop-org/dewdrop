struct Field { name: i64, width: i64, offset: i64 }
struct Layout {
    name: i64, size: i64, alignment: i64, first: i64, count: i64
}
struct Root { name: i64, layout: i64, capacity: i64 }
struct Signature {
    name: i64, parameter_count: i64, parameter_types: i64[6],
    parameter_names: i64[6], result: i64, kind: i64,
    body: i64, body_end: i64, runtime_name: const u8[:], specialization: i64 = -1, recursive_entry: bool = false,
    value_variant: i64 = -1,
    owner: i64 = -1, receiver: bool = false, parameter_mask: i64 = 63,
    parameter_regions: u32[6] = [0; 6],
    raw_op: i64 = 0,
    import_module: const u8[:] = "", import_field: const u8[:] = ""
}
struct Value { ty: i64, block_id: i64, definition: i64 }
// Nitrous-style opcode and three role-dependent words. Single inputs are
// inline in c, binary inputs in c and b. Calls and raw stores use c as a side
// operand index. Jumps use b and c for their edge argument range.
struct InstructionNode { op: u8, count: u8, pad 2, a: u32, b: u32, c: u32 }
struct InstructionInfo { result: i32, source: i64 }
struct BasicBlock { first: i64 = -1, end: i64 = -1, phi_first: i64 = 0, phi_count: i64 = 0, inbound: i64 = 0 }
struct Binding { name: i64, value: i64, mutable: bool, previous: i64 = -1 }
struct Loop { header: i64, leave: i64, bindings: i64 }
struct Snapshot { first: i64, count: i64 }

let Int = 1;
let Array = 2;
let Bool = 3;
let CodePage = 4;
let CodeLease = 5;
let Unit = 6;
let Signed = 7;
let UInt64 = 8;
let Int64 = 9;
let Float32 = 10;
let Float64 = 11;
let StringType = 12;
let ByteType = 13;
let ByteAddressType = 14;
let RecordAddressType = 15;
let Vector4 = 16;
let RawVector = 17;
let I8Vector = 18;
let U8Vector = 19;
let I16Vector = 20;
let U16Vector = 21;
let I32Vector = 22;
let I64Vector = 23;
let U64Vector = 24;
let F16Vector = 25;
let F32Vector = 26;
let F64Vector = 27;
let ArrayRefBase = 50;
let CompositeBase = 100;
let ReferenceBase = 10000;
let ByteArrayBase = 20000;
let FixedArrayBase = 1 << 32;
let ArrayBorrowBase = 1 << 40;

struct ConstDecl {
    name: i64, type_syntax: i64, rhs_start: i64, rhs_end: i64,
    ty: i64 = 0, bits: u64 = 0, blob_start: i64 = -1, blob_len: i64 = 0,
    align8: bool = false, data_offset: i64 = -1
}
var const_decls: ConstDecl[>..] = [];
var const_blobs: u8[>..] = [];

let Runtime = 0;
let Host = 1;
let HostCallback = 2;
let Private = 3;
let Export = 4;
let Callback = 5;
let Public = 6;

let Constant = 1;
let Parameter = 2;
let Call = 3;
let Add = 4;
let Subtract = 5;
let Multiply = 6;
let Equal = 7;
let NotEqual = 8;
let Less = 9;
let LessEqual = 10;
let Greater = 11;
let GreaterEqual = 12;
let Jump = 13;
let Branch = 14;
let Return = 15;
let BitAnd = 16;
let ShiftLeft = 17;
let ShiftRight = 18;
let Rebrand = 19;
let RecordAddress = 20;
let RootCheck = 21;
let Unreachable = 22;
let BitOr = 23;
let BitXor = 24;
let Divide = 25;
let Remainder = 26;
let Negate = 27;
let CheckNonZero = 28;
let CheckDivisionOverflow = 29;
let DataAddress = 30;
let CheckNull = 31;
let CheckBounds = 32;
let Load32 = 33;
let ByteAddress = 34;
let Load8 = 35;
let Load16 = 36;
let Load64 = 37;
let Store8 = 38;
let Store16 = 39;
let Store32 = 40;
let Store64 = 41;
let ExtractLow32 = 42;
let ExtractHigh32 = 43;
let Join64 = 44;
let Float32FromBits = 45;
let IsNull = 46;
let CheckTrue = 47;
let ObjectAlloc = 48;
let SlotLoad = 49;
let SlotStore = 50;
let ShiftRightImmediate = 51;
let KeepLowBits = 52;
let VectorPack = 53;
let VectorSplat = 54;
let VectorExtract = 55;
let VectorSum = 56;
let VectorAdd = 57;
let VectorSub = 58;
let VectorMul = 59;
let VectorAnd = 60;
let VectorOr = 61;
let VectorXor = 62;
let ReduceBytes = 63;
let VectorReinterpret = 64;
let VectorReplace = 65;
let VectorDivide = 66;
let FailGuard = 67; // Lowering only. The reason is in a.
let DenseMatch = 68;

struct DenseMatchTable { count: i64, fallback: i64, cases: i64[16] }
var dense_match_tables: DenseMatchTable[>..<] = [];

fn vector_instruction(op: i64) -> bool {
    return (op >= VectorPack && op <= VectorXor) || (op >= VectorReinterpret && op <= VectorDivide);
}
fn vector_type(ty: i64) -> bool { return ty >= Vector4 && ty <= F64Vector; }
fn byte_reduction(op: i64) -> bool { return op == Add || op == BitAnd || op == BitOr || op == BitXor; }
fn byte_reduction_vector(op: i64) -> i64 {
    return match op { BitAnd => VectorAnd, BitOr => VectorOr, _ => VectorXor };
}
fn same_value_storage(left: i64, right: i64) -> bool {
    return left == right || (vector_type(left) && vector_type(right));
}
fn pooled_operands(op: i64) -> bool { return op == Call || memory_store(op) || op == VectorPack || op == ReduceBytes; }

fn memory_load(op: i64) -> bool { return op == Load8 || op == Load16 || op == Load32 || op == Load64; }
fn memory_store(op: i64) -> bool { return op >= Store8 && op <= Store64; }
fn memory_width(op: i64) -> i64 {
    return match op { Load8, Store8 => 1, Load16, Store16 => 2, Load32, Store32 => 4, _ => 8 };
}

fn float_type(ty: i64) -> bool { return ty == Float32 || ty == Float64; }
fn element_reference(ty: i64) -> bool { return ty > ArrayRefBase && ty < CompositeBase; }
fn borrowed_array(ty: i64) -> bool { return ty >= ArrayBorrowBase; }
fn array_reference(ty: i64) -> bool { return element_reference(ty) || borrowed_array(ty); }
fn wide_scalar(ty: i64) -> bool { return ty == UInt64 || ty == Int64 || ty == Float64 || array_reference(ty); }
fn signed_type(ty: i64) -> bool { return ty == Signed || ty == Int64; }
fn integer_type(ty: i64) -> bool { return ty == Int || ty == Signed || ty == UInt64 || ty == Int64 || ty == ByteType; }
fn byte_array(ty: i64) -> bool { return ty >= ByteArrayBase && ty < FixedArrayBase; }
fn fixed_array(ty: i64) -> bool { return ty >= FixedArrayBase && ty < ArrayBorrowBase; }
fn fixed_array_type(elem: i64, count: i64) -> i64 {
    if elem == ByteType { return ByteArrayBase + count; }
    return FixedArrayBase + (elem << 24) + count;
}
fn fixed_array_element(ty: i64) -> i64 {
    if byte_array(ty) { return ByteType; }
    if fixed_array(ty) { return (ty - FixedArrayBase) >> 24; }
    return 0;
}
fn fixed_array_length(ty: i64) -> i64 {
    if byte_array(ty) { return ty - ByteArrayBase; }
    if fixed_array(ty) { return (ty - FixedArrayBase) & 0xffffff; }
    return -1;
}
fn byte_sequence(ty: i64) -> bool { return ty == StringType || byte_array(ty); }
fn rodata_sequence(ty: i64) -> bool { return byte_sequence(ty) || fixed_array(ty); }
fn two_word(ty: i64) -> bool { return wide_scalar(ty) || rodata_sequence(ty); }
fn owner_reference(ty: i64) -> bool { return ty >= ReferenceBase && ty < ByteArrayBase; }

fn scalar_type(word: const u8[:]) -> i64 {
    return if word == "U32" || word == "u32" { Int }
           else if word == "I32" || word == "i32" { Signed }
           else if word == "U64" || word == "u64" { UInt64 }
           else if word == "I64" || word == "i64" { Int64 }
           else if word == "F32" || word == "f32" { Float32 }
           else if word == "F64" || word == "f64" { Float64 }
           else if word == "U8" || word == "u8" { ByteType }
           else if word == "U32x4" || word == "u32x4" { Vector4 }
           else if word == "V128" || word == "v128" { RawVector }
           else if word == "I8x16" || word == "i8x16" { I8Vector }
           else if word == "U8x16" || word == "u8x16" { U8Vector }
           else if word == "I16x8" || word == "i16x8" { I16Vector }
           else if word == "U16x8" || word == "u16x8" { U16Vector }
           else if word == "I32x4" || word == "i32x4" { I32Vector }
           else if word == "I64x2" || word == "i64x2" { I64Vector }
           else if word == "U64x2" || word == "u64x2" { U64Vector }
           else if word == "F16x8" || word == "f16x8" { F16Vector }
           else if word == "F32x4" || word == "f32x4" { F32Vector }
           else if word == "F64x2" || word == "f64x2" { F64Vector }
           else if word == "String" { StringType }
           else if word == "Bool" || word == "bool" { Bool }
           else if word == "Unit" { Unit }
           else if word == "Array" { Array }
           else { 0 };
}

var fields: Field[>..] = [];
var layouts: Layout[>..] = [];
var roots: Root[>..] = [];
var functions: Signature[>..] = [];
// IDs in these arenas are stable until the current function is lowered.
var values: Value[>..<] = [];
var tape: InstructionNode[>..<] = [];
var instruction_info: InstructionInfo[>..<] = [];
var inputs: u32[>..<] = [];
var blocks: BasicBlock[>..<] = [];
var phi_values: i64[>..<] = [];
var phi_bindings: i64[>..<] = [];
var edge_values: i64[>..<] = [];
var literal_data: u8[>..] = [];
var total_values = 0;
var total_instructions = 0;
var total_blocks = 0;
var peak_function_ir = 0;
var bindings: Binding[>..<] = [];
var saved_values: i64[>..<] = [];
var loops: Loop[>..<] = [];
var current = -1;
var function_id = -1;
var scratch_mark = -1;
var result_destination = -1;
var native_target = false;
let NativeX64 = 0;
let NativeAArch64 = 1;
let NativeRV64 = 2;
var native_arch = NativeX64;
var native_fp16 = false;
var wasm_fp16 = false;

fn release_function_ir(account: bool) {
    if account {
        total_values += values.len;
        total_instructions += tape.len;
        total_blocks += blocks.len;
        let used = bytes_of(tape).len + bytes_of(instruction_info).len + bytes_of(inputs).len +
                   bytes_of(values).len + bytes_of(blocks).len +
                   bytes_of(phi_values).len + bytes_of(phi_bindings).len + bytes_of(edge_values).len;
        if used > peak_function_ir { peak_function_ir = used; }
    }
    tape.resize(0);
    instruction_info.resize(0);
    inputs.resize(0);
    values.resize(0);
    blocks.resize(0);
    phi_values.resize(0);
    phi_bindings.resize(0);
    edge_values.resize(0);
    dense_match_tables.resize(0);
}

var rt_reserve = -1;
var rt_field_address = -1;
var rt_check = -1;
var rt_length = -1;
var rt_emit = -1;
var rt_mark = -1;
var rt_recur_enter = -1;
var rt_recur_leave = -1;
var rt_restore = -1;
var rt_array = -1;
var rt_array_length = -1;
var rt_object = -1;
var rt_region = -1;
var rt_power = -1;
var rt_power64 = -1;
var rt_numeric_trap = -1;
var rt_copy = -1;
var rt_replace = -1;
var rt_get = -1;
var rt_set = -1;
var rt_push = -1;
var rt_array_length64 = -1;
var rt_get64 = -1;
var rt_set64 = -1;
var rt_push64 = -1;
var rt_array_ref = -1;
var rt_borrow_array = -1;
var rt_open_array = -1;
var rt_view_len = -1;
var rt_view_len64 = -1;
var rt_view_get = -1;
var rt_view_get64 = -1;
var rt_view_set = -1;
var rt_view_set64 = -1;
var rt_view_push = -1;
var rt_view_push64 = -1;
var rt_ref_get = -1;
var rt_ref_set = -1;
var rt_ref_get64 = -1;
var rt_ref_set64 = -1;
var rt_enter = -1;
var rt_leave = -1;
var rt_callback = -1;
var rt_depth = -1;
var rt_code_alloc = -1;
var rt_code_write_stub = -1;
var rt_code_publish = -1;
var rt_code_call = -1;
var rt_code_unlease = -1;
var rt_code_release = -1;

fn runtime(name: u8[:], count: i64) -> i64 {
    let index = functions.len;
    functions.push(Signature {
        name: -1, parameter_count: count, parameter_types: [Int, Int, Int, Int, Int, Int],
        parameter_names: [0, 0, 0, 0, 0, 0], result: Int, kind: Runtime,
        body: -1, body_end: -1, runtime_name: name
    });
    index
}

fn view_runtime(name: const u8[:], count: i64, wide: i64 = 0, result: i64 = Int) -> i64 {
    let id = runtime(name, count);
    functions[id].parameter_types[0] = UInt64;
    if wide != 0 { functions[id].parameter_types[wide] = UInt64; }
    functions[id].result = result;
    id
}

fn install_runtime() {
    rt_reserve = runtime("reserve", 3);
    if native_target { rt_field_address = runtime("field_address", 5); }
    rt_check = runtime("check", 2);
    rt_length = runtime("length", 1);
    rt_emit = runtime("emit", 3);
    rt_mark = runtime("mark", 0);
    rt_recur_enter = runtime("recur_enter", 0);
    rt_recur_leave = runtime("recur_leave", 0);
    rt_restore = runtime("restore", 1);
    rt_array = runtime("array", 0);
    rt_array_length = runtime("array_length", 1);
    rt_object = runtime("object", 2);
    rt_power = runtime("power", 3);
    rt_power64 = runtime("power64", 3);
    functions[rt_power64].parameter_types[0] = UInt64;
    functions[rt_power64].parameter_types[1] = UInt64;
    functions[rt_power64].result = UInt64;
    rt_numeric_trap = runtime("numeric_trap", 1);
    rt_copy = runtime("copy", 1);
    rt_replace = runtime("replace", 2);
    rt_get = runtime("get", 2);
    rt_set = runtime("set", 3);
    rt_push = runtime("push", 2);
    rt_array_length64 = runtime("array_length64", 1);
    rt_get64 = runtime("get64", 2);
    functions[rt_get64].result = UInt64;
    rt_set64 = runtime("set64", 3);
    functions[rt_set64].parameter_types[2] = UInt64;
    functions[rt_set64].result = UInt64;
    rt_push64 = runtime("push64", 2);
    functions[rt_push64].parameter_types[1] = UInt64;
    rt_array_ref = runtime("array_ref", 3);
    functions[rt_array_ref].result = UInt64;
    rt_borrow_array = runtime("borrow_array", 1);
    functions[rt_borrow_array].result = UInt64;
    rt_open_array = runtime("open_array", 1);
    functions[rt_open_array].parameter_types[0] = UInt64;
    rt_view_len = view_runtime("view_len", 1);
    rt_view_len64 = view_runtime("view_len64", 1);
    rt_view_get = view_runtime("view_get", 2);
    rt_view_get64 = view_runtime("view_get64", 2, 0, UInt64);
    rt_view_set = view_runtime("view_set", 3);
    rt_view_set64 = view_runtime("view_set64", 3, 2, UInt64);
    rt_view_push = view_runtime("view_push", 2);
    rt_view_push64 = view_runtime("view_push64", 2, 1);
    rt_ref_get = runtime("ref_get", 1);
    functions[rt_ref_get].parameter_types[0] = UInt64;
    rt_ref_set = runtime("ref_set", 2);
    functions[rt_ref_set].parameter_types[0] = UInt64;
    rt_ref_get64 = runtime("ref_get64", 1);
    functions[rt_ref_get64].parameter_types[0] = UInt64;
    functions[rt_ref_get64].result = UInt64;
    rt_ref_set64 = runtime("ref_set64", 2);
    functions[rt_ref_set64].parameter_types[0] = UInt64;
    functions[rt_ref_set64].parameter_types[1] = UInt64;
    functions[rt_ref_set64].result = UInt64;
    rt_enter = runtime("enter", 1);
    rt_leave = runtime("leave", 0);
    rt_region = runtime("region", 5);
    rt_callback = runtime("callback", 0);
    rt_depth = runtime("depth", 0);
    if native_target {
        rt_code_alloc = runtime("code_alloc", 0);
        rt_code_write_stub = runtime("code_write_stub", 2);
        rt_code_publish = runtime("code_publish", 1);
        rt_code_call = runtime("code_call", 2);
        rt_code_unlease = runtime("code_unlease", 1);
        rt_code_release = runtime("code_release", 1);
    }
}

fn fail(token: i64, message: u8[:], expected: const u8[:] = []) {
    let line, column = token_location(token);
    report_diagnostic(line, column, message, spelling(token), expected);
}

fn invariant(ok: bool) {
    if !ok { internal_error(); }
}

fn is_dynamic(ty: i64) -> bool {
    let eff = repr_type(ty);
    return eff == Array || (eff >= CompositeBase && eff < ReferenceBase);
}

fn can_trim_parameters(routine: Signature) -> bool {
    if debug_optimization() || routine.kind != Private || routine.receiver || routine.value_variant >= 0 ||
       routine.parameter_count == 0 || is_dynamic(routine.result) {
        return false;
    }
    for index in routine.parameter_count {
        if is_dynamic(routine.parameter_types[index]) { return false; }
    }
    return true;
}

fn parameter_kept(mask: i64, ordinal: i64) -> bool { return mask & (1 << ordinal) != 0; }

fn abi_signature(routine: Signature) -> Signature {
    if routine.parameter_mask == 63 { return routine; }
    var abi = routine;
    abi.parameter_count = 0;
    for ordinal in routine.parameter_count {
        if parameter_kept(routine.parameter_mask, ordinal) {
            abi.parameter_types[abi.parameter_count] = routine.parameter_types[ordinal];
            abi.parameter_count++;
        }
    }
    return abi;
}

fn add_value(ty: i64, block_id: i64, definition: i64) -> i64 {
    let id = values.len;
    invariant(id < 0x7fffffff);
    values.push(Value { ty: ty, block_id: block_id, definition: definition });
    id
}

fn new_block() -> i64 {
    let id = blocks.len;
    blocks.push(BasicBlock {});
    id
}

fn begin_block(id: i64) {
    invariant(current == -1 && blocks[id].first == -1);
    current = id;
    blocks[id].first = tape.len;
}

fn operand(node: InstructionNode, index: i64) -> i64 {
    if pooled_operands(node.op) { return inputs[node.c + index]; }
    return (if index == 0 { node.c } else { node.b }) as i64;
}

fn append_instruction(op: i64, ty: i64, args: i64[:], a: i64, b: i64, token: i64,
                      edge_count: i64 = 0) -> i64 {
    invariant(current >= 0 && args.len <= 6);
    let out = if ty == 0 { -1 } else { add_value(ty, current, tape.len) };
    var second = b;
    var third = edge_count;
    if pooled_operands(op) {
        if inputs.len + args.len > 0xffffffff { fail(token, "function exceeds packed IR operand limit"); }
        third = inputs.len;
        for arg in args {
            if arg < 0 || arg > 0xffffffff { fail(token, "function exceeds packed IR operand limit"); }
            inputs.push(arg as u32);
        }
    } else if args.len != 0 {
        third = args[0];
        if args.len == 2 { second = args[1]; }
    }
    if a < 0 || a > 0xffffffff || second < 0 || second > 0xffffffff || third < 0 || third > 0xffffffff ||
       out >= 0x7fffffff {
        fail(token, "function exceeds packed IR limits");
    }
    tape.push(InstructionNode {
        op: op as u8, count: args.len as u8, a: a as u32, b: second as u32, c: third as u32
    });
    instruction_info.push(InstructionInfo { result: out as i32, source: token });
    if op == Jump || op == Branch { blocks[a].inbound++; }
    if op == Branch { blocks[b].inbound++; }
    if op == Jump || op == Branch || op == Return || op == Unreachable {
        blocks[current].end = tape.len;
        current = -1;
    }
    out
}

fn constant(value: i64, token: i64) -> i64 {
    return append_instruction(Constant, Int, [], value, 0, token);
}

fn scalar_constant(ty: i64, bits: u64, token: i64) -> i64 {
    return append_instruction(Constant, ty, [], (bits & 0xffffffff) as i64, (bits >> 32) as i64, token);
}

fn constant_bits(node: InstructionNode) -> u64 {
    return node.a | (node.b as u64) << 32;
}

fn call(id: i64, ty: i64, args: i64[:], token: i64) -> i64 {
    return append_instruction(Call, ty, args, id, 0, token);
}

fn branch(condition: i64, yes: i64, no: i64, token: i64) {
    append_instruction(Branch, 0, [condition], yes, no, token);
}

fn foreign_void(routine: Signature) -> bool {
    return (routine.kind == Host || routine.kind == HostCallback) && repr_type(routine.result) == Unit;
}

fn exposed(routine: Signature) -> bool {
    if routine.kind == Export || routine.kind == Callback { return true; }
    let result = repr_type(routine.result);
    if routine.kind != Public || is_dynamic(result) || rodata_sequence(result) || vector_type(result) || array_reference(result) { return false; }
    for index in routine.parameter_count {
        let ty = repr_type(routine.parameter_types[index]);
        if is_dynamic(ty) || rodata_sequence(ty) || vector_type(ty) || array_reference(ty) { return false; }
    }
    true
}
