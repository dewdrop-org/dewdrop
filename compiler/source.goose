// The source file is seekable during body replay. Intern only text the
// parser asks to keep so token slices remain valid after a window refill.
let SourceWindowBytes = 65536;
extern fn dewdrop_open_source(path: const u8&) -> i64;
extern fn dewdrop_read_source(offset: i64, out: u8&, bytes: i64) -> i64;
extern fn dewdrop_close_source();

var source_file_size = -1;
var source_window_first = 0;
var source_window_size = 0;
var source_window = [0 as u8; SourceWindowBytes];
var source_suffix: u8[>..] = [];
var source_text: u8[>..] = [];
var source_chars = [0 as u8; 256];
struct SourceText { first: i64, length: i64 }
var source_words = dictionary<const u8[:], SourceText> {};

fn open_source(path: const u8[:]) -> bool {
    for index in source_chars.len { source_chars[index] = index as u8; }
    var name: u8[>..] = [];
    name.append(path);
    name.push(0);
    source_file_size = dewdrop_open_source(name[0]);
    return source_file_size >= 0 || read_file(path, source_suffix);
}

fn source_length() -> i64 { return max(source_file_size, 0) + source_suffix.len; }

fn fill_source_window(offset: i64) {
    source_window_first = offset & -SourceWindowBytes;
    source_window_size = min(SourceWindowBytes, source_file_size - source_window_first);
    if dewdrop_read_source(source_window_first, source_window[0], source_window_size) != source_window_size {
        print("cannot read source range at byte ", source_window_first);
        exit(1);
    }
}

fn source_byte(offset: i64) -> u8 {
    if offset >= source_file_size { return source_suffix[offset - max(source_file_size, 0)]; }
    var index = offset - source_window_first;
    if index < 0 || index >= source_window_size {
        fill_source_window(offset);
        index = offset - source_window_first;
    }
    return source_window[index];
}

fn line_end_in(bytes: const u8[:], begin: i64, end: i64) -> i64 {
    var index = begin;
    while index < end {
        let ch = bytes[index];
        if ch == '\r' || ch == '\n' { break; }
        index++;
    }
    return index;
}

fn line_comment_end(start: i64, limit: i64) -> i64 {
    var position = start;
    while position < limit && position < source_file_size {
        if position < source_window_first || position >= source_window_first + source_window_size {
            fill_source_window(position);
        }
        let end = min(limit - source_window_first, source_window_size);
        let stop = line_end_in(source_window, position - source_window_first, end);
        position = source_window_first + stop;
        if stop < end { return position; }
    }
    if position == limit { return position; }
    let base = max(source_file_size, 0);
    return base + line_end_in(source_suffix, position - base, limit - base);
}

fn intern_source_text(bytes: const u8[:]) -> const u8[:] {
    let known = source_words.get(bytes);
    if known { return source_text[known.first..(known.first + known.length)]; }
    let first = source_text.len;
    source_text.append(bytes);
    let text = source_text[first..];
    source_words.insert(text, SourceText { first: first, length: bytes.len });
    return text;
}

fn source_spelling(first: i64, end: i64) -> const u8[:] {
    if first == end { return source_chars[..0]; }
    if first + 1 == end {
        let ch = source_byte(first);
        return source_chars[ch..(ch as i64 + 1)];
    }
    if first >= source_file_size {
        let base = max(source_file_size, 0);
        return source_suffix[(first - base)..(end - base)];
    }
    if first < source_window_first || first >= source_window_first + source_window_size {
        fill_source_window(first);
    }
    if end <= source_window_first + source_window_size {
        return intern_source_text(source_window[(first - source_window_first)..(end - source_window_first)]);
    }
    var bytes: u8[>..] = [];
    for offset in first..end { bytes.push(source_byte(offset)); }
    return intern_source_text(bytes);
}
