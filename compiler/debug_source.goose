import os;

struct DebugSourceFile {
    first: i64,
    end: i64,
    original: SourceText,
    display: SourceText,
    lines: SourceText,
    columns: SourceText,
    fingerprint: u64,
    generated: bool
}

struct DebugColumnAdjustment {
    end: i64,
    byte_excess: i64
}

struct DebugSourceLocation {
    file: i64 = -1,
    line: i64 = 0,
    column: i64 = 0
}

var debug_sources: DebugSourceFile[>..] = [];
var debug_source_paths: u8[>..] = [];
var debug_line_starts: i64[>..] = [];
var debug_column_adjustments: DebugColumnAdjustment[>..] = [];

fn record_debug_path(path: const u8[:]) -> SourceText {
    let first = debug_source_paths.len;
    debug_source_paths.append(path);
    return SourceText { first: first, length: path.len };
}

fn debug_path_separator(byte: u8, windows: bool) -> bool {
    return byte == '/' || windows && byte == '\\';
}

fn debug_path_matches(path: const u8[:], prefix: const u8[:], windows: bool) -> bool {
    if !windows { return path[..prefix.len] == prefix; }
    for byte, index in prefix {
        let actual = path[index];
        if actual != byte && !(debug_path_separator(actual, true) && debug_path_separator(byte, true)) {
            return false;
        }
    }
    return true;
}

fn record_debug_display_path(path: const u8[:], original: SourceText) -> SourceText {
    var best = -1;
    var width = 0;
    let windows = path.len >= 2 && (path[1] == ':' || path[..2] == "\\\\");
    for mapping, index in debug_path_maps {
        let prefix = debug_path_map_text[mapping.first..mapping.separator];
        if prefix.len <= width || prefix.len > path.len || !debug_path_matches(path, prefix, windows) { continue; }
        if prefix.len < path.len && !debug_path_separator(prefix[prefix.len - 1], windows) &&
            !debug_path_separator(path[prefix.len], windows) { continue; }
        best = index;
        width = prefix.len;
    }
    if best < 0 { return original; }
    let selected = debug_path_maps[best];
    let start = debug_source_paths.len;
    debug_source_paths.append(debug_path_map_text[(selected.separator + 1)..selected.end]);
    if windows {
        for byte in path[width..] { debug_source_paths.push(if byte == '\\' { '/' } else { byte }); }
    } else { debug_source_paths.append(path[width..]); }
    return SourceText { first: start, length: debug_source_paths.len - start };
}

// Decode only enough UTF-8 to count UTF-16 code units. Each invalid byte
// occupies one replacement code unit in the debug view.
fn debug_utf8_width(first: i64, end: i64, leading: u8) -> i64 {
    let bytes = if leading >= 0xc2 && leading <= 0xdf { 2 }
                else if leading >= 0xe0 && leading <= 0xef { 3 }
                else if leading >= 0xf0 && leading <= 0xf4 { 4 } else { 1 };
    if bytes == 1 || end - first < bytes { return 1; }
    let next = source_byte(first + 1);
    if (leading == 0xe0 && next < 0xa0) || (leading == 0xed && next >= 0xa0) ||
       (leading == 0xf0 && next < 0x90) || (leading == 0xf4 && next >= 0x90) { return 1; }
    for index in 1..bytes {
        if (source_byte(first + index) & 0xc0) != 0x80 { return 1; }
    }
    return bytes;
}

fn add_debug_source(path: const u8[:], first: i64, end: i64, generated: bool) {
    let original = record_debug_path(path);
    let display = if generated { original } else { record_debug_display_path(path, original) };
    let line_base = debug_line_starts.len;
    let column_base = debug_column_adjustments.len;
    debug_line_starts.push(first);
    var position = first;
    var byte_excess = 0;
    var fingerprint: u64 = 14695981039346656037;
    while position < end {
        let byte = source_byte(position);
        var width = 1;
        if byte == '\r' || byte == '\n' {
            // CRLF is one newline even if it straddles a source window.
            if byte == '\r' && position + 1 < end && source_byte(position + 1) == '\n' { width = 2; }
            debug_line_starts.push(position + width);
        } else if byte >= 0x80 {
            width = debug_utf8_width(position, end, byte);
            if width > 1 {
                byte_excess += if width == 2 { 1 } else { 2 };
                debug_column_adjustments.push(DebugColumnAdjustment { end: position + width, byte_excess: byte_excess });
            }
        }
        for index in width {
            fingerprint = (fingerprint ^ source_byte(position + index)) * 1099511628211;
        }
        position += width;
    }
    debug_sources.push(DebugSourceFile {
        first: first, end: end, original: original, display: display,
        lines: SourceText { first: line_base, length: debug_line_starts.len - line_base },
        columns: SourceText { first: column_base, length: debug_column_adjustments.len - column_base },
        fingerprint: fingerprint, generated: generated
    });
}

fn read_debug_map_word(bytes: const u8[:], first: i64) -> i64 {
    var value = 0;
    for index in 4 { value |= (bytes[first + index] as i64) << (8 * index); }
    return value;
}

// The bootstrap only parses one seekable input. The build wrapper records
// the original files as byte lengths and UTF-8 names before inserting one
// separating newline between the individual file contents.
fn index_debug_sources(input: const u8[:], input_size: i64) {
    if debug_source_map.len == 0 {
        add_debug_source(input, 0, input_size, false);
        return;
    }
    let invalid = "invalid debug source map: ";
    var map: u8[>..] = [];
    if !read_file(debug_source_map, map) || map.len < 12 || map[..8] != "DEWSRCS1" {
        debug_option_error(invalid, debug_source_map);
    }
    let count = read_debug_map_word(map, 8);
    if count == 0 || count > (map.len - 12) / 9 { debug_option_error(invalid, debug_source_map); }
    var offset = 12;
    var first = 0;
    for index in count {
        if map.len - offset < 8 { debug_option_error(invalid, debug_source_map); }
        let extent = read_debug_map_word(map, offset);
        let name_size = read_debug_map_word(map, offset + 4);
        offset += 8;
        if name_size == 0 || name_size > map.len - offset || extent > input_size - first {
            debug_option_error(invalid, debug_source_map);
        }
        let path = map[offset..(offset + name_size)];
        for byte in path {
            if byte == 0 { debug_option_error(invalid, debug_source_map); }
        }
        let end = first + extent;
        add_debug_source(path, first, end, false);
        offset += name_size;
        if index + 1 == count { first = end; }
        else {
            if end == input_size || source_byte(end) != '\n' { debug_option_error(invalid, debug_source_map); }
            first = end + 1;
        }
    }
    if offset != map.len || first != input_size { debug_option_error(invalid, debug_source_map); }
}

fn debug_source_file(position: i64) -> i64 {
    var low = 0;
    var high = debug_sources.len;
    while low < high {
        let middle = low + (high - low) / 2;
        if debug_sources[middle].end < position { low = middle + 1; }
        else { high = middle; }
    }
    if low == debug_sources.len || position < debug_sources[low].first { return -1; }
    return low;
}

fn debug_column_excess(file: DebugSourceFile, position: i64) -> i64 {
    let base = file.columns.first;
    var low = base;
    var high = base + file.columns.length;
    while low < high {
        let middle = low + (high - low) / 2;
        if debug_column_adjustments[middle].end <= position { low = middle + 1; }
        else { high = middle; }
    }
    return if low == base { 0 } else { debug_column_adjustments[low - 1].byte_excess };
}

fn debug_source_location(position: i64) -> DebugSourceLocation {
    let id = debug_source_file(position);
    if id < 0 { return DebugSourceLocation {}; }
    let file = debug_sources[id];
    let base = file.lines.first;
    var low = base;
    var high = base + file.lines.length;
    while low + 1 < high {
        let middle = low + (high - low) / 2;
        if debug_line_starts[middle] <= position { low = middle; }
        else { high = middle; }
    }
    let start = debug_line_starts[low];
    return DebugSourceLocation {
        file: id, line: low - base + 1,
        column: position - start + 1 - (debug_column_excess(file, position) - debug_column_excess(file, start))
    };
}
