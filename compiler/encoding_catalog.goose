namespace encoding_catalog;
import bytes;
import std;

struct Catalog { data: const u8[:], count: i64 }
struct Form {
    width: i64, count: i64, value: i64, fixed: i64,
    name: const u8[:], fields: const u8[:]
}
struct Operand { name: const u8[:], mask: i64, forbidden: i64 }

fn read16(data: const u8[:], offset: i64) -> i64 {
    return data[offset] | (data[offset + 1] as i64 << 8);
}

fn read32(data: const u8[:], offset: i64) -> i64 {
    return read16(data, offset) | (read16(data, offset + 2) << 16);
}

fn entry_start(data: const u8[:], index: i64) -> i64 {
    return read32(data, 8 + index * 4);
}

fn valid_form(data: const u8[:], start: i64, end: i64) -> bool {
    if end - start < 12 { return false; }
    let name_size = read16(data, start);
    let width = data[start + 2] as i64;
    let count = data[start + 3] as i64;
    let value = read32(data, start + 4);
    let fixed = read32(data, start + 8);
    let fields = start + 12 + name_size;
    if name_size == 0 || fields > end || count > 32 { return false; }
    if width == 0 {
        return fields == end && count == 0 &&
               (fixed == 0 && value < 256 || fixed >= 0xfb && fixed <= 0xfe);
    }
    if width != 2 && width != 4 { return false; }
    let word_bits = (1 << (width * 8)) - 1;
    if (value & ~fixed) != 0 || (fixed & ~word_bits) != 0 { return false; }
    var occupied = fixed;
    var cursor = fields;
    for index in count {
        if end - cursor < 10 { return false; }
        let size = data[cursor] as i64;
        let flags = data[cursor + 1];
        let mask = read32(data, cursor + 2);
        let forbidden = read32(data, cursor + 6);
        if size == 0 || flags > 1 || mask == 0 || (mask & (occupied | ~word_bits)) != 0 ||
           (flags == 1 && !fits_unsigned(forbidden, bit_count(mask))) { return false; }
        occupied |= mask;
        cursor += 10 + size;
        if cursor > end { return false; }
    }
    return cursor == end;
}

fn bit_count(mask: i64) -> i64 {
    var remaining = mask;
    var count = 0;
    while remaining != 0 {
        remaining &= remaining - 1;
        count++;
    }
    count
}

fn open(data: const u8[:]) -> Catalog, bool {
    let empty = Catalog { data: data[..0], count: 0 };
    if data.len < 8 || read32(data, 0) != 0x01434544 { return empty, false; }
    let count = read32(data, 4);
    if count > (data.len - 8) / 4 { return empty, false; }
    if count == 0 && data.len != 8 { return empty, false; }
    let first = 8 + count * 4;
    var previous_start = 0;
    var previous_end = 0;
    for index in count {
        let start = entry_start(data, index);
        let end = if index + 1 == count { data.len } else { entry_start(data, index + 1) };
        if start < first || (index == 0 && start != first) || end > data.len ||
           !valid_form(data, start, end) { return empty, false; }
        let name_start = start + 12;
        let name_end = name_start + read16(data, start);
        if compare(data[previous_start..previous_end], data[name_start..name_end]) >= 0 {
            return empty, false;
        }
        previous_start = name_start;
        previous_end = name_end;
    }
    return Catalog { data: data, count: count }, true;
}

// Use an index in [0, catalog.count), or find() when the form name is known.
fn form(catalog: Catalog, index: i64) -> Form {
    let data = catalog.data;
    let start = entry_start(data, index);
    let end = if index + 1 == catalog.count { data.len } else { entry_start(data, index + 1) };
    let name_start = start + 12;
    let field_start = name_start + read16(data, start);
    return Form {
        width: data[start + 2], count: data[start + 3],
        value: read32(data, start + 4), fixed: read32(data, start + 8),
        name: data[name_start..field_start], fields: data[field_start..end]
    };
}

fn find(catalog: Catalog, name: const u8[:]) -> i64 {
    var low = 0;
    var high = catalog.count;
    while low < high {
        let middle = low + (high - low) / 2;
        let order = compare(form(catalog, middle).name, name);
        if order < 0 { low = middle + 1; }
        else if order > 0 { high = middle; }
        else { return middle; }
    }
    -1
}

// cursor is a byte offset into form.fields and starts at zero.
fn next_operand(form: Form, cursor: i64) -> Operand, i64 {
    let fields = form.fields;
    let name_start = cursor + 10;
    let end = name_start + fields[cursor];
    return Operand {
        name: fields[name_start..end], mask: read32(fields, cursor + 2),
        forbidden: if fields[cursor + 1] == 0 { -1 } else { read32(fields, cursor + 6) }
    }, end;
}

fn place(mask: i64, operand: i64) -> i64, bool {
    if operand < 0 { return 0, false; }
    let bottom = mask & -mask;
    // Fast path for contiguous fields. Noncontiguous masks scatter from
    // the low operand bit to the lowest remaining instruction bit.
    if (mask & (mask + bottom)) == 0 {
        if operand > mask / bottom { return 0, false; }
        return operand * bottom, true;
    }
    var result = 0;
    var mask_left = mask;
    var operand_left = operand;
    while mask_left != 0 {
        if (operand_left & 1) != 0 { result |= mask_left & -mask_left; }
        mask_left &= mask_left - 1;
        operand_left >>= 1;
    }
    return result, operand_left == 0;
}

fn machine_word(form: Form, operands: const i64[:]) -> i64, bool {
    if (form.width != 2 && form.width != 4) || operands.len != form.count { return 0, false; }
    var cursor = 0;
    var word = form.value;
    for operand in operands {
        let field, next = next_operand(form, cursor);
        if operand == field.forbidden { return 0, false; }
        let bits, ok = place(field.mask, operand);
        if !ok { return 0, false; }
        cursor = next;
        word |= bits;
    }
    return word, true;
}

fn machine<A>(out: A&, form: Form, operands: const i64[:]) -> bool {
    let word, ok = machine_word(form, operands);
    if !ok { return false; }
    little(out, word, form.width);
    true
}

fn wasm<A>(out: A&, form: Form, immediates: const u8[:]) -> bool {
    if form.width != 0 { return false; }
    if form.fixed == 0 { byte(out, form.value); }
    else { byte(out, form.fixed); uleb(out, form.value); }
    out.append(immediates);
    true
}

fn machine_named<A>(out: A&, catalog: Catalog, name: const u8[:], operands: const i64[:]) -> bool {
    let index = find(catalog, name);
    if index < 0 { return false; }
    return machine(out, form(catalog, index), operands);
}

fn wasm_named<A>(out: A&, catalog: Catalog, name: const u8[:], immediates: const u8[:]) -> bool {
    let index = find(catalog, name);
    if index < 0 { return false; }
    return wasm(out, form(catalog, index), immediates);
}
