// Every public function in the Dew standard library, from stdlib/*.dew at v0.8.0.
// Each entry is a group, then its modules: name, what it is for, signatures.

const LIBRARY = [
  ["Text", [
    ['bytes', "Search, split and trim text and bytes", `
enum ByteSpan
fn ascii_is_digit(byte: U8) -> Bool
fn ascii_is_hex_digit(byte: U8) -> Bool
fn ascii_is_upper(byte: U8) -> Bool
fn ascii_is_lower(byte: U8) -> Bool
fn ascii_is_alpha(byte: U8) -> Bool
fn ascii_is_alnum(byte: U8) -> Bool
fn ascii_is_space(byte: U8) -> Bool
fn ascii_lower(byte: U8) -> U8
fn ascii_upper(byte: U8) -> U8
fn bytes_equal(left: String, right: String) -> Bool
fn bytes_compare(left: String, right: String) -> I32
fn bytes_starts_with(value: String, prefix: String) -> Bool
fn bytes_ends_with(value: String, suffix: String) -> Bool
fn bytes_find_from(value: String, needle: String, first: U32) -> Option<U32>
fn bytes_find(value: String, needle: String) -> Option<U32>
fn bytes_contains(value: String, needle: String) -> Bool
fn bytes_rfind_byte(value: String, needle: U8) -> Option<U32>
fn bytes_append_string(output: &Array<U8>, value: String) -> U32
fn bytes_append(output: &Array<U8>, value: Array<U8>) -> U32
fn bytes_append_ascii_lower(output: &Array<U8>, value: String) -> U32
fn bytes_append_ascii_upper(output: &Array<U8>, value: String) -> U32
fn bytes_buf_clear(buf: &Array<U8>) -> Unit
fn bytes_buf_truncate(buf: &Array<U8>, new_len: U32) -> U32
fn bytes_buf_reserve(buf: &Array<U8>, capacity: U32) -> Bool
fn bytes_append_buf(dst: &Array<U8>, src: &Array<U8>) -> U32
fn bytes_slice_append(dst: &Array<U8>, src: &Array<U8>, start: U32, end: U32) -> U32
fn bytes_buf_equal(left: &Array<U8>, right: &Array<U8>) -> Bool
fn bytes_buf_eq_str(buf: &Array<U8>, lit: String) -> Bool
fn bytes_buf_eq_ci(left: &Array<U8>, right: &Array<U8>) -> Bool
fn bytes_buf_eq_str_ci(buf: &Array<U8>, lit: String) -> Bool
fn bytes_buf_compare(left: &Array<U8>, right: &Array<U8>) -> I32
fn bytes_slice_eq(a: &Array<U8>, a_start: U32, a_end: U32, b: &Array<U8>, b_start: U32, b_end: U32) -> Bool
fn bytes_slice_eq_str(buf: &Array<U8>, start: U32, end: U32, lit: String) -> Bool
fn bytes_slice_eq_str_ci(buf: &Array<U8>, start: U32, end: U32, lit: String) -> Bool
fn bytes_slice_compare(buf: &Array<U8>, s1: U32, e1: U32, s2: U32, e2: U32) -> I32
fn bytes_buf_starts_with(buf: &Array<U8>, prefix: &Array<U8>) -> Bool
fn bytes_buf_starts_with_str(buf: &Array<U8>, prefix: String) -> Bool
fn bytes_buf_ends_with(buf: &Array<U8>, suffix: &Array<U8>) -> Bool
fn bytes_buf_ends_with_str(buf: &Array<U8>, suffix: String) -> Bool
fn bytes_buf_find_byte_from(buf: &Array<U8>, needle: U8, first: U32) -> Option<U32>
fn bytes_buf_find_byte(buf: &Array<U8>, needle: U8) -> Option<U32>
fn bytes_buf_rfind_byte(buf: &Array<U8>, needle: U8) -> Option<U32>
fn bytes_buf_find_from(hay: &Array<U8>, needle: &Array<U8>, first: U32) -> Option<U32>
fn bytes_buf_find(hay: &Array<U8>, needle: &Array<U8>) -> Option<U32>
fn bytes_buf_find_str_from(hay: &Array<U8>, needle: String, first: U32) -> Option<U32>
fn bytes_buf_find_str(hay: &Array<U8>, needle: String) -> Option<U32>
fn bytes_buf_contains(hay: &Array<U8>, needle: &Array<U8>) -> Bool
fn bytes_buf_contains_str(hay: &Array<U8>, needle: String) -> Bool
fn bytes_buf_contains_ci(hay: &Array<U8>, needle: &Array<U8>) -> Bool
fn bytes_slice_trim_bounds(buf: &Array<U8>, first: U32, stop: U32) -> U64
fn bytes_buf_trim_start(buf: &Array<U8>, out: &Array<U8>) -> U32
fn bytes_buf_trim_end(buf: &Array<U8>, out: &Array<U8>) -> U32
fn bytes_buf_trim(buf: &Array<U8>, out: &Array<U8>) -> U32
fn bytes_buf_split_once(buf: &Array<U8>, delim: U8, left_out: &Array<U8>, right_out: &Array<U8>) -> Bool
fn bytes_buf_replace(buf: &Array<U8>, needle: &Array<U8>, replacement: &Array<U8>, out: &Array<U8>) -> U32
fn bytes_buf_to_ascii_lower(buf: &Array<U8>) -> U32
fn bytes_buf_to_ascii_upper(buf: &Array<U8>) -> U32
fn bytes_strip_prefix(buf: &Array<U8>, prefix: String, out: &Array<U8>) -> Bool
fn bytes_strip_suffix(buf: &Array<U8>, suffix: String, out: &Array<U8>) -> Bool
fn bytes_buf_strip_prefix(buf: &Array<U8>, prefix: &Array<U8>, out: &Array<U8>) -> Bool
fn bytes_buf_strip_suffix(buf: &Array<U8>, suffix: &Array<U8>, out: &Array<U8>) -> Bool
fn ByteSpan::new(start: U32, end: U32) -> ByteSpan
fn ByteSpan::from_raw(packed: U64) -> ByteSpan
fn ByteSpan::raw(span: ByteSpan) -> U64
fn ByteSpan::start(span: ByteSpan) -> U32
fn ByteSpan::end(span: ByteSpan) -> U32
fn ByteSpan::len(span: ByteSpan) -> U32
fn ByteSpan::is_empty(span: ByteSpan) -> Bool
fn ByteSpan::append_from(span: ByteSpan, src: &Array<U8>, dst: &Array<U8>) -> U32
fn ByteSpan::eq_str(span: ByteSpan, src: &Array<U8>, lit: String) -> Bool
fn ByteSpan::trim(span: ByteSpan, src: &Array<U8>) -> ByteSpan
fn ByteSpan::view(span: ByteSpan, src: StrView) -> StrView
fn ByteSpan::eq(a: ByteSpan, b: ByteSpan) -> Bool
fn ByteSpan::cmp(a: ByteSpan, b: ByteSpan) -> I32
fn ByteSpan::hash(s: ByteSpan) -> U64
fn ByteSpan::default() -> ByteSpan
fn bytes_append_view(dst: &Array<U8>, src: StrView) -> U32
fn bytes_view_equal(a: StrView, b: StrView) -> Bool
fn bytes_view_compare(a: StrView, b: StrView) -> I32
fn StrView::is_empty(v: StrView) -> Bool
fn StrView::eq(left: StrView, right: StrView) -> Bool
fn StrView::compare(left: StrView, right: StrView) -> I32
fn StrView::hash(v: StrView) -> U64
fn StrView::default() -> StrView
fn StrView::starts_with(v: StrView, prefix: StrView) -> Bool
fn StrView::ends_with(v: StrView, suffix: StrView) -> Bool
fn StrView::find_byte(v: StrView, needle: U8) -> Option<U32>
fn StrView::rfind_byte(v: StrView, needle: U8) -> Option<U32>
fn StrView::trim(v: StrView) -> StrView
fn StrView::append_to(v: StrView, dst: &Array<U8>) -> U32
fn U8::is_ascii_digit(byte: U8) -> Bool
fn U8::is_ascii_hex_digit(byte: U8) -> Bool
fn U8::is_ascii_upper(byte: U8) -> Bool
fn U8::is_ascii_lower(byte: U8) -> Bool
fn U8::is_ascii_alpha(byte: U8) -> Bool
fn U8::is_ascii_alnum(byte: U8) -> Bool
fn U8::is_ascii_space(byte: U8) -> Bool
fn U8::to_ascii_lower(byte: U8) -> U8
fn U8::to_ascii_upper(byte: U8) -> U8
fn String::eq(left: String, right: String) -> Bool
fn String::compare(left: String, right: String) -> I32
fn String::hash(value: String) -> U64
fn String::default() -> String
fn String::starts_with(value: String, prefix: String) -> Bool
fn String::ends_with(value: String, suffix: String) -> Bool
fn String::find_from(value: String, needle: String, first: U32) -> Option<U32>
fn String::find(value: String, needle: String) -> Option<U32>
fn String::rfind_byte(value: String, needle: U8) -> Option<U32>
fn String::contains(value: String, needle: String) -> Bool`],
    ['buffers', "Build up text or bytes piece by piece", `
type ByteBuffer
type StringBuilder
fn buffer_ascii_prefix(input: &Array<U8>, start: U32) -> U32
fn utf8_valid(input: &Array<U8>) -> Bool
fn reserve_bytes(output: &Array<U8>, capacity: U32) -> Bool
fn buffer_append_zeros(output: &Array<U8>, count: U32) -> U32
fn buffer_append_zero_words(output: &Array<U32>, count: U32) -> U32
fn buffer_reserve_u64s(output: &Array<U64>, capacity: U32) -> Bool
fn buffer_append_zero_u64s(output: &Array<U64>, count: U32) -> U32
fn ByteBuffer::new() -> ByteBuffer
fn ByteBuffer::len(self: &ByteBuffer) -> U32
fn ByteBuffer::is_empty(self: &ByteBuffer) -> Bool
fn ByteBuffer::reserve(self: &ByteBuffer, capacity: U32) -> Bool
fn ByteBuffer::push(self: &ByteBuffer, byte: U8) -> U32
fn ByteBuffer::append(self: &ByteBuffer, input: &Array<U8>) -> U32
fn ByteBuffer::append_zeros(self: &ByteBuffer, count: U32) -> U32
fn ByteBuffer::as_bytes(self: &ByteBuffer) -> &Array<U8>
fn ByteBuffer::as_view(self: &ByteBuffer) -> StrView
fn StringBuilder::new() -> StringBuilder
fn StringBuilder::len(self: &StringBuilder) -> U32
fn StringBuilder::is_empty(self: &StringBuilder) -> Bool
fn StringBuilder::append(self: &StringBuilder, text: String) -> U32
fn StringBuilder::finish(self: &StringBuilder, utf8: &Array<U8>) -> Bool
fn StringBuilder::as_bytes(self: &StringBuilder) -> &Array<U8>
fn StringBuilder::as_view(self: &StringBuilder) -> StrView`],
    ['utf8', "Check, read and convert UTF-8", `
struct Utf8Decode
type Utf8Iter
struct Utf8
fn utf8_is_cont(byte: U8) -> Bool
fn utf8_is_char_boundary(buf: &Array<U8>, offset: U32) -> Bool
fn utf8_decode_next(buf: &Array<U8>, offset: U32) -> Utf8Decode
fn utf8_encode_char(cp: U32, out: &Array<U8>) -> Bool
fn utf8_is_valid(buf: &Array<U8>) -> Bool
fn utf8_char_count(buf: &Array<U8>) -> Option<U32>
fn utf8_to_utf16le(utf8: &Array<U8>, out: &Array<U8>) -> Bool
fn utf16le_to_utf8(utf16: &Array<U8>, out: &Array<U8>) -> Bool
fn Utf8Iter::new(len: U32) -> Utf8Iter
fn Utf8Iter::pos(self: &Utf8Iter) -> U32
fn Utf8Iter::remaining(self: &Utf8Iter) -> U32
fn Utf8Iter::is_eof(self: &Utf8Iter) -> Bool
fn Utf8Iter::next(self: &Utf8Iter, buf: &Array<U8>) -> Option<Utf8Decode>
fn Utf8::is_valid(buf: &Array<U8>) -> Bool
fn Utf8::char_count(buf: &Array<U8>) -> Option<U32>
fn Utf8::encode_char(cp: U32, out: &Array<U8>) -> Bool
fn Utf8::decode_next(buf: &Array<U8>, offset: U32) -> Utf8Decode
fn Utf8::is_cont(byte: U8) -> Bool
fn Utf8::is_char_boundary(buf: &Array<U8>, offset: U32) -> Bool
fn Utf8::to_utf16le(utf8: &Array<U8>, out: &Array<U8>) -> Bool
fn Utf8::from_utf16le(utf16: &Array<U8>, out: &Array<U8>) -> Bool`],
    ['fmt', "Readable sizes, times and numbers", `
fn fmt_bytes_human(bytes: U64, out: &Array<U8>) -> U32
fn fmt_duration_human(nanos: U64, out: &Array<U8>) -> U32
fn fmt_u64_commas(val: U64, out: &Array<U8>) -> U32
fn fmt_i64_commas(val: I64, out: &Array<U8>) -> U32
fn fmt_hex_u64(val: U64, width: U32, upper: Bool, out: &Array<U8>) -> U32
fn fmt_pad_left(src: &Array<U8>, pad: U8, width: U32, out: &Array<U8>) -> U32
fn fmt_pad_left_str(src: String, pad: U8, width: U32, out: &Array<U8>) -> U32
fn fmt_pad_right(src: &Array<U8>, pad: U8, width: U32, out: &Array<U8>) -> U32
fn fmt_pad_right_str(src: String, pad: U8, width: U32, out: &Array<U8>) -> U32
fn fmt_template1(tmpl: String, a: &Array<U8>, out: &Array<U8>) -> U32
fn fmt_template2(tmpl: String, a: &Array<U8>, b: &Array<U8>, out: &Array<U8>) -> U32
fn fmt_template3(tmpl: String, a: &Array<U8>, b: &Array<U8>, c: &Array<U8>, out: &Array<U8>) -> U32
fn fmt_template1_str(tmpl: String, a: String, out: &Array<U8>) -> U32
fn fmt_template2_str(tmpl: String, a: String, b: String, out: &Array<U8>) -> U32
fn fmt_template3_str(tmpl: String, a: String, b: String, c: String, out: &Array<U8>) -> U32
fn Fmt::bytes(bytes: U64, out: &Array<U8>) -> U32
fn Fmt::duration(nanos: U64, out: &Array<U8>) -> U32
fn Fmt::u64_commas(val: U64, out: &Array<U8>) -> U32
fn Fmt::i64_commas(val: I64, out: &Array<U8>) -> U32
fn Fmt::hex_u64(val: U64, width: U32, upper: Bool, out: &Array<U8>) -> U32
fn Fmt::pad_left(src: &Array<U8>, pad: U8, width: U32, out: &Array<U8>) -> U32
fn Fmt::pad_left_str(src: String, pad: U8, width: U32, out: &Array<U8>) -> U32
fn Fmt::pad_right(src: &Array<U8>, pad: U8, width: U32, out: &Array<U8>) -> U32
fn Fmt::pad_right_str(src: String, pad: U8, width: U32, out: &Array<U8>) -> U32
fn Fmt::template1(tmpl: String, a: &Array<U8>, out: &Array<U8>) -> U32
fn Fmt::template2(tmpl: String, a: &Array<U8>, b: &Array<U8>, out: &Array<U8>) -> U32
fn Fmt::template3(tmpl: String, a: &Array<U8>, b: &Array<U8>, c: &Array<U8>, out: &Array<U8>) -> U32
fn Fmt::template1_str(tmpl: String, a: String, out: &Array<U8>) -> U32
fn Fmt::template2_str(tmpl: String, a: String, b: String, out: &Array<U8>) -> U32
fn Fmt::template3_str(tmpl: String, a: String, b: String, c: String, out: &Array<U8>) -> U32`],
    ['strlist', "A compact list of strings", `
type StringList
fn StringList::new() -> StringList
fn StringList::as_bytes(self: &StringList) -> &Array<U8>
fn StringList::as_view(self: &StringList) -> StrView
fn StringList::clear(self: &StringList) -> Unit
fn StringList::push(self: &StringList, item: StrView) -> U32
fn StringList::push_str(self: &StringList, s: String) -> U32
fn StringList::push_bytes(self: &StringList, b: &Array<U8>) -> U32
fn StringList::push_slice(self: &StringList, src: &Array<U8>, start: U32, end: U32) -> U32
fn StringList::count(self: &StringList) -> U32
fn StringList::get(self: &StringList, target_idx: U32, out: &Array<U8>) -> Bool
fn StringList::view(self: &StringList, target_idx: U32) -> Option<StrView>
fn StringList::views(self: &StringList, out: &Array<StrView>) -> U32
fn StringList::index_of(self: &StringList, item: StrView) -> Option<U32>
fn StringList::contains(self: &StringList, item: StrView) -> Bool
fn StringList::contains_str(self: &StringList, item: String) -> Bool
fn StringList::sort(self: &StringList) -> Unit`],
    ['regex', "Regular expressions", `
struct RegexError
type Regex
fn Regex::new() -> Regex
fn Regex::compile(self: &Regex, pattern: String) -> Result<U32, RegexError>
fn Regex::compile_bytes(self: &Regex, pattern: &Array<U8>) -> Result<U32, RegexError>
fn Regex::is_match(self: &Regex, text: &Array<U8>) -> Bool
fn Regex::is_match_str(self: &Regex, text: String) -> Bool
fn Regex::find(self: &Regex, text: &Array<U8>, start: U32) -> Option<ByteSpan>
fn Regex::find_all(self: &Regex, text: &Array<U8>, out_spans: &Array<U64>) -> U32
fn Regex::replace_all(self: &Regex, text: &Array<U8>, repl: String, out: &Array<U8>) -> U32`],
    ['glob', "Match paths like *.dew", `
struct Glob
fn glob_match_bytes(pattern: &Array<U8>, text: &Array<U8>) -> Bool
fn glob_match(pattern: String, text: &Array<U8>) -> Bool
fn glob_match_str(pattern: String, text: String) -> Bool
fn glob_match_raw_bytes(pattern: &Array<U8>, text: &Array<U8>) -> Bool
fn glob_match_raw(pattern: String, text: &Array<U8>) -> Bool
fn glob_match_raw_str(pattern: String, text: String) -> Bool
fn Glob::matches(pattern: String, text: &Array<U8>) -> Bool
fn Glob::matches_bytes(pattern: &Array<U8>, text: &Array<U8>) -> Bool
fn Glob::matches_str(pattern: String, text: String) -> Bool
fn Glob::matches_raw(pattern: String, text: &Array<U8>) -> Bool
fn Glob::matches_raw_bytes(pattern: &Array<U8>, text: &Array<U8>) -> Bool
fn Glob::matches_raw_str(pattern: String, text: String) -> Bool`],
    ['diff', "Compare text line by line", `
enum DiffOp
struct Diff
fn DiffOp::new(kind: U32, a_line: U32, b_line: U32) -> DiffOp
fn DiffOp::from_raw(raw: U64) -> DiffOp
fn DiffOp::raw(op: DiffOp) -> U64
fn DiffOp::kind(op: DiffOp) -> U32
fn DiffOp::a_line(op: DiffOp) -> U32
fn DiffOp::b_line(op: DiffOp) -> U32
fn DiffOp::is_equal(op: DiffOp) -> Bool
fn DiffOp::is_delete(op: DiffOp) -> Bool
fn DiffOp::is_insert(op: DiffOp) -> Bool
fn diff_levenshtein(a: &Array<U8>, b: &Array<U8>) -> U32
fn diff_levenshtein_str(a: String, b: String) -> U32
fn diff_lines(a: &Array<U8>, b: &Array<U8>, ops_out: &Array<U64>) -> U32
fn diff_format_unified(a: &Array<U8>, b: &Array<U8>, ops: &Array<U64>, out: &Array<U8>) -> U32
fn Diff::levenshtein(a: &Array<U8>, b: &Array<U8>) -> U32
fn Diff::levenshtein_str(a: String, b: String) -> U32
fn Diff::lines(a: &Array<U8>, b: &Array<U8>, ops_out: &Array<U64>) -> U32
fn Diff::format_unified(a: &Array<U8>, b: &Array<U8>, ops: &Array<U64>, out: &Array<U8>) -> U32`],
    ['swar', "Work on several bytes at once", `
type Swar32
type Swar64
fn swar32_splat_u8(byte: U8) -> Swar32
fn swar32_splat_u16(value: U32) -> Swar32
fn swar32_extract_u8(word: Swar32, lane: U32) -> U32
fn swar32_replace_u8(word: Swar32, lane: U32, byte: U8) -> Swar32
fn swar32_add_u8(left: Swar32, right: Swar32) -> Swar32
fn swar32_sub_u8(left: Swar32, right: Swar32) -> Swar32
fn swar32_eq_u8(left: Swar32, right: Swar32) -> Swar32
fn swar32_has_zero_u8(word: Swar32) -> Bool
fn swar32_has_byte(word: Swar32, byte: U8) -> Bool
fn swar32_popcnt_lanes_u8(word: Swar32) -> Swar32
fn swar32_popcnt(word: Swar32) -> U32
fn swar64_splat_u8(byte: U8) -> Swar64
fn swar64_splat_u16(value: U32) -> Swar64
fn swar64_splat_u32(value: U32) -> Swar64
fn swar64_extract_u8(word: Swar64, lane: U32) -> U32
fn swar64_replace_u8(word: Swar64, lane: U32, byte: U8) -> Swar64
fn swar64_add_u8(left: Swar64, right: Swar64) -> Swar64
fn swar64_sub_u8(left: Swar64, right: Swar64) -> Swar64
fn swar64_add_u16(left: Swar64, right: Swar64) -> Swar64
fn swar64_sub_u16(left: Swar64, right: Swar64) -> Swar64
fn swar64_eq_u8(left: Swar64, right: Swar64) -> Swar64
fn swar64_bitmask_u8(word: Swar64) -> U32
fn swar64_has_zero_u8(word: Swar64) -> Bool
fn swar64_has_byte(word: Swar64, byte: U8) -> Bool
fn swar64_find_zero_u8(word: Swar64) -> Option<U32>
fn swar64_find_byte(word: Swar64, byte: U8) -> Option<U32>
fn swar64_all_nonzero_u8(word: Swar64) -> Bool
fn swar64_is_ascii_u8(word: Swar64) -> Bool
fn swar64_popcnt_lanes_u8(word: Swar64) -> Swar64
fn swar64_popcnt(word: Swar64) -> U32
fn swar64_ctz(word: Swar64) -> U32
fn Swar32::splat_u8(byte: U8) -> Swar32
fn Swar32::splat_u16(value: U32) -> Swar32
fn Swar32::extract_u8(word: Swar32, lane: U32) -> U32
fn Swar32::replace_u8(word: Swar32, lane: U32, byte: U8) -> Swar32
fn Swar32::add_u8(left: Swar32, right: Swar32) -> Swar32
fn Swar32::sub_u8(left: Swar32, right: Swar32) -> Swar32
fn Swar32::eq_u8(left: Swar32, right: Swar32) -> Swar32
fn Swar32::has_zero_u8(word: Swar32) -> Bool
fn Swar32::has_byte(word: Swar32, byte: U8) -> Bool
fn Swar32::popcnt_lanes_u8(word: Swar32) -> Swar32
fn Swar32::popcnt(word: Swar32) -> U32
fn Swar64::splat_u8(byte: U8) -> Swar64
fn Swar64::splat_u16(value: U32) -> Swar64
fn Swar64::splat_u32(value: U32) -> Swar64
fn Swar64::extract_u8(word: Swar64, lane: U32) -> U32
fn Swar64::replace_u8(word: Swar64, lane: U32, byte: U8) -> Swar64
fn Swar64::add_u8(left: Swar64, right: Swar64) -> Swar64
fn Swar64::sub_u8(left: Swar64, right: Swar64) -> Swar64
fn Swar64::add_u16(left: Swar64, right: Swar64) -> Swar64
fn Swar64::sub_u16(left: Swar64, right: Swar64) -> Swar64
fn Swar64::eq_u8(left: Swar64, right: Swar64) -> Swar64
fn Swar64::bitmask_u8(word: Swar64) -> U32
fn Swar64::has_zero_u8(word: Swar64) -> Bool
fn Swar64::has_byte(word: Swar64, byte: U8) -> Bool
fn Swar64::find_zero_u8(word: Swar64) -> Option<U32>
fn Swar64::find_byte(word: Swar64, byte: U8) -> Option<U32>
fn Swar64::all_nonzero_u8(word: Swar64) -> Bool
fn Swar64::is_ascii_u8(word: Swar64) -> Bool
fn Swar64::popcnt_lanes_u8(word: Swar64) -> Swar64
fn Swar64::popcnt(word: Swar64) -> U32
fn Swar64::ctz(word: Swar64) -> U32`],
    ['binbuf', "Read and write binary formats", `
enum Endian
type BinBuf
type BinReader
fn BinBuf::new() -> BinBuf
fn BinBuf::with_cap(capacity: U32) -> BinBuf
fn BinBuf::from_bytes(src: &Array<U8>) -> BinBuf
fn BinBuf::as_bytes(self: &BinBuf) -> &Array<U8>
fn BinBuf::as_view(self: &BinBuf) -> StrView
fn BinBuf::is_empty(self: &BinBuf) -> Bool
fn BinBuf::len(self: &BinBuf) -> U32
fn BinBuf::reserve(self: &BinBuf, extra: U32) -> Bool
fn BinBuf::clear(self: &BinBuf) -> Unit
fn BinBuf::truncate(self: &BinBuf, new_len: U32) -> Unit
fn BinBuf::write_zeros(self: &BinBuf, count: U32) -> U32
fn BinBuf::write_fill(self: &BinBuf, byte: U8, count: U32) -> U32
fn BinBuf::align(self: &BinBuf, align: U32, fill: U8) -> U32
fn BinBuf::write_u8(self: &BinBuf, v: U8) -> U32
fn BinBuf::write_i8(self: &BinBuf, v: I8) -> U32
fn BinBuf::write_bool(self: &BinBuf, v: Bool) -> U32
fn BinBuf::write_u16_le(self: &BinBuf, v: U16) -> U32
fn BinBuf::write_u16_be(self: &BinBuf, v: U16) -> U32
fn BinBuf::write_i16_le(self: &BinBuf, v: I16) -> U32
fn BinBuf::write_i16_be(self: &BinBuf, v: I16) -> U32
fn BinBuf::write_u32_le(self: &BinBuf, v: U32) -> U32
fn BinBuf::write_u32_be(self: &BinBuf, v: U32) -> U32
fn BinBuf::write_i32_le(self: &BinBuf, v: I32) -> U32
fn BinBuf::write_i32_be(self: &BinBuf, v: I32) -> U32
fn BinBuf::write_f32_le(self: &BinBuf, v: F32) -> U32
fn BinBuf::write_f32_be(self: &BinBuf, v: F32) -> U32
fn BinBuf::write_u64_le(self: &BinBuf, v: U64) -> U32
fn BinBuf::write_u64_be(self: &BinBuf, v: U64) -> U32
fn BinBuf::write_i64_le(self: &BinBuf, v: I64) -> U32
fn BinBuf::write_i64_be(self: &BinBuf, v: I64) -> U32
fn BinBuf::write_f64_le(self: &BinBuf, v: F64) -> U32
fn BinBuf::write_f64_be(self: &BinBuf, v: F64) -> U32
fn BinBuf::write_usize_le(self: &BinBuf, v: USize) -> U32
fn BinBuf::write_usize_be(self: &BinBuf, v: USize) -> U32
fn BinBuf::write_isize_le(self: &BinBuf, v: ISize) -> U32
fn BinBuf::write_isize_be(self: &BinBuf, v: ISize) -> U32
fn BinBuf::write_u16(self: &BinBuf, v: U16, e: Endian) -> U32
fn BinBuf::write_i16(self: &BinBuf, v: I16, e: Endian) -> U32
fn BinBuf::write_u32(self: &BinBuf, v: U32, e: Endian) -> U32
fn BinBuf::write_i32(self: &BinBuf, v: I32, e: Endian) -> U32
fn BinBuf::write_f32(self: &BinBuf, v: F32, e: Endian) -> U32
fn BinBuf::write_u64(self: &BinBuf, v: U64, e: Endian) -> U32
fn BinBuf::write_i64(self: &BinBuf, v: I64, e: Endian) -> U32
fn BinBuf::write_f64(self: &BinBuf, v: F64, e: Endian) -> U32
fn BinBuf::write_usize(self: &BinBuf, v: USize, e: Endian) -> U32
fn BinBuf::write_isize(self: &BinBuf, v: ISize, e: Endian) -> U32
fn BinBuf::write_uleb32(self: &BinBuf, val: U32) -> U32
fn BinBuf::write_uleb64(self: &BinBuf, val: U64) -> U32
fn BinBuf::write_sleb64(self: &BinBuf, val: I64) -> U32
fn BinBuf::patch_u8(self: &BinBuf, off: U32, v: U8) -> Unit
fn BinBuf::patch_i8(self: &BinBuf, off: U32, v: I8) -> Unit
fn BinBuf::patch_u16_le(self: &BinBuf, off: U32, v: U16) -> Unit
fn BinBuf::patch_u16_be(self: &BinBuf, off: U32, v: U16) -> Unit
fn BinBuf::patch_i16_le(self: &BinBuf, off: U32, v: I16) -> Unit
fn BinBuf::patch_i16_be(self: &BinBuf, off: U32, v: I16) -> Unit
fn BinBuf::patch_u32_le(self: &BinBuf, off: U32, v: U32) -> Unit
fn BinBuf::patch_u32_be(self: &BinBuf, off: U32, v: U32) -> Unit
fn BinBuf::patch_i32_le(self: &BinBuf, off: U32, v: I32) -> Unit
fn BinBuf::patch_i32_be(self: &BinBuf, off: U32, v: I32) -> Unit
fn BinBuf::patch_f32_le(self: &BinBuf, off: U32, v: F32) -> Unit
fn BinBuf::patch_f32_be(self: &BinBuf, off: U32, v: F32) -> Unit
fn BinBuf::patch_u64_le(self: &BinBuf, off: U32, v: U64) -> Unit
fn BinBuf::patch_u64_be(self: &BinBuf, off: U32, v: U64) -> Unit
fn BinBuf::patch_i64_le(self: &BinBuf, off: U32, v: I64) -> Unit
fn BinBuf::patch_i64_be(self: &BinBuf, off: U32, v: I64) -> Unit
fn BinBuf::patch_f64_le(self: &BinBuf, off: U32, v: F64) -> Unit
fn BinBuf::patch_f64_be(self: &BinBuf, off: U32, v: F64) -> Unit
fn BinBuf::patch_bytes(self: &BinBuf, off: U32, src: &Array<U8>) -> Unit
fn BinBuf::read_u8(self: &BinBuf, off: U32) -> U8
fn BinBuf::read_i8(self: &BinBuf, off: U32) -> I8
fn BinBuf::read_u16_le(self: &BinBuf, off: U32) -> U16
fn BinBuf::read_u16_be(self: &BinBuf, off: U32) -> U16
fn BinBuf::read_i16_le(self: &BinBuf, off: U32) -> I16
fn BinBuf::read_i16_be(self: &BinBuf, off: U32) -> I16
fn BinBuf::read_u32_le(self: &BinBuf, off: U32) -> U32
fn BinBuf::read_u32_be(self: &BinBuf, off: U32) -> U32
fn BinBuf::read_i32_le(self: &BinBuf, off: U32) -> I32
fn BinBuf::read_i32_be(self: &BinBuf, off: U32) -> I32
fn BinBuf::read_f32_le(self: &BinBuf, off: U32) -> F32
fn BinBuf::read_f32_be(self: &BinBuf, off: U32) -> F32
fn BinBuf::read_u64_le(self: &BinBuf, off: U32) -> U64
fn BinBuf::read_u64_be(self: &BinBuf, off: U32) -> U64
fn BinBuf::read_i64_le(self: &BinBuf, off: U32) -> I64
fn BinBuf::read_i64_be(self: &BinBuf, off: U32) -> I64
fn BinBuf::read_f64_le(self: &BinBuf, off: U32) -> F64
fn BinBuf::read_f64_be(self: &BinBuf, off: U32) -> F64
fn BinBuf::read_bool(self: &BinBuf, off: U32) -> Bool
fn BinBuf::read_u16(self: &BinBuf, off: U32, e: Endian) -> U16
fn BinBuf::read_i16(self: &BinBuf, off: U32, e: Endian) -> I16
fn BinBuf::read_u32(self: &BinBuf, off: U32, e: Endian) -> U32
fn BinBuf::read_i32(self: &BinBuf, off: U32, e: Endian) -> I32
fn BinBuf::read_f32(self: &BinBuf, off: U32, e: Endian) -> F32
fn BinBuf::read_u64(self: &BinBuf, off: U32, e: Endian) -> U64
fn BinBuf::read_i64(self: &BinBuf, off: U32, e: Endian) -> I64
fn BinBuf::read_f64(self: &BinBuf, off: U32, e: Endian) -> F64
fn BinBuf::try_read_u8(self: &BinBuf, off: U32) -> Option<U8>
fn BinBuf::try_read_u16_le(self: &BinBuf, off: U32) -> Option<U16>
fn BinBuf::try_read_u16_be(self: &BinBuf, off: U32) -> Option<U16>
fn BinBuf::try_read_u32_le(self: &BinBuf, off: U32) -> Option<U32>
fn BinBuf::try_read_u32_be(self: &BinBuf, off: U32) -> Option<U32>
fn BinBuf::try_read_i32_le(self: &BinBuf, off: U32) -> Option<I32>
fn BinBuf::try_read_i32_be(self: &BinBuf, off: U32) -> Option<I32>
fn BinBuf::try_read_u64_le(self: &BinBuf, off: U32) -> Option<U64>
fn BinBuf::try_read_u64_be(self: &BinBuf, off: U32) -> Option<U64>
fn BinBuf::try_read_i64_le(self: &BinBuf, off: U32) -> Option<I64>
fn BinBuf::try_read_i64_be(self: &BinBuf, off: U32) -> Option<I64>
fn BinBuf::try_read_f32_le(self: &BinBuf, off: U32) -> Option<F32>
fn BinBuf::try_read_f32_be(self: &BinBuf, off: U32) -> Option<F32>
fn BinBuf::try_read_f64_le(self: &BinBuf, off: U32) -> Option<F64>
fn BinBuf::try_read_f64_be(self: &BinBuf, off: U32) -> Option<F64>
fn BinBuf::take_u8(self: &BinBuf, cursor: &U32) -> Option<U8>
fn BinBuf::take_u16_le(self: &BinBuf, cursor: &U32) -> Option<U16>
fn BinBuf::take_u16_be(self: &BinBuf, cursor: &U32) -> Option<U16>
fn BinBuf::take_u32_le(self: &BinBuf, cursor: &U32) -> Option<U32>
fn BinBuf::take_u32_be(self: &BinBuf, cursor: &U32) -> Option<U32>
fn BinBuf::take_u64_le(self: &BinBuf, cursor: &U32) -> Option<U64>
fn BinBuf::take_u64_be(self: &BinBuf, cursor: &U32) -> Option<U64>
fn BinBuf::take_bytes(self: &BinBuf, cursor: &U32, count: U32, out: &Array<U8>) -> Bool
fn BinBuf::read_uleb32(self: &BinBuf, cursor: &U32) -> Option<U32>
fn BinBuf::read_uleb64(self: &BinBuf, cursor: &U32) -> Option<U64>
fn BinBuf::read_sleb64(self: &BinBuf, cursor: &U32) -> Option<I64>
fn BinBuf::write_str(self: &BinBuf, s: String) -> U32
fn BinBuf::write_cstr(self: &BinBuf, s: String) -> U32
fn BinBuf::write_bytes(self: &BinBuf, src: &Array<U8>) -> U32
fn BinBuf::write_slice(self: &BinBuf, src: &Array<U8>, start: U32, count: U32) -> U32
fn BinBuf::write_fixed2(self: &BinBuf, arr: [U8; 2]) -> U32
fn BinBuf::write_fixed4(self: &BinBuf, arr: [U8; 4]) -> U32
fn BinBuf::write_fixed8(self: &BinBuf, arr: [U8; 8]) -> U32
fn BinBuf::write_fixed16(self: &BinBuf, arr: [U8; 16]) -> U32
fn BinBuf::write_fixed32(self: &BinBuf, arr: [U8; 32]) -> U32
fn BinBuf::write_fixed64(self: &BinBuf, arr: [U8; 64]) -> U32
fn BinBuf::write_u8_array(self: &BinBuf, arr: &Array<U8>) -> U32
fn BinBuf::write_bool_array(self: &BinBuf, arr: &Array<Bool>) -> U32
fn BinBuf::write_i8_array(self: &BinBuf, arr: &Array<I32>) -> U32
fn BinBuf::write_u16_array_le(self: &BinBuf, arr: &Array<U32>) -> U32
fn BinBuf::write_u16_array_be(self: &BinBuf, arr: &Array<U32>) -> U32
fn BinBuf::write_i16_array_le(self: &BinBuf, arr: &Array<I32>) -> U32
fn BinBuf::write_i16_array_be(self: &BinBuf, arr: &Array<I32>) -> U32
fn BinBuf::write_u32_array_le(self: &BinBuf, arr: &Array<U32>) -> U32
fn BinBuf::write_u32_array_be(self: &BinBuf, arr: &Array<U32>) -> U32
fn BinBuf::write_i32_array_le(self: &BinBuf, arr: &Array<I32>) -> U32
fn BinBuf::write_i32_array_be(self: &BinBuf, arr: &Array<I32>) -> U32
fn BinBuf::write_u64_array_le(self: &BinBuf, arr: &Array<U64>) -> U32
fn BinBuf::write_u64_array_be(self: &BinBuf, arr: &Array<U64>) -> U32
fn BinBuf::write_i64_array_le(self: &BinBuf, arr: &Array<I64>) -> U32
fn BinBuf::write_i64_array_be(self: &BinBuf, arr: &Array<I64>) -> U32
fn BinBuf::write_f32_array_le(self: &BinBuf, arr: &Array<F32>) -> U32
fn BinBuf::write_f32_array_be(self: &BinBuf, arr: &Array<F32>) -> U32
fn BinBuf::write_f64_array_le(self: &BinBuf, arr: &Array<F64>) -> U32
fn BinBuf::write_f64_array_be(self: &BinBuf, arr: &Array<F64>) -> U32
fn BinBuf::write_f32_bits_array_le(self: &BinBuf, arr: &Array<U32>) -> U32
fn BinBuf::write_f32_bits_array_be(self: &BinBuf, arr: &Array<U32>) -> U32
fn BinBuf::write_f64_bits_array_le(self: &BinBuf, arr: &Array<U64>) -> U32
fn BinBuf::write_f64_bits_array_be(self: &BinBuf, arr: &Array<U64>) -> U32
fn BinReader::new(len: U32) -> BinReader
fn BinReader::from_pos(start: U32, len: U32) -> BinReader
fn BinReader::pos(self: &BinReader) -> U32
fn BinReader::len(self: &BinReader) -> U32
fn BinReader::remaining(self: &BinReader) -> U32
fn BinReader::is_eof(self: &BinReader) -> Bool
fn BinReader::skip(self: &BinReader, count: U32) -> Bool
fn BinReader::peek_u8(self: &BinReader, src: &Array<U8>) -> Option<U8>
fn BinReader::read_u8(self: &BinReader, src: &Array<U8>) -> Option<U8>
fn BinReader::read_i8(self: &BinReader, src: &Array<U8>) -> Option<I8>
fn BinReader::read_bool(self: &BinReader, src: &Array<U8>) -> Option<Bool>
fn BinReader::read_u16_le(self: &BinReader, src: &Array<U8>) -> Option<U16>
fn BinReader::read_u16_be(self: &BinReader, src: &Array<U8>) -> Option<U16>
fn BinReader::read_i16_le(self: &BinReader, src: &Array<U8>) -> Option<I16>
fn BinReader::read_i16_be(self: &BinReader, src: &Array<U8>) -> Option<I16>
fn BinReader::read_u32_le(self: &BinReader, src: &Array<U8>) -> Option<U32>
fn BinReader::read_u32_be(self: &BinReader, src: &Array<U8>) -> Option<U32>
fn BinReader::read_i32_le(self: &BinReader, src: &Array<U8>) -> Option<I32>
fn BinReader::read_i32_be(self: &BinReader, src: &Array<U8>) -> Option<I32>
fn BinReader::read_f32_le(self: &BinReader, src: &Array<U8>) -> Option<F32>
fn BinReader::read_f32_be(self: &BinReader, src: &Array<U8>) -> Option<F32>
fn BinReader::read_u64_le(self: &BinReader, src: &Array<U8>) -> Option<U64>
fn BinReader::read_u64_be(self: &BinReader, src: &Array<U8>) -> Option<U64>
fn BinReader::read_i64_le(self: &BinReader, src: &Array<U8>) -> Option<I64>
fn BinReader::read_i64_be(self: &BinReader, src: &Array<U8>) -> Option<I64>
fn BinReader::read_f64_le(self: &BinReader, src: &Array<U8>) -> Option<F64>
fn BinReader::read_f64_be(self: &BinReader, src: &Array<U8>) -> Option<F64>
fn BinReader::read_uleb32(self: &BinReader, src: &Array<U8>) -> Option<U32>
fn BinReader::read_uleb64(self: &BinReader, src: &Array<U8>) -> Option<U64>
fn BinReader::read_sleb64(self: &BinReader, src: &Array<U8>) -> Option<I64>
fn BinReader::read_bytes(self: &BinReader, src: &Array<U8>, count: U32, out: &Array<U8>) -> Bool
fn BinReader::match_magic(self: &BinReader, src: &Array<U8>, magic: String) -> Bool`],
  ]],
  ["Lists and maps", [
    ['arrays', "Fill, copy, search and reverse lists", `
fn array_extend<t>(output: &Array<t>, input: &Array<t>) -> U32
fn array_repeat<t>(output: &Array<t>, value: t, count: U32) -> U32
fn array_fill<t>(items: &Array<t>, value: t) -> U32
fn array_copy<t>(input: &Array<t>) -> Array<t>
fn array_copy_range<t>(input: &Array<t>, first: U32, stop: U32) -> Array<t>
fn array_reverse<t>(items: &Array<t>) -> U32
fn array_index_u8(items: &Array<U8>, sought: U8) -> Option<U32>
fn array_contains_u8(items: &Array<U8>, sought: U8) -> Bool
fn array_index_u32(items: &Array<U32>, sought: U32) -> Option<U32>
fn array_contains_u32(items: &Array<U32>, sought: U32) -> Bool
fn array_index_i32(items: &Array<I32>, sought: I32) -> Option<U32>
fn array_contains_i32(items: &Array<I32>, sought: I32) -> Bool
fn array_index_u64(items: &Array<U64>, sought: U64) -> Option<U32>
fn array_contains_u64(items: &Array<U64>, sought: U64) -> Bool
fn array_index_i64(items: &Array<I64>, sought: I64) -> Option<U32>
fn array_contains_i64(items: &Array<I64>, sought: I64) -> Bool
fn array_index_f32(items: &Array<F32>, sought: F32) -> Option<U32>
fn array_contains_f32(items: &Array<F32>, sought: F32) -> Bool
fn array_index_f64(items: &Array<F64>, sought: F64) -> Option<U32>
fn array_contains_f64(items: &Array<F64>, sought: F64) -> Bool
fn array_truncate_u8(items: &Array<U8>, new_len: U32) -> U32
fn array_truncate_u32(items: &Array<U32>, new_len: U32) -> U32
fn array_truncate_i32(items: &Array<I32>, new_len: U32) -> U32
fn array_truncate_u64(items: &Array<U64>, new_len: U32) -> U32
fn array_truncate_i64(items: &Array<I64>, new_len: U32) -> U32
fn array_truncate_f32(items: &Array<F32>, new_len: U32) -> U32
fn array_truncate_f64(items: &Array<F64>, new_len: U32) -> U32
fn array_clear_u8(items: &Array<U8>) -> Unit
fn array_clear_u32(items: &Array<U32>) -> Unit
fn array_clear_i32(items: &Array<I32>) -> Unit
fn array_clear_u64(items: &Array<U64>) -> Unit
fn array_clear_i64(items: &Array<I64>) -> Unit
fn array_clear_f32(items: &Array<F32>) -> Unit
fn array_clear_f64(items: &Array<F64>) -> Unit
fn array_reserve_u8(items: &Array<U8>, capacity: U32) -> Bool
fn array_reserve_u32(items: &Array<U32>, capacity: U32) -> Bool
fn array_reserve_i32(items: &Array<I32>, capacity: U32) -> Bool
fn array_reserve_u64(items: &Array<U64>, capacity: U32) -> Bool
fn array_reserve_i64(items: &Array<I64>, capacity: U32) -> Bool
fn array_reserve_f32(items: &Array<F32>, capacity: U32) -> Bool
fn array_reserve_f64(items: &Array<F64>, capacity: U32) -> Bool
fn array_pop_u8(items: &Array<U8>) -> Option<U8>
fn array_pop_u32(items: &Array<U32>) -> Option<U32>
fn array_pop_i32(items: &Array<I32>) -> Option<I32>
fn array_pop_u64(items: &Array<U64>) -> Option<U64>
fn array_pop_i64(items: &Array<I64>) -> Option<I64>
fn array_pop_f32(items: &Array<F32>) -> Option<F32>
fn array_pop_f64(items: &Array<F64>) -> Option<F64>
fn array_swap_remove_u8(items: &Array<U8>, index: U32) -> Option<U8>
fn array_swap_remove_u32(items: &Array<U32>, index: U32) -> Option<U32>
fn array_swap_remove_i32(items: &Array<I32>, index: U32) -> Option<I32>
fn array_swap_remove_u64(items: &Array<U64>, index: U32) -> Option<U64>
fn array_swap_remove_i64(items: &Array<I64>, index: U32) -> Option<I64>
fn array_swap_remove_f32(items: &Array<F32>, index: U32) -> Option<F32>
fn array_swap_remove_f64(items: &Array<F64>, index: U32) -> Option<F64>
fn Array::extend<t>(output: &Array<t>, input: &Array<t>) -> U32
fn Array::repeat<t>(output: &Array<t>, value: t, count: U32) -> U32
fn Array::fill<t>(items: &Array<t>, value: t) -> U32
fn Array::copy<t>(input: &Array<t>) -> Array<t>
fn Array::copy_range<t>(input: &Array<t>, first: U32, stop: U32) -> Array<t>
fn Array::reverse<t>(items: &Array<t>) -> U32
fn Array::index_u8(items: &Array<U8>, sought: U8) -> Option<U32>
fn Array::contains_u8(items: &Array<U8>, sought: U8) -> Bool
fn Array::index_u32(items: &Array<U32>, sought: U32) -> Option<U32>
fn Array::contains_u32(items: &Array<U32>, sought: U32) -> Bool
fn Array::index_i32(items: &Array<I32>, sought: I32) -> Option<U32>
fn Array::contains_i32(items: &Array<I32>, sought: I32) -> Bool
fn Array::index_u64(items: &Array<U64>, sought: U64) -> Option<U32>
fn Array::contains_u64(items: &Array<U64>, sought: U64) -> Bool
fn Array::index_i64(items: &Array<I64>, sought: I64) -> Option<U32>
fn Array::contains_i64(items: &Array<I64>, sought: I64) -> Bool
fn Array::index_f32(items: &Array<F32>, sought: F32) -> Option<U32>
fn Array::contains_f32(items: &Array<F32>, sought: F32) -> Bool
fn Array::index_f64(items: &Array<F64>, sought: F64) -> Option<U32>
fn Array::contains_f64(items: &Array<F64>, sought: F64) -> Bool
fn Array::truncate_u8(items: &Array<U8>, new_len: U32) -> U32
fn Array::truncate_u32(items: &Array<U32>, new_len: U32) -> U32
fn Array::truncate_i32(items: &Array<I32>, new_len: U32) -> U32
fn Array::truncate_u64(items: &Array<U64>, new_len: U32) -> U32
fn Array::truncate_i64(items: &Array<I64>, new_len: U32) -> U32
fn Array::truncate_f32(items: &Array<F32>, new_len: U32) -> U32
fn Array::truncate_f64(items: &Array<F64>, new_len: U32) -> U32
fn Array::clear_u8(items: &Array<U8>) -> Unit
fn Array::clear_u32(items: &Array<U32>) -> Unit
fn Array::clear_i32(items: &Array<I32>) -> Unit
fn Array::clear_u64(items: &Array<U64>) -> Unit
fn Array::clear_i64(items: &Array<I64>) -> Unit
fn Array::clear_f32(items: &Array<F32>) -> Unit
fn Array::clear_f64(items: &Array<F64>) -> Unit
fn Array::reserve_u8(items: &Array<U8>, capacity: U32) -> Bool
fn Array::reserve_u32(items: &Array<U32>, capacity: U32) -> Bool
fn Array::reserve_i32(items: &Array<I32>, capacity: U32) -> Bool
fn Array::reserve_u64(items: &Array<U64>, capacity: U32) -> Bool
fn Array::reserve_i64(items: &Array<I64>, capacity: U32) -> Bool
fn Array::reserve_f32(items: &Array<F32>, capacity: U32) -> Bool
fn Array::reserve_f64(items: &Array<F64>, capacity: U32) -> Bool
fn Array::pop_u8(items: &Array<U8>) -> Option<U8>
fn Array::pop_u32(items: &Array<U32>) -> Option<U32>
fn Array::pop_i32(items: &Array<I32>) -> Option<I32>
fn Array::pop_u64(items: &Array<U64>) -> Option<U64>
fn Array::pop_i64(items: &Array<I64>) -> Option<I64>
fn Array::pop_f32(items: &Array<F32>) -> Option<F32>
fn Array::pop_f64(items: &Array<F64>) -> Option<F64>
fn Array::swap_remove_u8(items: &Array<U8>, index: U32) -> Option<U8>
fn Array::swap_remove_u32(items: &Array<U32>, index: U32) -> Option<U32>
fn Array::swap_remove_i32(items: &Array<I32>, index: U32) -> Option<I32>
fn Array::swap_remove_u64(items: &Array<U64>, index: U32) -> Option<U64>
fn Array::swap_remove_i64(items: &Array<I64>, index: U32) -> Option<I64>
fn Array::swap_remove_f32(items: &Array<F32>, index: U32) -> Option<F32>
fn Array::swap_remove_f64(items: &Array<F64>, index: U32) -> Option<F64>
fn array_index_of<T: eq>(items: &Array<T>, sought: T) -> Option<U32>
fn array_contains<T: eq>(items: &Array<T>, sought: T) -> Bool
fn Array::index_of<T: eq>(items: &Array<T>, sought: T) -> Option<U32>
fn Array::contains<T: eq>(items: &Array<T>, sought: T) -> Bool
fn array_truncate<T>(items: &Array<T>, new_len: U32) -> U32
fn array_clear<T>(items: &Array<T>) -> Unit
fn array_reserve<T>(items: &Array<T>, capacity: U32) -> Bool
fn array_pop<T>(items: &Array<T>) -> Option<T>
fn array_swap_remove<T>(items: &Array<T>, index: U32) -> Option<T>
fn Array::pop<T>(items: &Array<T>) -> Option<T>
fn Array::swap_remove<T>(items: &Array<T>, index: U32) -> Option<T>`],
    ['sort', "Sort lists of whole numbers", `
fn sort_u32(items: &Array<U32>) -> U32
fn sort_i32(items: &Array<I32>) -> U32
fn sort_u64(items: &Array<U64>) -> U32
fn sort_i64(items: &Array<I64>) -> U32
fn sort_u8(items: &Array<U8>) -> U32
fn sort<T: ord>(items: &Array<T>) -> U32
fn is_sorted<T: ord>(items: &Array<T>) -> Bool
fn binary_search<T: ord>(items: &Array<T>, target: T) -> Option<U32>
fn Array::sort<T: ord>(items: &Array<T>) -> U32
fn Array::is_sorted<T: ord>(items: &Array<T>) -> Bool
fn Array::binary_search<T: ord>(items: &Array<T>, target: T) -> Option<U32>
fn Array::sort_u8(items: &Array<U8>) -> U32
fn Array::sort_u32(items: &Array<U32>) -> U32
fn Array::sort_i32(items: &Array<I32>) -> U32
fn Array::sort_u64(items: &Array<U64>) -> U32
fn Array::sort_i64(items: &Array<I64>) -> U32`],
    ['fast_sort', "Faster sorts, and binary search", `
fn fast_sort_u8(items: &Array<U8>) -> U32
fn fast_sort_u32(items: &Array<U32>) -> U32
fn fast_sort_i32(items: &Array<I32>) -> U32
fn fast_sort_u64(items: &Array<U64>) -> U32
fn fast_sort_i64(items: &Array<I64>) -> U32
fn nth_element_u64(items: &Array<U64>, k: U32) -> U64
fn nth_element_i64(items: &Array<I64>, k: U32) -> I64
fn is_sorted_u64(items: &Array<U64>) -> Bool
fn is_sorted_u32(items: &Array<U32>) -> Bool
fn dedup_u64(items: &Array<U64>) -> U32
fn dedup_u32(items: &Array<U32>) -> U32
fn binary_search_u32(items: &Array<U32>, target: U32) -> SearchResult
fn binary_search_i32(items: &Array<I32>, target: I32) -> SearchResult
fn binary_search_u64(items: &Array<U64>, target: U64) -> SearchResult
fn binary_search_i64(items: &Array<I64>, target: I64) -> SearchResult
fn binary_search_u32_pos(items: &Array<U32>, target: U32) -> U32
fn binary_search_i32_pos(items: &Array<I32>, target: I32) -> U32
fn binary_search_u64_pos(items: &Array<U64>, target: U64) -> U32
fn binary_search_i64_pos(items: &Array<I64>, target: I64) -> U32
fn is_sorted_u8(items: &Array<U8>) -> Bool
fn is_sorted_i32(items: &Array<I32>) -> Bool
fn is_sorted_i64(items: &Array<I64>) -> Bool
fn dedup_u8(items: &Array<U8>) -> U32
fn dedup_i32(items: &Array<I32>) -> U32
fn dedup_i64(items: &Array<I64>) -> U32
fn sort_f64(vals: &Array<F64>) -> U32
fn sort_f32(vals: &Array<F32>) -> U32
fn sort_f64_paired(vals: &Array<F64>, payload: &Array<U32>) -> U32
fn is_sorted_f64(items: &Array<F64>) -> Bool
fn is_sorted_f32(items: &Array<F32>) -> Bool
fn binary_search_f64(items: &Array<F64>, target: F64) -> SearchResult
fn binary_search_f32(items: &Array<F32>, target: F32) -> SearchResult
fn sort_f64_bits(vals: &Array<U64>) -> U32
fn sort_f32_bits(vals: &Array<U32>) -> U32
fn sort_f64_bits_paired(vals: &Array<U64>, payload: &Array<U32>) -> U32
fn sort_u32_by(items: &Array<U32>, cmp: fn(U32, U32) -> I32) -> U32
fn sort_i32_by(items: &Array<I32>, cmp: fn(I32, I32) -> I32) -> U32
fn sort_u64_by(items: &Array<U64>, cmp: fn(U64, U64) -> I32) -> U32
fn sort_i64_by(items: &Array<I64>, cmp: fn(I64, I64) -> I32) -> U32
fn Array::fast_sort_u8(items: &Array<U8>) -> U32
fn Array::fast_sort_u32(items: &Array<U32>) -> U32
fn Array::fast_sort_i32(items: &Array<I32>) -> U32
fn Array::fast_sort_u64(items: &Array<U64>) -> U32
fn Array::fast_sort_i64(items: &Array<I64>) -> U32
fn Array::binary_search_u32(items: &Array<U32>, target: U32) -> SearchResult
fn Array::binary_search_i32(items: &Array<I32>, target: I32) -> SearchResult
fn Array::binary_search_u64(items: &Array<U64>, target: U64) -> SearchResult
fn Array::binary_search_i64(items: &Array<I64>, target: I64) -> SearchResult
fn Array::binary_search_u32_pos(items: &Array<U32>, target: U32) -> U32
fn Array::binary_search_i32_pos(items: &Array<I32>, target: I32) -> U32
fn Array::binary_search_u64_pos(items: &Array<U64>, target: U64) -> U32
fn Array::binary_search_i64_pos(items: &Array<I64>, target: I64) -> U32
fn Array::is_sorted_u8(items: &Array<U8>) -> Bool
fn Array::is_sorted_u32(items: &Array<U32>) -> Bool
fn Array::is_sorted_i32(items: &Array<I32>) -> Bool
fn Array::is_sorted_u64(items: &Array<U64>) -> Bool
fn Array::is_sorted_i64(items: &Array<I64>) -> Bool
fn Array::dedup_u8(items: &Array<U8>) -> U32
fn Array::dedup_u32(items: &Array<U32>) -> U32
fn Array::dedup_i32(items: &Array<I32>) -> U32
fn Array::dedup_u64(items: &Array<U64>) -> U32
fn Array::dedup_i64(items: &Array<I64>) -> U32
fn Array::nth_element_u64(items: &Array<U64>, k: U32) -> U64
fn Array::nth_element_i64(items: &Array<I64>, k: U32) -> I64
fn Array::sort_f64(vals: &Array<F64>) -> U32
fn Array::sort_f32(vals: &Array<F32>) -> U32
fn Array::sort_f64_paired(vals: &Array<F64>, payload: &Array<U32>) -> U32
fn Array::is_sorted_f64(items: &Array<F64>) -> Bool
fn Array::is_sorted_f32(items: &Array<F32>) -> Bool
fn Array::binary_search_f64(items: &Array<F64>, target: F64) -> SearchResult
fn Array::binary_search_f32(items: &Array<F32>, target: F32) -> SearchResult
fn Array::sort_f64_bits(vals: &Array<U64>) -> U32
fn Array::sort_f32_bits(vals: &Array<U32>) -> U32
fn Array::sort_f64_bits_paired(vals: &Array<U64>, payload: &Array<U32>) -> U32
fn Array::sort_u32_by(items: &Array<U32>, cmp: fn(U32, U32) -> I32) -> U32
fn Array::sort_i32_by(items: &Array<I32>, cmp: fn(I32, I32) -> I32) -> U32
fn Array::sort_u64_by(items: &Array<U64>, cmp: fn(U64, U64) -> I32) -> U32
fn Array::sort_i64_by(items: &Array<I64>, cmp: fn(I64, I64) -> I32) -> U32
fn dedup<T: eq>(items: &Array<T>) -> U32
fn nth_element<T: ord>(items: &Array<T>, k: U32) -> T
fn Array::dedup<T: eq>(items: &Array<T>) -> U32
fn Array::nth_element<T: ord>(items: &Array<T>, k: U32) -> T`],
    ['hash', "Hash maps and sets", `
struct HashMap<K: hash + eq, V>
struct HashSet<T: hash + eq>
struct StringMap<V>
type StringSet
fn HashMap::new<K: hash + eq, V>() -> HashMap<K, V>
fn HashMap::with_capacity<K: hash + eq, V>(capacity: U32) -> HashMap<K, V>
fn HashMap::new_seeded<K: hash + eq, V>(seed: U64) -> HashMap<K, V>
fn HashMap::put<K: hash + eq, V>(self: &HashMap<K, V>, key: K, value: V) -> Bool
fn HashMap::get<K: hash + eq, V>(self: &HashMap<K, V>, key: K, fallback: V) -> V
fn HashMap::get_opt<K: hash + eq, V>(self: &HashMap<K, V>, key: K) -> Option<V>
fn HashMap::get_or_insert<K: hash + eq, V>(self: &HashMap<K, V>, key: K, default_value: V) -> V
fn HashMap::contains<K: hash + eq, V>(self: &HashMap<K, V>, key: K) -> Bool
fn HashMap::remove<K: hash + eq, V>(self: &HashMap<K, V>, key: K) -> Bool
fn HashMap::remove_opt<K: hash + eq, V>(self: &HashMap<K, V>, key: K) -> Option<V>
fn HashMap::len<K: hash + eq, V>(self: &HashMap<K, V>) -> U32
fn HashMap::is_empty<K: hash + eq, V>(self: &HashMap<K, V>) -> Bool
fn HashMap::clear<K: hash + eq, V>(self: &HashMap<K, V>) -> U32
fn HashMap::reserve<K: hash + eq, V>(self: &HashMap<K, V>, additional: U32) -> U32
fn HashMap::keys<K: hash + eq, V>(self: &HashMap<K, V>, output: &Array<K>) -> U32
fn HashMap::values<K: hash + eq, V>(self: &HashMap<K, V>, output: &Array<V>) -> U32
fn HashSet::new<T: hash + eq>() -> HashSet<T>
fn HashSet::with_capacity<T: hash + eq>(capacity: U32) -> HashSet<T>
fn HashSet::new_seeded<T: hash + eq>(seed: U64) -> HashSet<T>
fn HashSet::add<T: hash + eq>(self: &HashSet<T>, key: T) -> Bool
fn HashSet::contains<T: hash + eq>(self: &HashSet<T>, key: T) -> Bool
fn HashSet::remove<T: hash + eq>(self: &HashSet<T>, key: T) -> Bool
fn HashSet::len<T: hash + eq>(self: &HashSet<T>) -> U32
fn HashSet::is_empty<T: hash + eq>(self: &HashSet<T>) -> Bool
fn HashSet::clear<T: hash + eq>(self: &HashSet<T>) -> U32
fn HashSet::reserve<T: hash + eq>(self: &HashSet<T>, additional: U32) -> U32
fn HashSet::to_array<T: hash + eq>(self: &HashSet<T>, output: &Array<T>) -> U32
fn StringMap::new<V>() -> StringMap<V>
fn StringMap::with_capacity<V>(capacity: U32) -> StringMap<V>
fn StringMap::new_seeded<V>(seed: U64) -> StringMap<V>
fn StringMap::put<V>(self: &StringMap<V>, key: String, value: V) -> Bool
fn StringMap::put_slice<V>(self: &StringMap<V>, bytes: &Array<U8>, start: U32, len: U32, value: V) -> Bool
fn StringMap::get<V>(self: &StringMap<V>, key: String, fallback: V) -> V
fn StringMap::get_slice<V>(self: &StringMap<V>, bytes: &Array<U8>, start: U32, len: U32, fallback: V) -> V
fn StringMap::get_opt<V>(self: &StringMap<V>, key: String) -> Option<V>
fn StringMap::get_slice_opt<V>(self: &StringMap<V>, bytes: &Array<U8>, start: U32, len: U32) -> Option<V>
fn StringMap::get_or_insert<V>(self: &StringMap<V>, key: String, default_value: V) -> V
fn StringMap::inc<V: add + default>(self: &StringMap<V>, key: String, delta: V) -> V
fn StringMap::inc_slice<V: add + default>(self: &StringMap<V>, bytes: &Array<U8>, start: U32, len: U32, delta: V) -> V
fn StringMap::contains<V>(self: &StringMap<V>, key: String) -> Bool
fn StringMap::contains_slice<V>(self: &StringMap<V>, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn StringMap::remove<V>(self: &StringMap<V>, key: String) -> Bool
fn StringMap::remove_slice<V>(self: &StringMap<V>, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn StringMap::len<V>(self: &StringMap<V>) -> U32
fn StringMap::is_empty<V>(self: &StringMap<V>) -> Bool
fn StringMap::clear<V>(self: &StringMap<V>) -> U32
fn StringMap::reserve<V>(self: &StringMap<V>, additional: U32) -> U32
fn StringMap::compact<V>(self: &StringMap<V>) -> StringMap<V>
fn StringSet::new() -> StringSet
fn StringSet::with_capacity(capacity: U32) -> StringSet
fn StringSet::new_seeded(seed: U64) -> StringSet
fn StringSet::add(self: &StringSet, key: String) -> Bool
fn StringSet::add_slice(self: &StringSet, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn StringSet::contains(self: &StringSet, key: String) -> Bool
fn StringSet::contains_slice(self: &StringSet, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn StringSet::remove(self: &StringSet, key: String) -> Bool
fn StringSet::remove_slice(self: &StringSet, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn StringSet::len(self: &StringSet) -> U32
fn StringSet::is_empty(self: &StringSet) -> Bool
fn StringSet::clear(self: &StringSet) -> U32
fn StringSet::reserve(self: &StringSet, additional: U32) -> U32
fn StringSet::compact(self: &StringSet) -> StringSet`],
    ['btree', "Maps and sets kept in order", `
struct BTreeEntry<K, V>
struct BTreeMap<K: ord, V>
struct BTreeSet<T: ord>
fn BTreeMap::new<K: ord, V>() -> BTreeMap<K, V>
fn BTreeMap::len<K: ord, V>(self: &BTreeMap<K, V>) -> U32
fn BTreeMap::is_empty<K: ord, V>(self: &BTreeMap<K, V>) -> Bool
fn BTreeMap::clear<K: ord, V>(self: &BTreeMap<K, V>) -> U32
fn BTreeMap::put<K: ord, V>(self: &BTreeMap<K, V>, key: K, value: V) -> Bool
fn BTreeMap::get<K: ord, V>(self: &BTreeMap<K, V>, key: K, fallback: V) -> V
fn BTreeMap::get_opt<K: ord, V>(self: &BTreeMap<K, V>, key: K) -> Option<V>
fn BTreeMap::contains<K: ord, V>(self: &BTreeMap<K, V>, key: K) -> Bool
fn BTreeMap::remove<K: ord, V>(self: &BTreeMap<K, V>, key: K) -> Bool
fn BTreeMap::remove_opt<K: ord, V>(self: &BTreeMap<K, V>, key: K) -> Option<V>
fn BTreeMap::min<K: ord, V>(self: &BTreeMap<K, V>) -> Option<BTreeEntry<K, V>>
fn BTreeMap::max<K: ord, V>(self: &BTreeMap<K, V>) -> Option<BTreeEntry<K, V>>
fn BTreeMap::pop_min_key<K: ord, V>(self: &BTreeMap<K, V>, fallback: K) -> K
fn BTreeMap::pop_max_key<K: ord, V>(self: &BTreeMap<K, V>, fallback: K) -> K
fn BTreeMap::pop_min<K: ord, V>(self: &BTreeMap<K, V>) -> Option<BTreeEntry<K, V>>
fn BTreeMap::pop_max<K: ord, V>(self: &BTreeMap<K, V>) -> Option<BTreeEntry<K, V>>
fn BTreeMap::min_key<K: ord, V>(self: &BTreeMap<K, V>, fallback: K) -> K
fn BTreeMap::max_key<K: ord, V>(self: &BTreeMap<K, V>, fallback: K) -> K
fn BTreeMap::lower_key<K: ord, V>(self: &BTreeMap<K, V>, key: K, fallback: K) -> K
fn BTreeMap::upper_key<K: ord, V>(self: &BTreeMap<K, V>, key: K, fallback: K) -> K
fn BTreeMap::lower_bound<K: ord, V>(self: &BTreeMap<K, V>, key: K) -> Option<BTreeEntry<K, V>>
fn BTreeMap::upper_bound<K: ord, V>(self: &BTreeMap<K, V>, key: K) -> Option<BTreeEntry<K, V>>
fn BTreeMap::range_keys<K: ord, V>(self: &BTreeMap<K, V>, lo: Bound<K>, hi: Bound<K>, out_keys: &Array<K>) -> U32
fn BTreeMap::range_entries<K: ord, V>(self: &BTreeMap<K, V>, lo: Bound<K>, hi: Bound<K>, out_keys: &Array<K>, out_vals: &Array<V>) -> U32
fn BTreeSet::new<T: ord>() -> BTreeSet<T>
fn BTreeSet::len<T: ord>(self: &BTreeSet<T>) -> U32
fn BTreeSet::is_empty<T: ord>(self: &BTreeSet<T>) -> Bool
fn BTreeSet::clear<T: ord>(self: &BTreeSet<T>) -> U32
fn BTreeSet::add<T: ord>(self: &BTreeSet<T>, key: T) -> Bool
fn BTreeSet::contains<T: ord>(self: &BTreeSet<T>, key: T) -> Bool
fn BTreeSet::remove<T: ord>(self: &BTreeSet<T>, key: T) -> Bool
fn BTreeSet::min<T: ord>(self: &BTreeSet<T>) -> Option<T>
fn BTreeSet::max<T: ord>(self: &BTreeSet<T>) -> Option<T>
fn BTreeSet::pop_min<T: ord>(self: &BTreeSet<T>) -> Option<T>
fn BTreeSet::pop_max<T: ord>(self: &BTreeSet<T>) -> Option<T>
fn BTreeSet::lower_bound<T: ord>(self: &BTreeSet<T>, key: T) -> Option<T>
fn BTreeSet::upper_bound<T: ord>(self: &BTreeSet<T>, key: T) -> Option<T>
fn BTreeSet::range<T: ord>(self: &BTreeSet<T>, lo: Bound<T>, hi: Bound<T>, out: &Array<T>) -> U32`],
    ['deque', "Add and remove at both ends", `
struct Deque<T>
fn Deque::new<T>() -> Deque<T>
fn Deque::with_capacity<T>(capacity: U32) -> Deque<T>
fn Deque::len<T>(self: &Deque<T>) -> U32
fn Deque::is_empty<T>(self: &Deque<T>) -> Bool
fn Deque::clear<T>(self: &Deque<T>) -> U32
fn Deque::push_back<T>(self: &Deque<T>, value: T) -> U32
fn Deque::push_front<T>(self: &Deque<T>, value: T) -> U32
fn Deque::peek_front_opt<T>(self: &Deque<T>) -> Option<T>
fn Deque::peek_back_opt<T>(self: &Deque<T>) -> Option<T>
fn Deque::peek_front<T>(self: &Deque<T>, fallback: T) -> T
fn Deque::peek_back<T>(self: &Deque<T>, fallback: T) -> T
fn Deque::pop_front_opt<T>(self: &Deque<T>) -> Option<T>
fn Deque::pop_back_opt<T>(self: &Deque<T>) -> Option<T>
fn Deque::pop_front<T>(self: &Deque<T>, fallback: T) -> T
fn Deque::pop_back<T>(self: &Deque<T>, fallback: T) -> T
fn Deque::drain_front<T>(self: &Deque<T>, output: &Array<T>, limit: U32) -> U32
fn Deque::get<T>(self: &Deque<T>, index: U32) -> T
fn Deque::set<T>(self: &Deque<T>, index: U32, value: T) -> T
fn Deque::rotate_left<T>(self: &Deque<T>, steps: U32) -> U32
fn Deque::rotate_right<T>(self: &Deque<T>, steps: U32) -> U32`],
    ['heap', "Always take the smallest or largest", `
type BinaryHeap<T: ord>
type MaxHeap<T: ord>
fn BinaryHeap::new<T: ord>() -> BinaryHeap<T>
fn BinaryHeap::with_capacity<T: ord>(capacity: U32) -> BinaryHeap<T>
fn BinaryHeap::from_array<T: ord>(values: &Array<T>) -> BinaryHeap<T>
fn BinaryHeap::len<T: ord>(self: &BinaryHeap<T>) -> U32
fn BinaryHeap::is_empty<T: ord>(self: &BinaryHeap<T>) -> Bool
fn BinaryHeap::clear<T: ord>(self: &BinaryHeap<T>) -> U32
fn BinaryHeap::push<T: ord>(self: &BinaryHeap<T>, value: T) -> U32
fn BinaryHeap::peek_opt<T: ord>(self: &BinaryHeap<T>) -> Option<T>
fn BinaryHeap::peek<T: ord>(self: &BinaryHeap<T>, fallback: T) -> T
fn BinaryHeap::pop_opt<T: ord>(self: &BinaryHeap<T>) -> Option<T>
fn BinaryHeap::pop<T: ord>(self: &BinaryHeap<T>, fallback: T) -> T
fn BinaryHeap::push_pop<T: ord>(self: &BinaryHeap<T>, value: T) -> T
fn BinaryHeap::replace<T: ord>(self: &BinaryHeap<T>, value: T, fallback: T) -> T
fn MaxHeap::new<T: ord>() -> MaxHeap<T>
fn MaxHeap::with_capacity<T: ord>(capacity: U32) -> MaxHeap<T>
fn MaxHeap::from_array<T: ord>(values: &Array<T>) -> MaxHeap<T>
fn MaxHeap::len<T: ord>(self: &MaxHeap<T>) -> U32
fn MaxHeap::is_empty<T: ord>(self: &MaxHeap<T>) -> Bool
fn MaxHeap::clear<T: ord>(self: &MaxHeap<T>) -> U32
fn MaxHeap::push<T: ord>(self: &MaxHeap<T>, value: T) -> U32
fn MaxHeap::peek_opt<T: ord>(self: &MaxHeap<T>) -> Option<T>
fn MaxHeap::peek<T: ord>(self: &MaxHeap<T>, fallback: T) -> T
fn MaxHeap::pop_opt<T: ord>(self: &MaxHeap<T>) -> Option<T>
fn MaxHeap::pop<T: ord>(self: &MaxHeap<T>, fallback: T) -> T
fn MaxHeap::push_pop<T: ord>(self: &MaxHeap<T>, value: T) -> T
fn MaxHeap::replace<T: ord>(self: &MaxHeap<T>, value: T, fallback: T) -> T`],
    ['lru', "A cache that drops the oldest", `
struct LruCache<K: hash + eq, V>
fn LruCache::new<K: hash + eq, V>(capacity: U32) -> LruCache<K, V>
fn LruCache::new_seeded<K: hash + eq, V>(capacity: U32, seed: U64) -> LruCache<K, V>
fn LruCache::get<K: hash + eq, V>(self: &LruCache<K, V>, key: K, fallback: V) -> V
fn LruCache::get_opt<K: hash + eq, V>(self: &LruCache<K, V>, key: K) -> Option<V>
fn LruCache::get_or_put<K: hash + eq, V>(self: &LruCache<K, V>, key: K, value: V, fallback: V) -> V
fn LruCache::peek<K: hash + eq, V>(self: &LruCache<K, V>, key: K) -> Option<V>
fn LruCache::put<K: hash + eq, V>(self: &LruCache<K, V>, key: K, value: V) -> U32
fn LruCache::contains<K: hash + eq, V>(self: &LruCache<K, V>, key: K) -> Bool
fn LruCache::remove<K: hash + eq, V>(self: &LruCache<K, V>, key: K) -> Bool
fn LruCache::clear<K: hash + eq, V>(self: &LruCache<K, V>) -> U32
fn LruCache::len<K: hash + eq, V>(self: &LruCache<K, V>) -> U32
fn LruCache::is_empty<K: hash + eq, V>(self: &LruCache<K, V>) -> Bool
fn LruCache::capacity<K: hash + eq, V>(self: &LruCache<K, V>) -> U32
fn LruCache::hits<K: hash + eq, V>(self: &LruCache<K, V>) -> U32
fn LruCache::misses<K: hash + eq, V>(self: &LruCache<K, V>) -> U32`],
    ['bitset', "Sets of small numbers", `
type BitSet
fn BitSet::new(num_bits: U32) -> BitSet
fn BitSet::len_bits(self: &BitSet) -> U32
fn BitSet::is_empty(self: &BitSet) -> Bool
fn BitSet::clear(self: &BitSet) -> U32
fn BitSet::fill(self: &BitSet) -> U32
fn BitSet::test(self: &BitSet, bit: U32) -> Bool
fn BitSet::set(self: &BitSet, bit: U32) -> Bool
fn BitSet::reset(self: &BitSet, bit: U32) -> Bool
fn BitSet::toggle(self: &BitSet, bit: U32) -> Bool
fn BitSet::count(self: &BitSet) -> U32
fn BitSet::and(self: &BitSet, other: &BitSet) -> U32
fn BitSet::or(self: &BitSet, other: &BitSet) -> U32
fn BitSet::xor(self: &BitSet, other: &BitSet) -> U32
fn BitSet::and_not(self: &BitSet, other: &BitSet) -> U32
fn BitSet::next_set(self: &BitSet, from: U32) -> Option<U32>
fn BitSet::next_set_or(self: &BitSet, from: U32, fallback: U32) -> U32
fn BitSet::next_clear(self: &BitSet, from: U32) -> Option<U32>
fn BitSet::next_clear_or(self: &BitSet, from: U32, fallback: U32) -> U32
fn BitSet::first_set(self: &BitSet) -> Option<U32>
fn BitSet::last_set(self: &BitSet) -> Option<U32>
fn BitSet::intersects(self: &BitSet, other: &BitSet) -> Bool
fn BitSet::is_subset(self: &BitSet, other: &BitSet) -> Bool
fn BitSet::equals(self: &BitSet, other: &BitSet) -> Bool`],
    ['bloom', "Quick \"probably seen it\" checks", `
type BloomFilter<T: hash>
type MiniBloom<T: hash>
fn mini_bloom_empty<T: hash>() -> MiniBloom<T>
fn mini_bloom_raw<T: hash>(filter: MiniBloom<T>) -> U64
fn mini_bloom_eq<T: hash>(left: MiniBloom<T>, right: MiniBloom<T>) -> Bool
fn mini_bloom_insert<T: hash>(filter: MiniBloom<T>, key: T) -> MiniBloom<T>
fn mini_bloom_may_contain<T: hash>(filter: MiniBloom<T>, key: T) -> Bool
fn mini_bloom_union<T: hash>(left: MiniBloom<T>, right: MiniBloom<T>) -> MiniBloom<T>
fn MiniBloom::empty<T: hash>() -> MiniBloom<T>
fn MiniBloom::raw<T: hash>(filter: MiniBloom<T>) -> U64
fn MiniBloom::eq<T: hash>(left: MiniBloom<T>, right: MiniBloom<T>) -> Bool
fn MiniBloom::insert<T: hash>(filter: MiniBloom<T>, key: T) -> MiniBloom<T>
fn MiniBloom::may_contain<T: hash>(filter: MiniBloom<T>, key: T) -> Bool
fn MiniBloom::union<T: hash>(left: MiniBloom<T>, right: MiniBloom<T>) -> MiniBloom<T>
fn BloomFilter::new<T: hash>(expected_items: U32, bits_per_item: U32) -> BloomFilter<T>
fn BloomFilter::new_seeded<T: hash>(expected_items: U32, bits_per_item: U32, seed: U64) -> BloomFilter<T>
fn BloomFilter::insert<T: hash>(self: &BloomFilter<T>, key: T) -> U32
fn BloomFilter::may_contain<T: hash>(self: &BloomFilter<T>, key: T) -> Bool
fn BloomFilter::insert_u64<T: hash>(self: &BloomFilter<T>, key: U64) -> U32
fn BloomFilter::may_contain_u64<T: hash>(self: &BloomFilter<T>, key: U64) -> Bool
fn BloomFilter::insert_string<T: hash>(self: &BloomFilter<T>, text: String) -> U32
fn BloomFilter::may_contain_string<T: hash>(self: &BloomFilter<T>, text: String) -> Bool
fn BloomFilter::insert_slice<T: hash>(self: &BloomFilter<T>, bytes: &Array<U8>, start: U32, len: U32) -> U32
fn BloomFilter::may_contain_slice<T: hash>(self: &BloomFilter<T>, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn BloomFilter::clear<T: hash>(self: &BloomFilter<T>) -> U32
fn BloomFilter::union<T: hash>(self: &BloomFilter<T>, other: &BloomFilter<T>) -> Bool`],
    ['trie', "Look up words by prefix", `
type Interner
struct TrieMatch<V>
struct ByteTrie<V>
fn Interner::new() -> Interner
fn Interner::with_capacity(capacity: U32) -> Interner
fn Interner::intern(self: &Interner, text: String) -> U32
fn Interner::intern_slice(self: &Interner, bytes: &Array<U8>, start: U32, len: U32) -> U32
fn Interner::lookup(self: &Interner, text: String) -> Option<U32>
fn Interner::lookup_slice(self: &Interner, bytes: &Array<U8>, start: U32, len: U32) -> Option<U32>
fn Interner::resolve(self: &Interner, id: U32, output: &Array<U8>) -> Bool
fn Interner::len(self: &Interner) -> U32
fn Interner::str_len(self: &Interner, id: U32) -> Option<U32>
fn ByteTrie::new<V>() -> ByteTrie<V>
fn ByteTrie::len<V>(self: &ByteTrie<V>) -> U32
fn ByteTrie::is_empty<V>(self: &ByteTrie<V>) -> Bool
fn ByteTrie::put_slice<V>(self: &ByteTrie<V>, bytes: &Array<U8>, start: U32, len: U32, value: V) -> Bool
fn ByteTrie::get_slice<V>(self: &ByteTrie<V>, bytes: &Array<U8>, start: U32, len: U32, fallback: V) -> V
fn ByteTrie::get_slice_opt<V>(self: &ByteTrie<V>, bytes: &Array<U8>, start: U32, len: U32) -> Option<V>
fn ByteTrie::contains_slice<V>(self: &ByteTrie<V>, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn ByteTrie::prefix_count_slice<V>(self: &ByteTrie<V>, bytes: &Array<U8>, start: U32, len: U32) -> U32
fn ByteTrie::longest_prefix_slice<V>(self: &ByteTrie<V>, bytes: &Array<U8>, start: U32, len: U32) -> Option<TrieMatch<V>>
fn ByteTrie::remove_slice<V>(self: &ByteTrie<V>, bytes: &Array<U8>, start: U32, len: U32) -> Bool
fn ByteTrie::put<V>(self: &ByteTrie<V>, key: String, value: V) -> Bool
fn ByteTrie::get<V>(self: &ByteTrie<V>, key: String, fallback: V) -> V
fn ByteTrie::get_opt<V>(self: &ByteTrie<V>, key: String) -> Option<V>
fn ByteTrie::contains<V>(self: &ByteTrie<V>, key: String) -> Bool
fn ByteTrie::prefix_count<V>(self: &ByteTrie<V>, prefix: String) -> U32
fn ByteTrie::has_prefix<V>(self: &ByteTrie<V>, prefix: String) -> Bool
fn ByteTrie::longest_prefix<V>(self: &ByteTrie<V>, text: String) -> Option<TrieMatch<V>>
fn ByteTrie::remove<V>(self: &ByteTrie<V>, key: String) -> Bool`],
    ['arena', "Stable handles to items that come and go", `
struct SlotMap<V>
type SlotKey<V>
fn slotkey_raw<V>(key: SlotKey<V>) -> U64
fn slotkey_from_raw<V>(raw: U64) -> SlotKey<V>
fn slotkey_eq<V>(a: SlotKey<V>, b: SlotKey<V>) -> Bool
fn slotkey_index<V>(key: SlotKey<V>) -> U32
fn slotkey_generation<V>(key: SlotKey<V>) -> U32
fn SlotKey::raw<V>(key: SlotKey<V>) -> U64
fn SlotKey::from_raw<V>(raw: U64) -> SlotKey<V>
fn SlotKey::eq<V>(a: SlotKey<V>, b: SlotKey<V>) -> Bool
fn SlotKey::index<V>(key: SlotKey<V>) -> U32
fn SlotKey::generation<V>(key: SlotKey<V>) -> U32
fn SlotMap::new<V>() -> SlotMap<V>
fn SlotMap::with_capacity<V>(capacity: U32) -> SlotMap<V>
fn SlotMap::insert<V>(self: &SlotMap<V>, value: V) -> SlotKey<V>
fn SlotMap::get<V>(self: &SlotMap<V>, key: SlotKey<V>) -> Option<V>
fn SlotMap::get_or<V>(self: &SlotMap<V>, key: SlotKey<V>, fallback: V) -> V
fn SlotMap::set<V>(self: &SlotMap<V>, key: SlotKey<V>, value: V) -> Bool
fn SlotMap::remove<V>(self: &SlotMap<V>, key: SlotKey<V>) -> Option<V>
fn SlotMap::delete<V>(self: &SlotMap<V>, key: SlotKey<V>) -> Bool
fn SlotMap::contains<V>(self: &SlotMap<V>, key: SlotKey<V>) -> Bool
fn SlotMap::len<V>(self: &SlotMap<V>) -> U32
fn SlotMap::is_empty<V>(self: &SlotMap<V>) -> Bool
fn SlotMap::clear<V>(self: &SlotMap<V>) -> U32
fn SlotMap::dense_key<V>(self: &SlotMap<V>, idx: U32) -> SlotKey<V>
fn SlotMap::dense_val<V>(self: &SlotMap<V>, idx: U32) -> V`],
    ['disjoint_set', "Track which things are connected", `
type DisjointSet
fn DisjointSet::new(count: U32) -> DisjointSet
fn DisjointSet::find(self: &DisjointSet, x: U32) -> U32
fn DisjointSet::union(self: &DisjointSet, a: U32, b: U32) -> Bool
fn DisjointSet::connected(self: &DisjointSet, a: U32, b: U32) -> Bool
fn DisjointSet::component_size(self: &DisjointSet, x: U32) -> U32
fn DisjointSet::components(self: &DisjointSet) -> U32
fn DisjointSet::len(self: &DisjointSet) -> U32
fn DisjointSet::add(self: &DisjointSet) -> U32
fn DisjointSet::reset(self: &DisjointSet) -> U32`],
    ['fenwick', "Running totals you can update", `
type FenwickTree<T: add + sub + default>
fn FenwickTree::new<T: add + sub + default>(n: U32) -> FenwickTree<T>
fn FenwickTree::from_array<T: add + sub + default>(values: &Array<T>) -> FenwickTree<T>
fn FenwickTree::len<T: add + sub + default>(self: &FenwickTree<T>) -> U32
fn FenwickTree::add<T: add + sub + default>(self: &FenwickTree<T>, index: U32, delta: T) -> U32
fn FenwickTree::prefix_sum<T: add + sub + default>(self: &FenwickTree<T>, count: U32) -> T
fn FenwickTree::range_sum<T: add + sub + default>(self: &FenwickTree<T>, start: U32, end: U32) -> T
fn FenwickTree::get<T: add + sub + default>(self: &FenwickTree<T>, index: U32) -> T
fn FenwickTree::set<T: add + sub + default>(self: &FenwickTree<T>, index: U32, value: T) -> U32
fn FenwickTree::lower_bound<T: add + sub + default + ord>(self: &FenwickTree<T>, target: T) -> Option<U32>
fn FenwickTree::lower_bound_scan<T: add + sub + default + ord>(self: &FenwickTree<T>, target: T) -> Option<U32>`],
    ['option', "Helpers for Option", `
fn option_is_some<t>(opt: Option<t>) -> Bool
fn option_is_none<t>(opt: Option<t>) -> Bool
fn option_unwrap_or<t>(opt: Option<t>, fallback: t) -> t
recursive fn option_unwrap<t>(opt: Option<t>) -> t
fn option_ok_or<t, e>(opt: Option<t>, err: e) -> Result<t, e>
fn option_and<t, u>(first: Option<t>, second: Option<u>) -> Option<u>
fn option_or<t>(first: Option<t>, second: Option<t>) -> Option<t>
fn option_xor<t>(first: Option<t>, second: Option<t>) -> Option<t>
fn option_from_bool<t>(cond: Bool, value: t) -> Option<t>
fn option_keep_if<t>(opt: Option<t>, keep: Bool) -> Option<t>
fn option_flatten<t>(opt: Option<Option<t>>) -> Option<t>
fn option_zip<t, u>(first: Option<t>, second: Option<u>) -> Option<(t, u)>
fn option_transpose<t, e>(opt: Option<Result<t, e>>) -> Result<Option<t>, e>
fn option_map<t, u>(opt: Option<t>, f: fn(t) -> u) -> Option<u>
fn option_map_or<t, u>(opt: Option<t>, fallback: u, f: fn(t) -> u) -> u
fn option_map_or_else<t, u>(opt: Option<t>, default_f: fn() -> u, f: fn(t) -> u) -> u
fn option_filter<t>(opt: Option<t>, pred: fn(t) -> Bool) -> Option<t>
fn option_unwrap_or_else<t>(opt: Option<t>, f: fn() -> t) -> t
fn option_ok_or_else<t, e>(opt: Option<t>, err_f: fn() -> e) -> Result<t, e>
fn option_is_some_and<t>(opt: Option<t>, pred: fn(t) -> Bool) -> Bool
fn option_is_none_or<t>(opt: Option<t>, pred: fn(t) -> Bool) -> Bool
fn option_zip_with<t, u, v>(first: Option<t>, second: Option<u>, f: fn(t, u) -> v) -> Option<v>
fn option_inspect<t>(opt: Option<t>, f: fn(t) -> Unit) -> Option<t>
fn Option::is_some<t>(opt: Option<t>) -> Bool
fn Option::is_none<t>(opt: Option<t>) -> Bool
fn Option::unwrap_or<t>(opt: Option<t>, fallback: t) -> t
fn Option::unwrap<t>(opt: Option<t>) -> t
fn Option::ok_or<t, e>(opt: Option<t>, err: e) -> Result<t, e>
fn Option::and<t, u>(first: Option<t>, second: Option<u>) -> Option<u>
fn Option::or<t>(first: Option<t>, second: Option<t>) -> Option<t>
fn Option::xor<t>(first: Option<t>, second: Option<t>) -> Option<t>
fn Option::from_bool<t>(cond: Bool, value: t) -> Option<t>
fn Option::keep_if<t>(opt: Option<t>, keep: Bool) -> Option<t>
fn Option::flatten<t>(opt: Option<Option<t>>) -> Option<t>
fn Option::zip<t, u>(first: Option<t>, second: Option<u>) -> Option<(t, u)>
fn Option::transpose<t, e>(opt: Option<Result<t, e>>) -> Result<Option<t>, e>
fn Option::map<t, u>(opt: Option<t>, f: fn(t) -> u) -> Option<u>
fn Option::map_or<t, u>(opt: Option<t>, fallback: u, f: fn(t) -> u) -> u
fn Option::map_or_else<t, u>(opt: Option<t>, default_f: fn() -> u, f: fn(t) -> u) -> u
fn Option::filter<t>(opt: Option<t>, pred: fn(t) -> Bool) -> Option<t>
fn Option::unwrap_or_else<t>(opt: Option<t>, f: fn() -> t) -> t
fn Option::ok_or_else<t, e>(opt: Option<t>, err_f: fn() -> e) -> Result<t, e>
fn Option::is_some_and<t>(opt: Option<t>, pred: fn(t) -> Bool) -> Bool
fn Option::is_none_or<t>(opt: Option<t>, pred: fn(t) -> Bool) -> Bool
fn Option::zip_with<t, u, v>(first: Option<t>, second: Option<u>, f: fn(t, u) -> v) -> Option<v>
fn Option::inspect<t>(opt: Option<t>, f: fn(t) -> Unit) -> Option<t>`],
    ['types', "Shared types: errors, ranges, ordering", `
enum Ordering
enum Either<l, r>
enum ControlFlow<b, c>
enum Bound<t>
enum EntryState<v>
enum SearchResult
enum CollectionError
enum IoError
enum Poll<t>
struct Range<t>
fn collection_error_name(err: CollectionError) -> String
fn io_error_name(err: IoError) -> String
fn io_error_from_code(code: I32) -> IoError
fn ordering_reverse(ord: Ordering) -> Ordering
fn ordering_then(first: Ordering, second: Ordering) -> Ordering
fn ordering_is_less(ord: Ordering) -> Bool
fn ordering_is_equal(ord: Ordering) -> Bool
fn ordering_is_greater(ord: Ordering) -> Bool
fn ordering_is_le(ord: Ordering) -> Bool
fn ordering_is_ge(ord: Ordering) -> Bool
fn ordering_to_i32(ord: Ordering) -> I32
fn ordering_from_i32(value: I32) -> Ordering
fn cmp_u8(a: U8, b: U8) -> Ordering
fn cmp_u32(a: U32, b: U32) -> Ordering
fn cmp_i32(a: I32, b: I32) -> Ordering
fn cmp_u64(a: U64, b: U64) -> Ordering
fn cmp_i64(a: I64, b: I64) -> Ordering
fn cmp_f32(a: F32, b: F32) -> Ordering
fn cmp_f64(a: F64, b: F64) -> Ordering
fn min_u8(a: U8, b: U8) -> U8
fn max_u8(a: U8, b: U8) -> U8
fn clamp_u8(value: U8, lo: U8, hi: U8) -> U8
fn min_i8(a: I8, b: I8) -> I8
fn max_i8(a: I8, b: I8) -> I8
fn clamp_i8(value: I8, lo: I8, hi: I8) -> I8
fn min_u16(a: U16, b: U16) -> U16
fn max_u16(a: U16, b: U16) -> U16
fn clamp_u16(value: U16, lo: U16, hi: U16) -> U16
fn min_i16(a: I16, b: I16) -> I16
fn max_i16(a: I16, b: I16) -> I16
fn clamp_i16(value: I16, lo: I16, hi: I16) -> I16
fn min_usize(a: USize, b: USize) -> USize
fn max_usize(a: USize, b: USize) -> USize
fn clamp_usize(value: USize, lo: USize, hi: USize) -> USize
fn min_isize(a: ISize, b: ISize) -> ISize
fn max_isize(a: ISize, b: ISize) -> ISize
fn clamp_isize(value: ISize, lo: ISize, hi: ISize) -> ISize
fn min_f32(a: F32, b: F32) -> F32
fn max_f32(a: F32, b: F32) -> F32
fn clamp_f32(value: F32, lo: F32, hi: F32) -> F32
fn min_f64(a: F64, b: F64) -> F64
fn max_f64(a: F64, b: F64) -> F64
fn clamp_f64(value: F64, lo: F64, hi: F64) -> F64
fn min_u32(a: U32, b: U32) -> U32
fn max_u32(a: U32, b: U32) -> U32
fn clamp_u32(value: U32, lo: U32, hi: U32) -> U32
fn min_i32(a: I32, b: I32) -> I32
fn max_i32(a: I32, b: I32) -> I32
fn clamp_i32(value: I32, lo: I32, hi: I32) -> I32
fn min_u64(a: U64, b: U64) -> U64
fn max_u64(a: U64, b: U64) -> U64
fn clamp_u64(value: U64, lo: U64, hi: U64) -> U64
fn min_i64(a: I64, b: I64) -> I64
fn max_i64(a: I64, b: I64) -> I64
fn clamp_i64(value: I64, lo: I64, hi: I64) -> I64
fn result_is_ok<t, e>(res: Result<t, e>) -> Bool
fn result_is_err<t, e>(res: Result<t, e>) -> Bool
fn result_unwrap_or<t, e>(res: Result<t, e>, fallback: t) -> t
recursive fn result_unwrap<t, e>(res: Result<t, e>) -> t
fn result_ok<t, e>(res: Result<t, e>) -> Option<t>
fn result_err<t, e>(res: Result<t, e>) -> Option<e>
fn either_is_left<l, r>(value: Either<l, r>) -> Bool
fn either_is_right<l, r>(value: Either<l, r>) -> Bool
fn either_swap<l, r>(value: Either<l, r>) -> Either<r, l>
fn either_left<l, r>(value: Either<l, r>) -> Option<l>
fn either_right<l, r>(value: Either<l, r>) -> Option<r>
fn control_is_continue<b, c>(flow: ControlFlow<b, c>) -> Bool
fn control_is_break<b, c>(flow: ControlFlow<b, c>) -> Bool
fn control_break_value<b, c>(flow: ControlFlow<b, c>) -> Option<b>
fn control_continue_value<b, c>(flow: ControlFlow<b, c>) -> Option<c>
fn poll_is_ready<t>(p: Poll<t>) -> Bool
fn poll_is_pending<t>(p: Poll<t>) -> Bool
fn search_is_found(res: SearchResult) -> Bool
fn search_index(res: SearchResult) -> U32
fn range_new<t>(start: t, end: t) -> Range<t>
fn range_u32_len(r: Range<U32>) -> U32
fn range_u32_is_empty(r: Range<U32>) -> Bool
fn range_u32_contains(r: Range<U32>, value: U32) -> Bool
fn range_u64_len(r: Range<U64>) -> U64
fn range_u64_is_empty(r: Range<U64>) -> Bool
fn range_u64_contains(r: Range<U64>, value: U64) -> Bool
fn range_is_empty<T: ord>(r: Range<T>) -> Bool
fn range_contains<T: ord>(r: Range<T>, value: T) -> Bool
fn CollectionError::name(err: CollectionError) -> String
fn IoError::name(err: IoError) -> String
fn IoError::from_code(code: I32) -> IoError
fn Ordering::reverse(ord: Ordering) -> Ordering
fn Ordering::then(first: Ordering, second: Ordering) -> Ordering
fn Ordering::is_less(ord: Ordering) -> Bool
fn Ordering::is_equal(ord: Ordering) -> Bool
fn Ordering::is_greater(ord: Ordering) -> Bool
fn Ordering::is_le(ord: Ordering) -> Bool
fn Ordering::is_ge(ord: Ordering) -> Bool
fn Ordering::to_i32(ord: Ordering) -> I32
fn Ordering::from_i32(value: I32) -> Ordering
fn U8::cmp(a: U8, b: U8) -> Ordering
fn U8::min(a: U8, b: U8) -> U8
fn U8::max(a: U8, b: U8) -> U8
fn U8::clamp(value: U8, lo: U8, hi: U8) -> U8
fn I8::min(a: I8, b: I8) -> I8
fn I8::max(a: I8, b: I8) -> I8
fn I8::clamp(value: I8, lo: I8, hi: I8) -> I8
fn U16::min(a: U16, b: U16) -> U16
fn U16::max(a: U16, b: U16) -> U16
fn U16::clamp(value: U16, lo: U16, hi: U16) -> U16
fn I16::min(a: I16, b: I16) -> I16
fn I16::max(a: I16, b: I16) -> I16
fn I16::clamp(value: I16, lo: I16, hi: I16) -> I16
fn USize::min(a: USize, b: USize) -> USize
fn USize::max(a: USize, b: USize) -> USize
fn USize::clamp(value: USize, lo: USize, hi: USize) -> USize
fn ISize::min(a: ISize, b: ISize) -> ISize
fn ISize::max(a: ISize, b: ISize) -> ISize
fn ISize::clamp(value: ISize, lo: ISize, hi: ISize) -> ISize
fn U32::cmp(a: U32, b: U32) -> Ordering
fn U32::min(a: U32, b: U32) -> U32
fn U32::max(a: U32, b: U32) -> U32
fn U32::clamp(value: U32, lo: U32, hi: U32) -> U32
fn I32::cmp(a: I32, b: I32) -> Ordering
fn I32::min(a: I32, b: I32) -> I32
fn I32::max(a: I32, b: I32) -> I32
fn I32::clamp(value: I32, lo: I32, hi: I32) -> I32
fn U64::cmp(a: U64, b: U64) -> Ordering
fn U64::min(a: U64, b: U64) -> U64
fn U64::max(a: U64, b: U64) -> U64
fn U64::clamp(value: U64, lo: U64, hi: U64) -> U64
fn I64::cmp(a: I64, b: I64) -> Ordering
fn I64::min(a: I64, b: I64) -> I64
fn I64::max(a: I64, b: I64) -> I64
fn I64::clamp(value: I64, lo: I64, hi: I64) -> I64
fn F32::cmp(a: F32, b: F32) -> Ordering
fn F32::min(a: F32, b: F32) -> F32
fn F32::max(a: F32, b: F32) -> F32
fn F32::clamp(value: F32, lo: F32, hi: F32) -> F32
fn F64::cmp(a: F64, b: F64) -> Ordering
fn F64::min(a: F64, b: F64) -> F64
fn F64::max(a: F64, b: F64) -> F64
fn F64::clamp(value: F64, lo: F64, hi: F64) -> F64
fn Result::is_ok<t, e>(res: Result<t, e>) -> Bool
fn Result::is_err<t, e>(res: Result<t, e>) -> Bool
fn Result::unwrap_or<t, e>(res: Result<t, e>, fallback: t) -> t
fn Result::unwrap<t, e>(res: Result<t, e>) -> t
fn Result::ok<t, e>(res: Result<t, e>) -> Option<t>
fn Result::err<t, e>(res: Result<t, e>) -> Option<e>
fn Either::is_left<l, r>(value: Either<l, r>) -> Bool
fn Either::is_right<l, r>(value: Either<l, r>) -> Bool
fn Either::swap<l, r>(value: Either<l, r>) -> Either<r, l>
fn Either::left<l, r>(value: Either<l, r>) -> Option<l>
fn Either::right<l, r>(value: Either<l, r>) -> Option<r>
fn ControlFlow::is_continue<b, c>(flow: ControlFlow<b, c>) -> Bool
fn ControlFlow::is_break<b, c>(flow: ControlFlow<b, c>) -> Bool
fn ControlFlow::break_value<b, c>(flow: ControlFlow<b, c>) -> Option<b>
fn ControlFlow::continue_value<b, c>(flow: ControlFlow<b, c>) -> Option<c>
fn Poll::is_ready<t>(p: Poll<t>) -> Bool
fn Poll::is_pending<t>(p: Poll<t>) -> Bool
fn SearchResult::is_found(res: SearchResult) -> Bool
fn SearchResult::index(res: SearchResult) -> U32
fn Range::new<t>(start: t, end: t) -> Range<t>
fn Range::u32_len(r: Range<U32>) -> U32
fn Range::u32_is_empty(r: Range<U32>) -> Bool
fn Range::u32_contains(r: Range<U32>, value: U32) -> Bool
fn Range::u64_len(r: Range<U64>) -> U64
fn Range::u64_is_empty(r: Range<U64>) -> Bool
fn Range::u64_contains(r: Range<U64>, value: U64) -> Bool
fn Range::is_empty<T: ord>(r: Range<T>) -> Bool
fn Range::contains<T: ord>(r: Range<T>, value: T) -> Bool`],
  ]],
  ["Files and system", [
    ['io', "Read and print", `
type Reader
type Writer
fn Reader::from_bytes(src: &Array<U8>) -> Reader
fn Reader::from_str(text: String) -> Reader
fn Reader::from_writer(w: &Writer) -> Reader
fn Reader::empty() -> Reader
fn Reader::stdin_with_cap(buf_cap: U32) -> Reader
fn Reader::stdin() -> Reader
fn Reader::from_file_handle(handle: U32, buf_cap: U32) -> Reader
fn Reader::from_tcp_handle(handle: U32, buf_cap: U32) -> Reader
fn Reader::from_tls_handle(handle: U32, buf_cap: U32) -> Reader
fn Reader::set_limit(self: &Reader, limit: U64) -> Unit
fn Reader::buffered(self: &Reader) -> U32
fn Reader::total(self: &Reader) -> U64
fn Reader::is_eof(self: &Reader) -> Bool
fn Reader::err(self: &Reader) -> Option<IoError>
fn Reader::clear_err(self: &Reader) -> Unit
fn Reader::fill_more(self: &Reader) -> Result<U32, IoError>
fn Reader::peek_byte(self: &Reader) -> Result<Option<U8>, IoError>
fn Reader::take_byte(self: &Reader) -> Result<Option<U8>, IoError>
fn Reader::toss(self: &Reader, count: U32) -> U32
fn Reader::discard(self: &Reader, count: U64) -> Result<U64, IoError>
fn Reader::discard_exact(self: &Reader, count: U64) -> Result<Bool, IoError>
fn Reader::peek_bytes(self: &Reader, out: &Array<U8>, count: U32) -> Result<U32, IoError>
fn Reader::read_some(self: &Reader, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn Reader::read_exact(self: &Reader, out: &Array<U8>, count: U32) -> Result<Bool, IoError>
fn Reader::read_all(self: &Reader, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn Reader::take_delimiter_exclusive(self: &Reader, delim: U8, out: &Array<U8>, max_bytes: U32) -> Result<Option<U32>, IoError>
fn Reader::take_delimiter_inclusive(self: &Reader, delim: U8, out: &Array<U8>, max_bytes: U32) -> Result<Option<U32>, IoError>
fn Reader::read_line(self: &Reader, out: &Array<U8>, max_bytes: U32) -> Result<Option<U32>, IoError>
fn Reader::read_line_trim_cr(self: &Reader, out: &Array<U8>, max_bytes: U32) -> Result<Option<U32>, IoError>
fn Reader::take_u16_le(self: &Reader) -> Result<U32, IoError>
fn Reader::take_u16_be(self: &Reader) -> Result<U32, IoError>
fn Reader::take_u32_le(self: &Reader) -> Result<U32, IoError>
fn Reader::take_u32_be(self: &Reader) -> Result<U32, IoError>
fn Reader::take_u64_le(self: &Reader) -> Result<U64, IoError>
fn Reader::take_u64_be(self: &Reader) -> Result<U64, IoError>
fn Reader::stream_to(self: &Reader, w: &Writer, limit: U64) -> Result<U64, IoError>
fn Reader::stream_all(self: &Reader, w: &Writer) -> Result<U64, IoError>
fn Writer::to_memory_with_cap(buf_cap: U32) -> Writer
fn Writer::to_memory() -> Writer
fn Writer::discard() -> Writer
fn Writer::stdout_with_cap(buf_cap: U32) -> Writer
fn Writer::stdout() -> Writer
fn Writer::stderr_with_cap(buf_cap: U32) -> Writer
fn Writer::stderr() -> Writer
fn Writer::to_file_handle(handle: U32, buf_cap: U32) -> Writer
fn Writer::to_tcp_handle(handle: U32, buf_cap: U32) -> Writer
fn Writer::to_tls_handle(handle: U32, buf_cap: U32) -> Writer
fn Writer::buffered(self: &Writer) -> U32
fn Writer::total(self: &Writer) -> U64
fn Writer::err(self: &Writer) -> Option<IoError>
fn Writer::clear_err(self: &Writer) -> Unit
fn Writer::reset(self: &Writer) -> Unit
fn Writer::flush(self: &Writer) -> Result<Bool, IoError>
fn Writer::write_byte(self: &Writer, byte: U8) -> Result<Bool, IoError>
fn Writer::write_all(self: &Writer, src: &Array<U8>) -> Result<Bool, IoError>
fn Writer::write_slice(self: &Writer, src: &Array<U8>, start: U32, len: U32) -> Result<Bool, IoError>
fn Writer::write_view(self: &Writer, data: StrView) -> Result<Bool, IoError>
fn Writer::write_str(self: &Writer, text: String) -> Result<Bool, IoError>
fn Writer::splat_byte(self: &Writer, byte: U8, count: U32) -> Result<Bool, IoError>
fn Writer::write_u16_le(self: &Writer, value: U32) -> Result<Bool, IoError>
fn Writer::write_u16_be(self: &Writer, value: U32) -> Result<Bool, IoError>
fn Writer::write_u32_le(self: &Writer, value: U32) -> Result<Bool, IoError>
fn Writer::write_u32_be(self: &Writer, value: U32) -> Result<Bool, IoError>
fn Writer::write_u64_le(self: &Writer, value: U64) -> Result<Bool, IoError>
fn Writer::write_u64_be(self: &Writer, value: U64) -> Result<Bool, IoError>
fn Writer::write_dec_u32(self: &Writer, value: U32) -> Result<Bool, IoError>
fn Writer::write_dec_i32(self: &Writer, value: I32) -> Result<Bool, IoError>
fn Writer::write_dec_u64(self: &Writer, value: U64) -> Result<Bool, IoError>
fn Writer::write_dec_i64(self: &Writer, value: I64) -> Result<Bool, IoError>
fn Writer::write_hex_u64(self: &Writer, value: U64, upper: Bool) -> Result<Bool, IoError>
fn Writer::copy_bytes(self: &Writer, out: &Array<U8>) -> U32
fn write(text: String) -> Result<Bool, IoError>
fn write_ln(text: String) -> Result<Bool, IoError>
fn write_bytes(src: &Array<U8>) -> Result<Bool, IoError>
fn write_ln_bytes(src: &Array<U8>) -> Result<Bool, IoError>
fn write_err(text: String) -> Result<Bool, IoError>
fn write_err_ln(text: String) -> Result<Bool, IoError>
fn write_err_bytes(src: &Array<U8>) -> Result<Bool, IoError>
fn write_err_ln_bytes(src: &Array<U8>) -> Result<Bool, IoError>
fn read_in(out: &Array<U8>, max_bytes: U32) -> Result<Option<U32>, IoError>
fn read_in_all(out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>`],
    ['files', "Read or write a whole file", `
type LineScanner
struct Files
fn read_path(path: &Array<U8>, output: &Array<U8>, limit: U32) -> Bool
fn write_path(path: &Array<U8>, input: &Array<U8>) -> Bool
fn read_file(path: String, output: &Array<U8>, limit: U32) -> Bool
fn write_file(path: String, input: &Array<U8>) -> Bool
fn file_line(input: &Array<U8>, first: U32) -> U64
fn LineScanner::new(len: U32) -> LineScanner
fn LineScanner::pos(self: &LineScanner) -> U32
fn LineScanner::remaining(self: &LineScanner) -> U32
fn LineScanner::is_eof(self: &LineScanner) -> Bool
fn LineScanner::next(self: &LineScanner, content: &Array<U8>) -> Option<ByteSpan>
fn Files::read(path: String, output: &Array<U8>, limit: U32) -> Bool
fn Files::read_path(path: &Array<U8>, output: &Array<U8>, limit: U32) -> Bool
fn Files::write(path: String, input: &Array<U8>) -> Bool
fn Files::write_path(path: &Array<U8>, input: &Array<U8>) -> Bool
fn Files::line(input: &Array<U8>, first: U32) -> U64`],
    ['fs', "Files and folders", `
struct Dir
struct File
struct DirIter
enum FileKind
enum SeekFrom
struct FileStat
struct DirEntry
enum OpenFlags
fn fs_flag_read() -> U32
fn fs_flag_write() -> U32
fn fs_flag_create() -> U32
fn fs_flag_create_new() -> U32
fn fs_flag_truncate() -> U32
fn fs_flag_append() -> U32
fn OpenFlags::read() -> OpenFlags
fn OpenFlags::write() -> OpenFlags
fn OpenFlags::read_write() -> OpenFlags
fn OpenFlags::from_raw(bits: U32) -> OpenFlags
fn OpenFlags::raw(flags: OpenFlags) -> U32
fn OpenFlags::create(flags: OpenFlags) -> OpenFlags
fn OpenFlags::create_new(flags: OpenFlags) -> OpenFlags
fn OpenFlags::truncate(flags: OpenFlags) -> OpenFlags
fn OpenFlags::append(flags: OpenFlags) -> OpenFlags
fn fs_cwd() -> Dir
fn fs_preopen(index: U32) -> Option<Dir>
fn dir_open_dir_bytes(dir: Dir, path: &Array<U8>) -> Result<Dir, IoError>
fn dir_open_dir(dir: Dir, path: String) -> Result<Dir, IoError>
fn dir_open_file_bytes(dir: Dir, path: &Array<U8>, flags: U32) -> Result<File, IoError>
fn dir_open_file(dir: Dir, path: String, flags: U32) -> Result<File, IoError>
fn dir_open_file_flags_bytes(dir: Dir, path: &Array<U8>, flags: OpenFlags) -> Result<File, IoError>
fn dir_open_file_flags(dir: Dir, path: String, flags: OpenFlags) -> Result<File, IoError>
fn fs_open_flags_bytes(path: &Array<U8>, flags: OpenFlags) -> Result<File, IoError>
fn fs_open_flags(path: String, flags: OpenFlags) -> Result<File, IoError>
fn dir_open_read_bytes(dir: Dir, path: &Array<U8>) -> Result<File, IoError>
fn dir_open_read(dir: Dir, path: String) -> Result<File, IoError>
fn dir_create_file_bytes(dir: Dir, path: &Array<U8>) -> Result<File, IoError>
fn dir_create_file(dir: Dir, path: String) -> Result<File, IoError>
fn dir_stat_bytes(dir: Dir, path: &Array<U8>) -> Result<FileStat, IoError>
fn dir_stat(dir: Dir, path: String) -> Result<FileStat, IoError>
fn dir_exists_bytes(dir: Dir, path: &Array<U8>) -> Bool
fn dir_exists(dir: Dir, path: String) -> Bool
fn dir_mkdir_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn dir_mkdir(dir: Dir, path: String) -> Result<Bool, IoError>
fn dir_mkdir_all_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn dir_mkdir_all(dir: Dir, path: String) -> Result<Bool, IoError>
fn dir_rmdir_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn dir_rmdir(dir: Dir, path: String) -> Result<Bool, IoError>
fn dir_remove_file_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn dir_remove_file(dir: Dir, path: String) -> Result<Bool, IoError>
fn dir_rename_bytes(old_dir: Dir, old_path: &Array<U8>, new_dir: Dir, new_path: &Array<U8>) -> Result<Bool, IoError>
fn dir_rename(old_dir: Dir, old_path: String, new_dir: Dir, new_path: String) -> Result<Bool, IoError>
fn dir_iter_open_bytes(dir: Dir, path: &Array<U8>) -> Result<DirIter, IoError>
fn dir_iter_open(dir: Dir, path: String) -> Result<DirIter, IoError>
fn dir_iter_next(iter: DirIter, name_out: &Array<U8>) -> Result<Option<DirEntry>, IoError>
fn dir_iter_close(iter: DirIter) -> Result<Bool, IoError>
fn dir_close(dir: Dir) -> Result<Bool, IoError>
fn dir_read_all_bytes(dir: Dir, path: &Array<U8>, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn dir_read_all(dir: Dir, path: String, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn dir_write_all_bytes(dir: Dir, path: &Array<U8>, data: &Array<U8>) -> Result<Bool, IoError>
fn dir_write_all(dir: Dir, path: String, data: &Array<U8>) -> Result<Bool, IoError>
fn dir_copy_file_bytes(src_dir: Dir, src_path: &Array<U8>, dst_dir: Dir, dst_path: &Array<U8>) -> Result<U64, IoError>
fn dir_remove_all_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn dir_remove_all(dir: Dir, path: String) -> Result<Bool, IoError>
fn file_read(file: File, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn file_write(file: File, data: &Array<U8>) -> Result<U32, IoError>
fn file_write_all(file: File, data: &Array<U8>) -> Result<Bool, IoError>
fn file_pread(file: File, out: &Array<U8>, max_bytes: U32, file_offset: U64) -> Result<U32, IoError>
fn file_pwrite(file: File, data: &Array<U8>, file_offset: U64) -> Result<U32, IoError>
fn file_seek(file: File, from: SeekFrom) -> Result<U64, IoError>
fn file_tell(file: File) -> Result<U64, IoError>
fn file_set_len(file: File, size: U64) -> Result<Bool, IoError>
fn file_sync(file: File) -> Result<Bool, IoError>
fn file_sync_data(file: File) -> Result<Bool, IoError>
fn file_stat(file: File) -> Result<FileStat, IoError>
fn file_close(file: File) -> Result<Bool, IoError>
fn file_reader_with_cap(file: File, buf_cap: U32) -> Reader
fn file_reader(file: File) -> Reader
fn file_writer_with_cap(file: File, buf_cap: U32) -> Writer
fn file_writer(file: File) -> Writer
fn fs_open(path: String, flags: U32) -> Result<File, IoError>
fn fs_open_bytes(path: &Array<U8>, flags: U32) -> Result<File, IoError>
fn fs_open_read(path: String) -> Result<File, IoError>
fn fs_open_read_bytes(path: &Array<U8>) -> Result<File, IoError>
fn fs_create(path: String) -> Result<File, IoError>
fn fs_create_bytes(path: &Array<U8>) -> Result<File, IoError>
fn fs_stat(path: String) -> Result<FileStat, IoError>
fn fs_stat_bytes(path: &Array<U8>) -> Result<FileStat, IoError>
fn fs_exists(path: String) -> Bool
fn fs_exists_bytes(path: &Array<U8>) -> Bool
fn fs_mkdir(path: String) -> Result<Bool, IoError>
fn fs_mkdir_bytes(path: &Array<U8>) -> Result<Bool, IoError>
fn fs_mkdir_all(path: String) -> Result<Bool, IoError>
fn fs_mkdir_all_bytes(path: &Array<U8>) -> Result<Bool, IoError>
fn fs_rmdir(path: String) -> Result<Bool, IoError>
fn fs_rmdir_bytes(path: &Array<U8>) -> Result<Bool, IoError>
fn fs_remove_file(path: String) -> Result<Bool, IoError>
fn fs_remove_file_bytes(path: &Array<U8>) -> Result<Bool, IoError>
fn fs_remove_all(path: String) -> Result<Bool, IoError>
fn fs_remove_all_bytes(path: &Array<U8>) -> Result<Bool, IoError>
fn fs_rename(old_path: String, new_path: String) -> Result<Bool, IoError>
fn fs_rename_bytes(old_path: &Array<U8>, new_path: &Array<U8>) -> Result<Bool, IoError>
fn fs_read_dir(path: String) -> Result<DirIter, IoError>
fn fs_read_dir_bytes(path: &Array<U8>) -> Result<DirIter, IoError>
fn fs_read_all(path: String, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn fs_read_all_bytes(path: &Array<U8>, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn fs_write_all(path: String, data: &Array<U8>) -> Result<Bool, IoError>
fn fs_write_all_bytes(path: &Array<U8>, data: &Array<U8>) -> Result<Bool, IoError>
fn fs_copy_file(src_path: String, dst_path: String) -> Result<U64, IoError>
fn fs_copy_file_bytes(src_path: &Array<U8>, dst_path: &Array<U8>) -> Result<U64, IoError>
fn dir_is_file_bytes(dir: Dir, path: &Array<U8>) -> Bool
fn dir_is_file(dir: Dir, path: String) -> Bool
fn dir_is_dir_bytes(dir: Dir, path: &Array<U8>) -> Bool
fn dir_is_dir(dir: Dir, path: String) -> Bool
fn fs_is_file_bytes(path: &Array<U8>) -> Bool
fn fs_is_file(path: String) -> Bool
fn fs_is_dir_bytes(path: &Array<U8>) -> Bool
fn fs_is_dir(path: String) -> Bool
fn fs_file_size_bytes(path: &Array<U8>) -> Result<U64, IoError>
fn fs_file_size(path: String) -> Result<U64, IoError>
fn fs_file_mtime_bytes(path: &Array<U8>) -> Result<U64, IoError>
fn fs_file_mtime(path: String) -> Result<U64, IoError>
fn fs_unlink_bytes(path: &Array<U8>) -> Result<Bool, IoError>
fn fs_unlink(path: String) -> Result<Bool, IoError>
fn dir_write_atomic_bytes(dir: Dir, path: &Array<U8>, data: &Array<U8>) -> Result<Bool, IoError>
fn dir_write_atomic(dir: Dir, path: String, data: &Array<U8>) -> Result<Bool, IoError>
fn fs_write_atomic_bytes(path: &Array<U8>, data: &Array<U8>) -> Result<Bool, IoError>
fn fs_write_atomic(path: String, data: &Array<U8>) -> Result<Bool, IoError>
fn dir_create_temp_dir(dir: Dir, prefix: String, seed: U32, name_out: &Array<U8>) -> Result<Bool, IoError>
fn dir_create_temp_file(dir: Dir, prefix: String, seed: U32, name_out: &Array<U8>) -> Result<File, IoError>
fn dir_walk_bytes(dir: Dir, path: &Array<U8>, out_list: &Array<U8>) -> Result<U32, IoError>
fn dir_walk(dir: Dir, path: String, out_list: &Array<U8>) -> Result<U32, IoError>
fn fs_walk_bytes(path: &Array<U8>, out_list: &Array<U8>) -> Result<U32, IoError>
fn fs_walk(path: String, out_list: &Array<U8>) -> Result<U32, IoError>
fn Dir::cwd() -> Dir
fn Dir::preopen(index: U32) -> Option<Dir>
fn Dir::open_dir_bytes(dir: Dir, path: &Array<U8>) -> Result<Dir, IoError>
fn Dir::open_dir(dir: Dir, path: String) -> Result<Dir, IoError>
fn Dir::open_file_bytes(dir: Dir, path: &Array<U8>, flags: U32) -> Result<File, IoError>
fn Dir::open_file(dir: Dir, path: String, flags: U32) -> Result<File, IoError>
fn Dir::open_with_bytes(dir: Dir, path: &Array<U8>, flags: OpenFlags) -> Result<File, IoError>
fn Dir::open_with(dir: Dir, path: String, flags: OpenFlags) -> Result<File, IoError>
fn Dir::open_read_bytes(dir: Dir, path: &Array<U8>) -> Result<File, IoError>
fn Dir::open_read(dir: Dir, path: String) -> Result<File, IoError>
fn Dir::create_file_bytes(dir: Dir, path: &Array<U8>) -> Result<File, IoError>
fn Dir::create_file(dir: Dir, path: String) -> Result<File, IoError>
fn Dir::stat_bytes(dir: Dir, path: &Array<U8>) -> Result<FileStat, IoError>
fn Dir::stat(dir: Dir, path: String) -> Result<FileStat, IoError>
fn Dir::exists_bytes(dir: Dir, path: &Array<U8>) -> Bool
fn Dir::exists(dir: Dir, path: String) -> Bool
fn Dir::mkdir_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn Dir::mkdir(dir: Dir, path: String) -> Result<Bool, IoError>
fn Dir::mkdir_all_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn Dir::mkdir_all(dir: Dir, path: String) -> Result<Bool, IoError>
fn Dir::rmdir_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn Dir::rmdir(dir: Dir, path: String) -> Result<Bool, IoError>
fn Dir::remove_file_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn Dir::remove_file(dir: Dir, path: String) -> Result<Bool, IoError>
fn Dir::rename_bytes(old_dir: Dir, old_path: &Array<U8>, new_dir: Dir, new_path: &Array<U8>) -> Result<Bool, IoError>
fn Dir::rename(old_dir: Dir, old_path: String, new_dir: Dir, new_path: String) -> Result<Bool, IoError>
fn Dir::iter_open_bytes(dir: Dir, path: &Array<U8>) -> Result<DirIter, IoError>
fn Dir::iter_open(dir: Dir, path: String) -> Result<DirIter, IoError>
fn Dir::read_all_bytes(dir: Dir, path: &Array<U8>, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn Dir::read_all(dir: Dir, path: String, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn Dir::write_all_bytes(dir: Dir, path: &Array<U8>, data: &Array<U8>) -> Result<Bool, IoError>
fn Dir::write_all(dir: Dir, path: String, data: &Array<U8>) -> Result<Bool, IoError>
fn Dir::copy_file_bytes(src_dir: Dir, src_path: &Array<U8>, dst_dir: Dir, dst_path: &Array<U8>) -> Result<U64, IoError>
fn Dir::remove_all_bytes(dir: Dir, path: &Array<U8>) -> Result<Bool, IoError>
fn Dir::remove_all(dir: Dir, path: String) -> Result<Bool, IoError>
fn Dir::close(dir: Dir) -> Result<Bool, IoError>
fn Dir::is_file_bytes(dir: Dir, path: &Array<U8>) -> Bool
fn Dir::is_file(dir: Dir, path: String) -> Bool
fn Dir::is_dir_bytes(dir: Dir, path: &Array<U8>) -> Bool
fn Dir::is_dir(dir: Dir, path: String) -> Bool
fn Dir::write_atomic_bytes(dir: Dir, path: &Array<U8>, data: &Array<U8>) -> Result<Bool, IoError>
fn Dir::write_atomic(dir: Dir, path: String, data: &Array<U8>) -> Result<Bool, IoError>
fn Dir::create_temp_dir(dir: Dir, prefix: String, seed: U32, name_out: &Array<U8>) -> Result<Bool, IoError>
fn Dir::create_temp_file(dir: Dir, prefix: String, seed: U32, name_out: &Array<U8>) -> Result<File, IoError>
fn Dir::walk_bytes(dir: Dir, path: &Array<U8>, out_list: &Array<U8>) -> Result<U32, IoError>
fn Dir::walk(dir: Dir, path: String, out_list: &Array<U8>) -> Result<U32, IoError>
fn DirIter::next(iter: DirIter, name_out: &Array<U8>) -> Result<Option<DirEntry>, IoError>
fn DirIter::close(iter: DirIter) -> Result<Bool, IoError>
fn File::open(path: String, flags: U32) -> Result<File, IoError>
fn File::open_bytes(path: &Array<U8>, flags: U32) -> Result<File, IoError>
fn File::open_with(path: String, flags: OpenFlags) -> Result<File, IoError>
fn File::open_with_bytes(path: &Array<U8>, flags: OpenFlags) -> Result<File, IoError>
fn File::open_read(path: String) -> Result<File, IoError>
fn File::open_read_bytes(path: &Array<U8>) -> Result<File, IoError>
fn File::create(path: String) -> Result<File, IoError>
fn File::create_bytes(path: &Array<U8>) -> Result<File, IoError>
fn File::read(file: File, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn File::write(file: File, data: &Array<U8>) -> Result<U32, IoError>
fn File::write_all(file: File, data: &Array<U8>) -> Result<Bool, IoError>
fn File::pread(file: File, out: &Array<U8>, max_bytes: U32, file_offset: U64) -> Result<U32, IoError>
fn File::pwrite(file: File, data: &Array<U8>, file_offset: U64) -> Result<U32, IoError>
fn File::seek(file: File, from: SeekFrom) -> Result<U64, IoError>
fn File::tell(file: File) -> Result<U64, IoError>
fn File::set_len(file: File, size: U64) -> Result<Bool, IoError>
fn File::sync(file: File) -> Result<Bool, IoError>
fn File::sync_data(file: File) -> Result<Bool, IoError>
fn File::stat(file: File) -> Result<FileStat, IoError>
fn File::close(file: File) -> Result<Bool, IoError>
fn File::reader_with_cap(file: File, buf_cap: U32) -> Reader
fn File::reader(file: File) -> Reader
fn File::writer_with_cap(file: File, buf_cap: U32) -> Writer
fn File::writer(file: File) -> Writer`],
    ['path', "Join and split paths", `
type PathBuf
struct Path
fn PathBuf::new() -> PathBuf
fn PathBuf::from_bytes(src: &Array<U8>) -> PathBuf
fn PathBuf::from_str(s: String) -> PathBuf
fn PathBuf::as_bytes(self: &PathBuf) -> &Array<U8>
fn PathBuf::as_view(self: &PathBuf) -> StrView
fn PathBuf::len(self: &PathBuf) -> U32
fn PathBuf::is_empty(self: &PathBuf) -> Bool
fn PathBuf::is_abs(self: &PathBuf) -> Bool
fn PathBuf::is_relative(self: &PathBuf) -> Bool
fn PathBuf::has_suffix(self: &PathBuf, suffix: String) -> Bool
fn PathBuf::clear(self: &PathBuf) -> Unit
fn PathBuf::push(self: &PathBuf, child: String) -> U32
fn PathBuf::push_bytes(self: &PathBuf, child: &Array<U8>) -> U32
fn PathBuf::normalize(self: &PathBuf) -> U32
fn PathBuf::with_extension(self: &PathBuf, ext: String) -> U32
fn PathBuf::basename(self: &PathBuf, out: &Array<U8>) -> U32
fn PathBuf::dirname(self: &PathBuf, out: &Array<U8>) -> U32
fn PathBuf::extension(self: &PathBuf, out: &Array<U8>) -> Bool
fn PathBuf::stem(self: &PathBuf, out: &Array<U8>) -> U32
fn Path::is_abs(p: &Array<U8>) -> Bool
fn Path::is_relative(p: &Array<U8>) -> Bool
fn Path::join(base: &Array<U8>, child: &Array<U8>, out: &Array<U8>) -> U32
fn Path::join_str(base: &Array<U8>, child: String, out: &Array<U8>) -> U32
fn Path::dirname(p: &Array<U8>, out: &Array<U8>) -> U32
fn Path::basename(p: &Array<U8>, out: &Array<U8>) -> U32
fn Path::has_suffix(p: &Array<U8>, suffix: String) -> Bool
fn Path::with_suffix(p: &Array<U8>, new_suffix: String, out: &Array<U8>) -> U32
fn Path::extension(p: &Array<U8>, out: &Array<U8>) -> Bool
fn Path::stem(p: &Array<U8>, out: &Array<U8>) -> U32
fn Path::normalize(p: &Array<U8>, out: &Array<U8>) -> U32`],
    ['args', "Command line arguments", `
struct Args
fn args_count() -> U32
fn args_get(index: U32, out: &Array<U8>) -> Bool
fn args_buf_eq_str(buf: &Array<U8>, lit: String) -> Bool
fn args_buf_starts_with(buf: &Array<U8>, prefix: String) -> Bool
fn args_buf_slice_append(src: &Array<U8>, start: U32, end: U32, dst: &Array<U8>) -> U32
fn Args::count() -> U32
fn Args::get(index: U32, out: &Array<U8>) -> Bool
fn Args::buf_eq_str(buf: &Array<U8>, lit: String) -> Bool
fn Args::buf_starts_with(buf: &Array<U8>, prefix: String) -> Bool
fn Args::buf_slice_append(src: &Array<U8>, start: U32, end: U32, dst: &Array<U8>) -> U32`],
    ['flags', "Parse options like --name", `
type Flags
fn Flags::new(program: String, description: String) -> Flags
fn Flags::pack_arg(packed: &Array<U8>, arg: String) -> Unit
fn Flags::bool_flag(self: &Flags, name: String, short: U32, help: String) -> Unit
fn Flags::str_flag(self: &Flags, name: String, short: U32, help: String) -> Unit
fn Flags::u32_flag(self: &Flags, name: String, short: U32, help: String) -> Unit
fn Flags::i64_flag(self: &Flags, name: String, short: U32, help: String) -> Unit
fn Flags::alias(self: &Flags, alias: String, target: String) -> Unit
fn Flags::parse_packed(self: &Flags, packed_argv: &Array<U8>, start_idx: U32) -> Bool
fn Flags::parse_range(self: &Flags, start_idx: U32) -> Bool
fn Flags::parse(self: &Flags) -> Bool
fn Flags::count(self: &Flags, name: String) -> U32
fn Flags::has(self: &Flags, name: String) -> Bool
fn Flags::get_at(self: &Flags, name: String, occurrence: U32, out: &Array<U8>) -> Bool
fn Flags::get(self: &Flags, name: String, out: &Array<U8>) -> Bool
fn Flags::get_u32(self: &Flags, name: String) -> Option<U32>
fn Flags::get_i64(self: &Flags, name: String) -> Option<I64>
fn Flags::pos_count(self: &Flags) -> U32
fn Flags::pos_get(self: &Flags, index: U32, out: &Array<U8>) -> Bool
fn Flags::error(self: &Flags, out: &Array<U8>) -> Bool
fn Flags::format_usage(self: &Flags, out: &Array<U8>, args_summary: String) -> U32`],
    ['env', "Environment variables and common folders", `
struct Env
fn env_get_bytes(name: &Array<U8>, out: &Array<U8>) -> Bool
fn env_get(name: String, out: &Array<U8>) -> Bool
fn env_has(name: String) -> Bool
fn env_cwd(out: &Array<U8>) -> Bool
fn env_exe(out: &Array<U8>) -> Bool
fn env_home_dir(out: &Array<U8>) -> Bool
fn env_temp_dir(out: &Array<U8>) -> U32
fn Env::get(name: String, out: &Array<U8>) -> Bool
fn Env::get_bytes(name: &Array<U8>, out: &Array<U8>) -> Bool
fn Env::has(name: String) -> Bool
fn Env::cwd(out: &Array<U8>) -> Bool
fn Env::exe(out: &Array<U8>) -> Bool
fn Env::temp_dir(out: &Array<U8>) -> U32
fn Env::home_dir(out: &Array<U8>) -> Bool`],
    ['process', "Start other programs", `
struct ProcessResult
enum ProcFlags
struct Command
fn proc_flag_stdin_null() -> U32
fn proc_flag_stdout_null() -> U32
fn proc_flag_stderr_null() -> U32
fn ProcFlags::none() -> ProcFlags
fn ProcFlags::null_all() -> ProcFlags
fn ProcFlags::from_raw(bits: U32) -> ProcFlags
fn ProcFlags::raw(flags: ProcFlags) -> U32
fn ProcFlags::stdin_null(flags: ProcFlags) -> ProcFlags
fn ProcFlags::stdout_null(flags: ProcFlags) -> ProcFlags
fn ProcFlags::stderr_null(flags: ProcFlags) -> ProcFlags
fn ProcFlags::inherit_stdin(flags: ProcFlags) -> ProcFlags
fn ProcFlags::inherit_stdout(flags: ProcFlags) -> ProcFlags
fn ProcFlags::inherit_stderr(flags: ProcFlags) -> ProcFlags
fn ProcessResult::is_ok(res: &ProcessResult) -> Bool
fn ProcessResult::exit_or(res: &ProcessResult, fallback: I32) -> I32
fn process_pid() -> U32
fn process_exit(code: I32) -> Unit
fn process_chmod(path: &Array<U8>, mode: U32) -> I32
fn process_is_executable(path: &Array<U8>) -> Bool
fn process_same_file(a: &Array<U8>, b: &Array<U8>) -> Bool
fn argv_push_str(packed: &Array<U8>, arg: String) -> U32
fn argv_push_bytes(packed: &Array<U8>, arg: &Array<U8>) -> U32
fn process_find_in_path(name: &Array<U8>, out: &Array<U8>) -> Bool
fn process_find_str_in_path(name: String, out: &Array<U8>) -> Bool
fn process_exec(program: &Array<U8>, packed_argv: &Array<U8>) -> I32
fn process_run_io(program: &Array<U8>, packed_argv: &Array<U8>, cwd: &Array<U8>, io_paths: &Array<U8>, flags: U32) -> ProcessResult
fn process_run_to_file(program: &Array<U8>, packed_argv: &Array<U8>, cwd: &Array<U8>, stdout_path: &Array<U8>) -> ProcessResult
fn process_run(program: &Array<U8>, packed_argv: &Array<U8>, cwd: &Array<U8>) -> ProcessResult
fn process_capture(program: &Array<U8>, packed_argv: &Array<U8>, cwd: &Array<U8>, stdout_out: &Array<U8>, stderr_out: &Array<U8>) -> ProcessResult
fn process_run_flags(program: &Array<U8>, packed_argv: &Array<U8>, cwd: &Array<U8>, io_paths: &Array<U8>, flags: ProcFlags) -> ProcessResult
fn process_mkdir_p(path: &Array<U8>) -> Bool
fn Command::new(argv: &Array<U8>, cwd: &Array<U8>, program: String) -> Command
fn Command::new_bytes(argv: &Array<U8>, cwd: &Array<U8>, program: &Array<U8>) -> Command
fn Command::arg(c: Command, value: String) -> Command
fn Command::arg_bytes(c: Command, value: &Array<U8>) -> Command
fn Command::cwd(c: Command, dir: String) -> Command
fn Command::cwd_bytes(c: Command, dir: &Array<U8>) -> Command
fn Command::flags(c: Command, f: ProcFlags) -> Command
fn Command::quiet(c: Command) -> Command
fn Command::run(c: &Command) -> ProcessResult
fn Command::capture(c: &Command, stdout: &Array<U8>, stderr: &Array<U8>) -> ProcessResult`],
    ['time', "Clocks, dates and durations", `
struct DateTimeUtc
enum Duration
enum Instant
fn epoch_seconds() -> I64
fn monotonic_nanos() -> U64
fn time_iso_utc(seconds: I64, nanos: U32, output: &Array<U8>) -> Bool
fn duration_from_secs(secs: U64) -> U64
fn duration_from_millis(millis: U64) -> U64
fn duration_from_micros(micros: U64) -> U64
fn duration_between(start: U64, end: U64) -> U64
fn duration_add(left: U64, right: U64) -> U64
fn duration_seconds(nanos: U64) -> U64
fn duration_millis(nanos: U64) -> U64
fn duration_micros(nanos: U64) -> U64
fn duration_subsecond_nanos(nanos: U64) -> U32
fn time_from_epoch(seconds: I64) -> DateTimeUtc
fn time_is_leap_year(year: I32) -> Bool
fn time_days_in_month(year: I32, month: U32) -> U32
fn time_to_epoch(dt: DateTimeUtc) -> I64
fn time_parse_iso_utc(buf: &Array<U8>) -> Option<I64>
fn Duration::zero() -> Duration
fn Duration::from_nanos(nanos: U64) -> Duration
fn Duration::from_micros(micros: U64) -> Duration
fn Duration::from_millis(millis: U64) -> Duration
fn Duration::from_secs(secs: U64) -> Duration
fn Duration::as_nanos(d: Duration) -> U64
fn Duration::as_micros(d: Duration) -> U64
fn Duration::as_millis(d: Duration) -> U64
fn Duration::as_secs(d: Duration) -> U64
fn Duration::subsec_nanos(d: Duration) -> U32
fn Duration::saturating_add(a: Duration, b: Duration) -> Duration
fn Duration::saturating_sub(a: Duration, b: Duration) -> Duration
fn Duration::is_zero(d: Duration) -> Bool
fn Duration::eq(a: Duration, b: Duration) -> Bool
fn Duration::cmp(a: Duration, b: Duration) -> I32
fn Duration::hash(d: Duration) -> U64
fn Duration::default() -> Duration
fn Duration::add(a: Duration, b: Duration) -> Duration
fn Duration::sub(a: Duration, b: Duration) -> Duration
fn Instant::now() -> Instant
fn Instant::from_nanos(nanos: U64) -> Instant
fn Instant::raw(t: Instant) -> U64
fn Instant::checked_duration_since(later: Instant, earlier: Instant) -> Option<Duration>
fn Instant::duration_since(later: Instant, earlier: Instant) -> Duration
fn Instant::elapsed(earlier: Instant) -> Duration
fn Instant::eq(a: Instant, b: Instant) -> Bool
fn Instant::cmp(a: Instant, b: Instant) -> I32
fn Instant::hash(t: Instant) -> U64
fn DateTimeUtc::from_epoch(seconds: I64) -> DateTimeUtc
fn DateTimeUtc::to_epoch(dt: &DateTimeUtc) -> I64
fn DateTimeUtc::is_leap_year(year: I32) -> Bool
fn DateTimeUtc::days_in_month(year: I32, month: U32) -> U32
fn DateTimeUtc::parse_iso_utc(buf: &Array<U8>) -> Option<I64>
fn DateTimeUtc::eq(a: &DateTimeUtc, b: &DateTimeUtc) -> Bool
fn DateTimeUtc::cmp(a: &DateTimeUtc, b: &DateTimeUtc) -> I32
fn DateTimeUtc::hash(dt: &DateTimeUtc) -> U64`],
    ['log', "Log as text or JSON", `
enum LogLevel
enum LogFormat
struct Logger
fn LogLevel::rank(lvl: LogLevel) -> U32
fn LogLevel::as_str(lvl: LogLevel) -> String
fn LogLevel::parse_bytes(buf: &Array<U8>) -> Option<LogLevel>
fn LogLevel::parse(s: String) -> Option<LogLevel>
fn Logger::default() -> Logger
fn Logger::new(min_level: LogLevel, format: LogFormat) -> Logger
fn Logger::from_env(var_name: String) -> Logger
fn Logger::with_timestamps(logger: &Logger, on: Bool) -> Logger
fn Logger::with_format(logger: &Logger, format: LogFormat) -> Logger
fn Logger::with_level(logger: &Logger, min_level: LogLevel) -> Logger
fn Logger::enabled(logger: &Logger, lvl: LogLevel) -> Bool
fn Logger::format_into(logger: &Logger, lvl: LogLevel, msg: String, out: &Array<U8>) -> U32
fn Logger::format_kv_into(logger: &Logger, lvl: LogLevel, msg: String, k: String, v: &Array<U8>, out: &Array<U8>) -> U32
fn Logger::emit(logger: &Logger, lvl: LogLevel, msg: String) -> Unit
fn Logger::emit_kv(logger: &Logger, lvl: LogLevel, msg: String, k: String, v: &Array<U8>) -> Unit
fn log_debug(msg: String) -> Unit
fn log_info(msg: String) -> Unit
fn log_warn(msg: String) -> Unit
fn log_error(msg: String) -> Unit`],
    ['platform', "Which system this was built for", `
struct Platform
fn platform_arch() -> String
fn platform_os() -> String
fn platform_is_linux() -> Bool
fn platform_is_macos() -> Bool
fn platform_is_windows() -> Bool
fn platform_is_wasi() -> Bool
fn platform_is_unix() -> Bool
fn platform_is_wasm() -> Bool
fn platform_path_sep() -> U8
fn platform_path_list_sep() -> U8
fn platform_exe_suffix() -> String
fn platform_line_ending() -> String
fn Platform::arch() -> String
fn Platform::os() -> String
fn Platform::is_linux() -> Bool
fn Platform::is_macos() -> Bool
fn Platform::is_windows() -> Bool
fn Platform::is_wasi() -> Bool
fn Platform::is_unix() -> Bool
fn Platform::is_wasm() -> Bool
fn Platform::path_sep() -> U8
fn Platform::path_list_sep() -> U8
fn Platform::exe_suffix() -> String
fn Platform::line_ending() -> String`],
    ['wasi', "Direct WASI calls", `
fn args_get(argv_ptr: U32, argv_buf_ptr: U32) -> U32
fn args_sizes_get(argc_ptr: U32, argv_buf_size_ptr: U32) -> U32
fn environ_get(entries_ptr: U32, buf_ptr: U32) -> U32
fn environ_sizes_get(count_ptr: U32, buf_size_ptr: U32) -> U32
fn clock_res_get(clock_id: U32, resolution_ptr: U32) -> U32
fn clock_time_get(clock_id: U32, precision: U64, timestamp_ptr: U32) -> U32
fn poll_oneoff(subscriptions_ptr: U32, events_ptr: U32, subscription_count: U32, event_count_ptr: U32) -> U32
fn proc_exit(status: U32) -> Unit
fn proc_raise(signal: U32) -> U32
fn sched_yield() -> U32
fn random_get(buf_ptr: U32, byte_count: U32) -> U32
fn fd_advise(fd: U32, file_offset: U64, byte_count: U64, advice: U32) -> U32
fn fd_allocate(fd: U32, file_offset: U64, byte_count: U64) -> U32
fn fd_close(fd: U32) -> U32
fn fd_datasync(fd: U32) -> U32
fn fd_fdstat_get(fd: U32, stat_ptr: U32) -> U32
fn fd_fdstat_set_flags(fd: U32, flags: U32) -> U32
fn fd_fdstat_set_rights(fd: U32, base_rights: U64, inheriting_rights: U64) -> U32
fn fd_filestat_get(fd: U32, stat_ptr: U32) -> U32
fn fd_filestat_set_size(fd: U32, file_size: U64) -> U32
fn fd_filestat_set_times(fd: U32, access_time: U64, modification_time: U64, flags: U32) -> U32
fn fd_pread(fd: U32, iovecs_ptr: U32, iovec_count: U32, file_offset: U64, read_count_ptr: U32) -> U32
fn fd_prestat_dir_name(fd: U32, path_ptr: U32, path_len: U32) -> U32
fn fd_prestat_get(fd: U32, stat_ptr: U32) -> U32
fn fd_pwrite(fd: U32, iovecs_ptr: U32, iovec_count: U32, file_offset: U64, write_count_ptr: U32) -> U32
fn fd_read(fd: U32, iovecs_ptr: U32, iovec_count: U32, read_count_ptr: U32) -> U32
fn fd_readdir(fd: U32, buf_ptr: U32, buf_len: U32, cookie: U64, read_count_ptr: U32) -> U32
fn fd_renumber(old_fd: U32, new_fd: U32) -> U32
fn fd_seek(fd: U32, file_offset: I64, whence: U32, new_offset_ptr: U32) -> U32
fn fd_sync(fd: U32) -> U32
fn fd_tell(fd: U32, offset_ptr: U32) -> U32
fn fd_write(fd: U32, iovecs_ptr: U32, iovec_count: U32, write_count_ptr: U32) -> U32
fn path_create_directory(fd: U32, path_ptr: U32, path_len: U32) -> U32
fn path_filestat_get(fd: U32, flags: U32, path_ptr: U32, path_len: U32, stat_ptr: U32) -> U32
fn path_readlink(fd: U32, path_ptr: U32, path_len: U32, buf_ptr: U32, buf_len: U32, read_count_ptr: U32) -> U32
fn path_remove_directory(fd: U32, path_ptr: U32, path_len: U32) -> U32
fn path_rename(old_fd: U32, old_path_ptr: U32, old_path_len: U32, new_fd: U32, new_path_ptr: U32, new_path_len: U32) -> U32
fn path_symlink(old_path_ptr: U32, old_path_len: U32, fd: U32, new_path_ptr: U32, new_path_len: U32) -> U32
fn path_unlink_file(fd: U32, path_ptr: U32, path_len: U32) -> U32
fn sock_accept(fd: U32, flags: U32, accepted_fd_ptr: U32) -> U32
fn sock_recv(fd: U32, iovecs_ptr: U32, iovec_count: U32, flags: U32, read_count_ptr: U32, result_flags_ptr: U32) -> U32
fn sock_send(fd: U32, iovecs_ptr: U32, iovec_count: U32, flags: U32, write_count_ptr: U32) -> U32
fn sock_shutdown(fd: U32, how: U32) -> U32`],
  ]],
  ["Network", [
    ['http', "HTTP client and message parsing", `
struct HttpRequestHead
struct HttpResponseHead
struct HttpFollowOpts
type HeaderIter
struct Http
fn http_request_bytes(address: &Array<U8>, method: &Array<U8>, input: &Array<U8>, headers: &Array<U8>, output: &Array<U8>, limit: U32) -> U32
fn http_request(address: String, method: String, input: &Array<U8>, headers: &Array<U8>, output: &Array<U8>, limit: U32) -> U32
fn http_header_get(headers: &Array<U8>, name: String, out: &Array<U8>) -> Bool
fn http_status_reason(code: U32) -> String
fn http_parse_request_head(buf: &Array<U8>, headers_out: &Array<U8>) -> Option<HttpRequestHead>
fn http_parse_response_head(buf: &Array<U8>, headers_out: &Array<U8>) -> Option<HttpResponseHead>
fn http_write_response_head(status: U32, extra_headers: &Array<U8>, body_len: U32, out: &Array<U8>) -> U32
fn http_chunked_encode(body: &Array<U8>, out: &Array<U8>) -> U32
fn http_chunked_decode(encoded: &Array<U8>, out: &Array<U8>) -> Option<U32>
fn http_resolve_location(base_url: &Array<U8>, location: &Array<U8>, out: &Array<U8>) -> Bool
fn http_request_follow(url: &Array<U8>, method: String, input: &Array<U8>, headers: &Array<U8>, output: &Array<U8>, opts: HttpFollowOpts) -> U32
fn HttpRequestHead::parse(buf: &Array<U8>, headers_out: &Array<U8>) -> Option<HttpRequestHead>
fn HttpResponseHead::parse(buf: &Array<U8>, headers_out: &Array<U8>) -> Option<HttpResponseHead>
fn HeaderIter::new() -> HeaderIter
fn HeaderIter::pos(self: &HeaderIter) -> U32
fn HeaderIter::is_done(self: &HeaderIter) -> Bool
fn HeaderIter::next(self: &HeaderIter, hdrs: &Array<U8>, name: &Array<U8>, val: &Array<U8>) -> Bool
fn Http::request(address: String, method: String, input: &Array<U8>, headers: &Array<U8>, output: &Array<U8>, limit: U32) -> U32
fn Http::request_bytes(address: &Array<U8>, method: &Array<U8>, input: &Array<U8>, headers: &Array<U8>, output: &Array<U8>, limit: U32) -> U32
fn Http::request_follow(url: &Array<U8>, method: String, input: &Array<U8>, headers: &Array<U8>, output: &Array<U8>, opts: HttpFollowOpts) -> U32
fn Http::header_get(headers: &Array<U8>, name: String, out: &Array<U8>) -> Bool
fn Http::status_reason(code: U32) -> String
fn Http::write_response_head(status: U32, extra_headers: &Array<U8>, body_len: U32, out: &Array<U8>) -> U32
fn Http::chunked_encode(body: &Array<U8>, out: &Array<U8>) -> U32
fn Http::chunked_decode(encoded: &Array<U8>, out: &Array<U8>) -> Option<U32>
fn Http::resolve_location(base_url: &Array<U8>, location: &Array<U8>, out: &Array<U8>) -> Bool
fn Http::parse_request_head(buf: &Array<U8>, headers_out: &Array<U8>) -> Option<HttpRequestHead>
fn Http::parse_response_head(buf: &Array<U8>, headers_out: &Array<U8>) -> Option<HttpResponseHead>`],
    ['sockets', "TCP and UDP, IPv4 and IPv6", `
enum IpAddr
struct SocketAddr
enum Shutdown
struct TcpStream
struct TcpListener
struct UdpSocket
struct AcceptedTcp
struct DatagramRecv
fn ipv4(a: U32, b: U32, c: U32, d: U32) -> IpAddr
fn ipv4_localhost() -> IpAddr
fn ipv4_unspecified() -> IpAddr
fn ipv6_localhost() -> IpAddr
fn ipv6_unspecified() -> IpAddr
fn socket_addr(ip: IpAddr, port: U32) -> SocketAddr
fn ip_parse_v4_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<IpAddr>
fn ip_parse_v4_bytes(buf: &Array<U8>) -> Option<IpAddr>
fn ip_parse_v4(text: String) -> Option<IpAddr>
fn ip_parse_v6_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<IpAddr>
fn ip_parse_v6_bytes(buf: &Array<U8>) -> Option<IpAddr>
fn ip_parse_v6(text: String) -> Option<IpAddr>
fn ip_parse_bytes(buf: &Array<U8>) -> Option<IpAddr>
fn ip_parse(text: String) -> Option<IpAddr>
fn ip_format(ip: IpAddr, out: &Array<U8>) -> U32
fn socket_addr_format(addr: SocketAddr, out: &Array<U8>) -> U32
fn socket_addr_parse_bytes(buf: &Array<U8>) -> Option<SocketAddr>
fn socket_addr_parse(text: String) -> Option<SocketAddr>
fn net_resolve_first_bytes(host: &Array<U8>) -> Result<IpAddr, IoError>
fn net_resolve_first(host: String) -> Result<IpAddr, IoError>
fn net_resolve_all_bytes(host: &Array<U8>, out_packed: &Array<U64>, max_addrs: U32) -> Result<U32, IoError>
fn net_resolve_all(host: String, out_packed: &Array<U64>, max_addrs: U32) -> Result<U32, IoError>
fn net_resolved_get(packed: &Array<U64>, index: U32) -> IpAddr
fn tcp_connect_addr(addr: SocketAddr) -> Result<TcpStream, IoError>
fn tcp_listen_addr(addr: SocketAddr, backlog: U32) -> Result<TcpListener, IoError>
fn tcp_accept_stream(listener: TcpListener) -> Result<AcceptedTcp, IoError>
fn tcp_listener_local_addr(listener: TcpListener) -> Result<SocketAddr, IoError>
fn tcp_stream_local_addr(stream: TcpStream) -> Result<SocketAddr, IoError>
fn tcp_stream_peer_addr(stream: TcpStream) -> Result<SocketAddr, IoError>
fn tcp_shutdown(stream: TcpStream, how: Shutdown) -> Result<Bool, IoError>
fn tcp_set_nodelay(stream: TcpStream, enabled: Bool) -> Result<Bool, IoError>
fn tcp_set_timeout(stream: TcpStream, read_ms: U32, write_ms: U32) -> Result<Bool, IoError>
fn tcp_stream_close(stream: TcpStream) -> Result<Bool, IoError>
fn tcp_listener_close(listener: TcpListener) -> Result<Bool, IoError>
fn tcp_reader_with_cap(stream: TcpStream, buf_cap: U32) -> Reader
fn tcp_reader(stream: TcpStream) -> Reader
fn tcp_writer_with_cap(stream: TcpStream, buf_cap: U32) -> Writer
fn tcp_writer(stream: TcpStream) -> Writer
fn udp_bind(addr: SocketAddr) -> Result<UdpSocket, IoError>
fn udp_connect(sock: UdpSocket, remote: SocketAddr) -> Result<Bool, IoError>
fn udp_send_to(sock: UdpSocket, data: &Array<U8>, dest: SocketAddr) -> Result<U32, IoError>
fn udp_recv_from(sock: UdpSocket, out: &Array<U8>, max_bytes: U32) -> Result<DatagramRecv, IoError>
fn udp_send(sock: UdpSocket, data: &Array<U8>) -> Result<U32, IoError>
fn udp_recv(sock: UdpSocket, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn udp_local_addr(sock: UdpSocket) -> Result<SocketAddr, IoError>
fn udp_set_timeout(sock: UdpSocket, read_ms: U32, write_ms: U32) -> Result<Bool, IoError>
fn udp_close(sock: UdpSocket) -> Result<Bool, IoError>
fn IpAddr::v4(a: U32, b: U32, c: U32, d: U32) -> IpAddr
fn IpAddr::v4_localhost() -> IpAddr
fn IpAddr::v4_unspecified() -> IpAddr
fn IpAddr::v6_localhost() -> IpAddr
fn IpAddr::v6_unspecified() -> IpAddr
fn IpAddr::parse_v4_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<IpAddr>
fn IpAddr::parse_v4_bytes(buf: &Array<U8>) -> Option<IpAddr>
fn IpAddr::parse_v4(text: String) -> Option<IpAddr>
fn IpAddr::parse_v6_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<IpAddr>
fn IpAddr::parse_v6_bytes(buf: &Array<U8>) -> Option<IpAddr>
fn IpAddr::parse_v6(text: String) -> Option<IpAddr>
fn IpAddr::parse_bytes(buf: &Array<U8>) -> Option<IpAddr>
fn IpAddr::parse(text: String) -> Option<IpAddr>
fn IpAddr::format(ip: IpAddr, out: &Array<U8>) -> U32
fn IpAddr::eq(a: IpAddr, b: IpAddr) -> Bool
fn IpAddr::cmp(a: IpAddr, b: IpAddr) -> I32
fn IpAddr::hash(ip: IpAddr) -> U64
fn SocketAddr::new(ip: IpAddr, port: U32) -> SocketAddr
fn SocketAddr::parse_bytes(buf: &Array<U8>) -> Option<SocketAddr>
fn SocketAddr::parse(text: String) -> Option<SocketAddr>
fn SocketAddr::format(addr: &SocketAddr, out: &Array<U8>) -> U32
fn SocketAddr::eq(a: &SocketAddr, b: &SocketAddr) -> Bool
fn SocketAddr::cmp(a: &SocketAddr, b: &SocketAddr) -> I32
fn SocketAddr::hash(a: &SocketAddr) -> U64
fn TcpStream::connect(addr: SocketAddr) -> Result<TcpStream, IoError>
fn TcpStream::local_addr(stream: TcpStream) -> Result<SocketAddr, IoError>
fn TcpStream::peer_addr(stream: TcpStream) -> Result<SocketAddr, IoError>
fn TcpStream::shutdown(stream: TcpStream, how: Shutdown) -> Result<Bool, IoError>
fn TcpStream::set_nodelay(stream: TcpStream, enabled: Bool) -> Result<Bool, IoError>
fn TcpStream::set_timeout(stream: TcpStream, read_ms: U32, write_ms: U32) -> Result<Bool, IoError>
fn TcpStream::close(stream: TcpStream) -> Result<Bool, IoError>
fn TcpStream::reader_with_cap(stream: TcpStream, buf_cap: U32) -> Reader
fn TcpStream::reader(stream: TcpStream) -> Reader
fn TcpStream::writer_with_cap(stream: TcpStream, buf_cap: U32) -> Writer
fn TcpStream::writer(stream: TcpStream) -> Writer
fn TcpListener::bind(addr: SocketAddr, backlog: U32) -> Result<TcpListener, IoError>
fn TcpListener::accept(listener: TcpListener) -> Result<AcceptedTcp, IoError>
fn TcpListener::local_addr(listener: TcpListener) -> Result<SocketAddr, IoError>
fn TcpListener::close(listener: TcpListener) -> Result<Bool, IoError>
fn UdpSocket::bind(addr: SocketAddr) -> Result<UdpSocket, IoError>
fn UdpSocket::connect(sock: UdpSocket, remote: SocketAddr) -> Result<Bool, IoError>
fn UdpSocket::send_to(sock: UdpSocket, data: &Array<U8>, dest: SocketAddr) -> Result<U32, IoError>
fn UdpSocket::recv_from(sock: UdpSocket, out: &Array<U8>, max_bytes: U32) -> Result<DatagramRecv, IoError>
fn UdpSocket::send(sock: UdpSocket, data: &Array<U8>) -> Result<U32, IoError>
fn UdpSocket::recv(sock: UdpSocket, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn UdpSocket::local_addr(sock: UdpSocket) -> Result<SocketAddr, IoError>
fn UdpSocket::set_timeout(sock: UdpSocket, read_ms: U32, write_ms: U32) -> Result<Bool, IoError>
fn UdpSocket::close(sock: UdpSocket) -> Result<Bool, IoError>`],
    ['net', "Simple TCP over IPv4", `
fn tcp_resolve_bytes(name: &Array<U8>) -> U64
fn tcp_connect(address: U32, port: U32) -> U32
fn tcp_listen(address: U32, port: U32, backlog: U32) -> U32
fn tcp_accept(listener: U32) -> U32
fn tcp_port(socket: U32) -> U32
fn tcp_read(socket: U32, output: &Array<U8>, limit: U32) -> I32
fn tcp_write(socket: U32, input: &Array<U8>) -> Bool
fn tcp_close(socket: U32) -> Bool
fn tcp_resolve(name: String) -> U64`],
    ['tls', "TLS 1.3 and HTTPS", `
struct TlsStream
struct TlsHttpRequest
struct HttpsRequest
struct HttpsResponseOut
fn tls_supported() -> Bool
fn tls_connect_custom(host: String, port: U32, flags: U32, ca_pem: &Array<U8>, alpn: String) -> Result<TlsStream, IoError>
fn tls_connect_bytes(host: &Array<U8>, port: U32, flags: U32, ca_pem: &Array<U8>, alpn: String) -> Result<TlsStream, IoError>
fn tls_connect(host: String, port: U32) -> Result<TlsStream, IoError>
fn tls_connect_with_ca(host: String, port: U32, ca_pem: &Array<U8>, alpn: String) -> Result<TlsStream, IoError>
fn tls_connect_insecure(host: String, port: U32) -> Result<TlsStream, IoError>
fn tls_read(stream: TlsStream, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn tls_write(stream: TlsStream, data: &Array<U8>) -> Result<U32, IoError>
fn tls_shutdown(stream: TlsStream) -> Result<Bool, IoError>
fn tls_alpn(stream: TlsStream, out: &Array<U8>) -> Result<U32, IoError>
fn tls_close(stream: TlsStream) -> Result<Bool, IoError>
fn tls_reader_with_cap(stream: TlsStream, buf_cap: U32) -> Reader
fn tls_reader(stream: TlsStream) -> Reader
fn tls_writer_with_cap(stream: TlsStream, buf_cap: U32) -> Writer
fn tls_writer(stream: TlsStream) -> Writer
fn https_header_get(headers: &Array<U8>, name: String, out: &Array<U8>) -> Bool
fn https_send(method: String, req: HttpsRequest, out: HttpsResponseOut) -> Result<U32, IoError>
fn https_request_bytes(method: String, host: &Array<U8>, port: U32, path: &Array<U8>, headers: &Array<U8>, body: &Array<U8>, ca_pem: &Array<U8>, body_out: &Array<U8>, max_body: U32) -> Result<U32, IoError>
fn https_request(method: String, host: String, port: U32, path: String, headers: &Array<U8>, body: &Array<U8>, ca_pem: &Array<U8>, body_out: &Array<U8>, max_body: U32) -> Result<U32, IoError>
fn https_get(host: String, port: U32, path: String, ca_pem: &Array<U8>, body_out: &Array<U8>, max_body: U32) -> Result<U32, IoError>
fn https_send_follow(method: String, req: HttpsRequest, out: HttpsResponseOut, max_redirects: U32) -> Result<U32, IoError>
fn TlsStream::supported() -> Bool
fn TlsStream::connect(host: String, port: U32) -> Result<TlsStream, IoError>
fn TlsStream::connect_custom(host: String, port: U32, flags: U32, ca_pem: &Array<U8>, alpn: String) -> Result<TlsStream, IoError>
fn TlsStream::connect_bytes(host: &Array<U8>, port: U32, flags: U32, ca_pem: &Array<U8>, alpn: String) -> Result<TlsStream, IoError>
fn TlsStream::connect_with_ca(host: String, port: U32, ca_pem: &Array<U8>, alpn: String) -> Result<TlsStream, IoError>
fn TlsStream::connect_insecure(host: String, port: U32) -> Result<TlsStream, IoError>
fn TlsStream::read(stream: TlsStream, out: &Array<U8>, max_bytes: U32) -> Result<U32, IoError>
fn TlsStream::write(stream: TlsStream, data: &Array<U8>) -> Result<U32, IoError>
fn TlsStream::shutdown(stream: TlsStream) -> Result<Bool, IoError>
fn TlsStream::alpn(stream: TlsStream, out: &Array<U8>) -> Result<U32, IoError>
fn TlsStream::close(stream: TlsStream) -> Result<Bool, IoError>
fn TlsStream::reader_with_cap(stream: TlsStream, buf_cap: U32) -> Reader
fn TlsStream::reader(stream: TlsStream) -> Reader
fn TlsStream::writer_with_cap(stream: TlsStream, buf_cap: U32) -> Writer
fn TlsStream::writer(stream: TlsStream) -> Writer
fn HttpsRequest::send(req: HttpsRequest, method: String, out: HttpsResponseOut) -> Result<U32, IoError>
fn HttpsRequest::send_follow(req: HttpsRequest, method: String, out: HttpsResponseOut, max_redirects: U32) -> Result<U32, IoError>
fn HttpsRequest::get(req: HttpsRequest, out: HttpsResponseOut) -> Result<U32, IoError>
fn HttpsRequest::get_follow(req: HttpsRequest, out: HttpsResponseOut, max_redirects: U32) -> Result<U32, IoError>
fn HttpsRequest::post(req: HttpsRequest, out: HttpsResponseOut) -> Result<U32, IoError>
fn HttpsResponseOut::header_get(out: &HttpsResponseOut, name: String, value_out: &Array<U8>) -> Bool`],
    ['url', "Parse and encode URLs", `
struct ParsedUrl
struct Url
fn url_parse_bytes(input: &Array<U8>, output: &Array<U32>) -> Bool
fn url_parse(input: String, output: &Array<U32>) -> Bool
fn url_encode(input: &Array<U8>, out: &Array<U8>) -> U32
fn url_encode_str(input: String, out: &Array<U8>) -> U32
fn url_decode_slice(input: &Array<U8>, start: U32, end: U32, out: &Array<U8>) -> Bool
fn url_decode(input: &Array<U8>, out: &Array<U8>) -> Bool
fn url_query_get(query: &Array<U8>, key: String, out: &Array<U8>) -> Bool
fn url_query_append(query_out: &Array<U8>, key: String, value: &Array<U8>) -> U32
fn ParsedUrl::parse_bytes(raw: &Array<U8>) -> Option<ParsedUrl>
fn ParsedUrl::parse(raw: String) -> Option<ParsedUrl>
fn ParsedUrl::scheme(u: &ParsedUrl, raw: &Array<U8>, out: &Array<U8>) -> U32
fn ParsedUrl::authority(u: &ParsedUrl, raw: &Array<U8>, out: &Array<U8>) -> U32
fn ParsedUrl::host(u: &ParsedUrl, raw: &Array<U8>, out: &Array<U8>) -> U32
fn ParsedUrl::port(u: &ParsedUrl) -> Option<U32>
fn ParsedUrl::path(u: &ParsedUrl, raw: &Array<U8>, out: &Array<U8>) -> U32
fn ParsedUrl::query(u: &ParsedUrl, raw: &Array<U8>, out: &Array<U8>) -> U32
fn ParsedUrl::fragment(u: &ParsedUrl, raw: &Array<U8>, out: &Array<U8>) -> U32
fn ParsedUrl::query_get(u: &ParsedUrl, raw: &Array<U8>, key: String, out: &Array<U8>) -> Bool
fn ParsedUrl::has_port(u: &ParsedUrl) -> Bool
fn ParsedUrl::has_query(u: &ParsedUrl) -> Bool
fn ParsedUrl::has_fragment(u: &ParsedUrl) -> Bool
fn ParsedUrl::scheme_str(u: &ParsedUrl, raw: String, out: &Array<U8>) -> U32
fn ParsedUrl::authority_str(u: &ParsedUrl, raw: String, out: &Array<U8>) -> U32
fn ParsedUrl::host_str(u: &ParsedUrl, raw: String, out: &Array<U8>) -> U32
fn ParsedUrl::path_str(u: &ParsedUrl, raw: String, out: &Array<U8>) -> U32
fn ParsedUrl::query_str(u: &ParsedUrl, raw: String, out: &Array<U8>) -> U32
fn ParsedUrl::fragment_str(u: &ParsedUrl, raw: String, out: &Array<U8>) -> U32
fn Url::parse(raw: String) -> Option<ParsedUrl>
fn Url::parse_bytes(raw: &Array<U8>) -> Option<ParsedUrl>
fn Url::encode(input: &Array<U8>, out: &Array<U8>) -> U32
fn Url::encode_str(input: String, out: &Array<U8>) -> U32
fn Url::decode(input: &Array<U8>, out: &Array<U8>) -> Bool
fn Url::decode_slice(input: &Array<U8>, start: U32, end: U32, out: &Array<U8>) -> Bool
fn Url::query_get(query: &Array<U8>, key: String, out: &Array<U8>) -> Bool
fn Url::query_append(query_out: &Array<U8>, key: String, value: &Array<U8>) -> U32`],
  ]],
  ["Formats", [
    ['json', "JSON", `
type JsonState
struct JsonError
struct JsonDoc
struct JsonVal
fn json_string_value(input: &Array<U8>, first: U32, end: U32, output: &Array<U8>) -> Bool
fn json_quote(input: &Array<U8>, output: &Array<U8>) -> Bool
fn json_quote_slice(input: &Array<U8>, start: U32, end: U32, output: &Array<U8>) -> Bool
fn json_parse(input: &Array<U8>, tokens: &Array<U32>) -> U32
fn json_print(input: &Array<U8>, output: &Array<U8>) -> U32
fn json_token_count(tokens: &Array<U32>) -> U32
fn json_token_kind(tokens: &Array<U32>, idx: U32) -> U32
fn json_token_start(tokens: &Array<U32>, idx: U32) -> U32
fn json_token_end(tokens: &Array<U32>, idx: U32) -> U32
fn json_skip(tokens: &Array<U32>, idx: U32) -> U32
fn json_decode_string(data: &Array<U8>, tokens: &Array<U32>, tok_idx: U32, out: &Array<U8>) -> Bool
fn json_object_get_bytes_pos(data: &Array<U8>, tokens: &Array<U32>, obj_idx: U32, key_buf: &Array<U8>) -> U32
fn json_object_get_pos(data: &Array<U8>, tokens: &Array<U32>, obj_idx: U32, key_lit: String) -> U32
fn json_object_get_bytes(data: &Array<U8>, tokens: &Array<U32>, obj_idx: U32, key_buf: &Array<U8>) -> Option<U32>
fn json_object_get(data: &Array<U8>, tokens: &Array<U32>, obj_idx: U32, key_lit: String) -> Option<U32>
fn json_array_len(tokens: &Array<U32>, arr_idx: U32) -> U32
fn json_array_get_pos(tokens: &Array<U32>, arr_idx: U32, element_index: U32) -> U32
fn json_array_get(tokens: &Array<U32>, arr_idx: U32, element_index: U32) -> Option<U32>
fn json_token_is_null(tokens: &Array<U32>, tok_idx: U32) -> Bool
fn json_token_as_bool(tokens: &Array<U32>, tok_idx: U32) -> Option<Bool>
fn json_token_as_u64(data: &Array<U8>, tokens: &Array<U32>, tok_idx: U32) -> Option<U64>
fn json_token_as_i64(data: &Array<U8>, tokens: &Array<U32>, tok_idx: U32) -> Option<I64>
fn json_pretty(input: &Array<U8>, output: &Array<U8>, indent_spaces: U32) -> U32
fn json_token_as_f64(input: &Array<U8>, tokens: &Array<U32>, idx: U32) -> Option<F64>
fn json_token_as_f64_or(input: &Array<U8>, tokens: &Array<U32>, idx: U32, default: F64) -> F64
fn JsonError::is_syntax(e: &JsonError) -> Bool
fn JsonError::is_overflow(e: &JsonError) -> Bool
fn json_parse_checked(input: &Array<U8>, tokens: &Array<U32>) -> Result<U32, JsonError>
fn JsonDoc::parse(src: &Array<U8>, tokens: &Array<U32>) -> Result<JsonDoc, JsonError>
fn JsonDoc::from_tokens(src: &Array<U8>, tokens: &Array<U32>) -> JsonDoc
fn JsonDoc::token_count(doc: &JsonDoc) -> U32
fn JsonDoc::root(doc: &JsonDoc) -> JsonVal
fn JsonDoc::val(doc: &JsonDoc, idx: U32) -> JsonVal
fn JsonVal::kind(v: &JsonVal) -> U32
fn JsonVal::is_null(v: &JsonVal) -> Bool
fn JsonVal::is_object(v: &JsonVal) -> Bool
fn JsonVal::is_array(v: &JsonVal) -> Bool
fn JsonVal::is_string(v: &JsonVal) -> Bool
fn JsonVal::is_number(v: &JsonVal) -> Bool
fn JsonVal::is_bool(v: &JsonVal) -> Bool
fn JsonVal::get(v: &JsonVal, key: String) -> Option<JsonVal>
fn JsonVal::get_bytes(v: &JsonVal, key: &Array<U8>) -> Option<JsonVal>
fn JsonVal::len(v: &JsonVal) -> U32
fn JsonVal::at(v: &JsonVal, elem_idx: U32) -> Option<JsonVal>
fn JsonVal::as_bool(v: &JsonVal) -> Option<Bool>
fn JsonVal::as_u64(v: &JsonVal) -> Option<U64>
fn JsonVal::as_i64(v: &JsonVal) -> Option<I64>
fn JsonVal::as_f64(v: &JsonVal) -> Option<F64>
fn JsonVal::decode_string(v: &JsonVal, out: &Array<U8>) -> Bool
fn JsonVal::start(v: &JsonVal) -> U32
fn JsonVal::end(v: &JsonVal) -> U32
fn JsonState::new() -> JsonState
fn JsonState::write_obj_begin(self: &JsonState, out: &Array<U8>) -> U32
fn JsonState::write_obj_end(self: &JsonState, out: &Array<U8>) -> U32
fn JsonState::write_arr_begin(self: &JsonState, out: &Array<U8>) -> U32
fn JsonState::write_arr_end(self: &JsonState, out: &Array<U8>) -> U32
fn JsonState::write_key_bytes(self: &JsonState, out: &Array<U8>, key: &Array<U8>) -> Bool
fn JsonState::write_key(self: &JsonState, out: &Array<U8>, key: String) -> Bool
fn JsonState::write_bytes(self: &JsonState, out: &Array<U8>, val: &Array<U8>) -> Bool
fn JsonState::write_str(self: &JsonState, out: &Array<U8>, val: String) -> Bool
fn JsonState::write_slice(self: &JsonState, out: &Array<U8>, src: &Array<U8>, start: U32, end: U32) -> Bool
fn JsonState::write_u64(self: &JsonState, out: &Array<U8>, val: U64) -> U32
fn JsonState::write_i64(self: &JsonState, out: &Array<U8>, val: I64) -> U32
fn JsonState::write_f64(self: &JsonState, out: &Array<U8>, val: F64) -> U32
fn JsonState::write_f64_field(self: &JsonState, out: &Array<U8>, key: String, val: F64) -> Bool
fn JsonState::write_bool(self: &JsonState, out: &Array<U8>, val: Bool) -> U32
fn JsonState::write_null(self: &JsonState, out: &Array<U8>) -> U32
fn JsonState::write_raw_bytes(self: &JsonState, out: &Array<U8>, raw: &Array<U8>) -> U32`],
    ['yaml', "YAML", `
type YamlDoc
fn yaml_write_indent(out: &Array<U8>, spaces: U32) -> U32
fn yaml_write_str(out: &Array<U8>, s: &Array<U8>) -> U32
fn yaml_write_str_lit(out: &Array<U8>, s: String) -> U32
fn yaml_write_key_bytes(out: &Array<U8>, key: &Array<U8>) -> U32
fn yaml_write_key(out: &Array<U8>, key: String) -> U32
fn yaml_write_seq_item(out: &Array<U8>, indent: U32) -> U32
fn yaml_write_bool(out: &Array<U8>, v: Bool) -> U32
fn yaml_write_null(out: &Array<U8>) -> U32
fn yaml_write_i64(out: &Array<U8>, value: I64) -> U32
fn yaml_write_f64(out: &Array<U8>, val: F64) -> U32
fn YamlDoc::new() -> YamlDoc
fn YamlDoc::root() -> U32
fn YamlDoc::error_code(self: &YamlDoc) -> U32
fn YamlDoc::error_pos(self: &YamlDoc) -> U32
fn YamlDoc::node_count(self: &YamlDoc) -> U32
fn YamlDoc::parse(self: &YamlDoc, src: &Array<U8>) -> Bool
fn YamlDoc::node_kind(self: &YamlDoc, id: U32) -> U32
fn YamlDoc::len(self: &YamlDoc, id: U32) -> U32
fn YamlDoc::first_child(self: &YamlDoc, node: U32) -> U32
fn YamlDoc::next_sibling(self: &YamlDoc, node: U32) -> U32
fn YamlDoc::as_raw_bounds(self: &YamlDoc, id: U32) -> U64
fn YamlDoc::is_null(self: &YamlDoc, src: &Array<U8>, id: U32) -> Bool
fn YamlDoc::as_bool(self: &YamlDoc, src: &Array<U8>, id: U32) -> Option<Bool>
fn YamlDoc::as_i64(self: &YamlDoc, src: &Array<U8>, id: U32) -> Option<I64>
fn YamlDoc::as_f64(self: &YamlDoc, src: &Array<U8>, id: U32) -> Option<F64>
fn YamlDoc::as_str(self: &YamlDoc, src: &Array<U8>, id: U32, out: &Array<U8>) -> Bool
fn YamlDoc::seq_get(self: &YamlDoc, seq_id: U32, index: U32) -> Option<U32>
fn YamlDoc::map_get_bytes(self: &YamlDoc, src: &Array<U8>, map_id: U32, key: &Array<U8>) -> Option<U32>
fn YamlDoc::map_get(self: &YamlDoc, src: &Array<U8>, map_id: U32, key: String) -> Option<U32>`],
    ['toml', "TOML", `
type TomlDoc
fn toml_write_table_header(out: &Array<U8>, name: String) -> U32
fn toml_write_array_table_header(out: &Array<U8>, name: String) -> U32
fn toml_write_str_value(out: &Array<U8>, val: &Array<U8>) -> U32
fn toml_write_str_lit(out: &Array<U8>, val: String) -> U32
fn toml_write_key_str(out: &Array<U8>, key: String, val: &Array<U8>) -> U32
fn toml_write_key_str_lit(out: &Array<U8>, key: String, val: String) -> U32
fn toml_write_key_i64(out: &Array<U8>, key: String, value: I64) -> U32
fn toml_write_key_f64(out: &Array<U8>, key: String, val: F64) -> U32
fn toml_write_key_bool(out: &Array<U8>, key: String, val: Bool) -> U32
fn TomlDoc::new() -> TomlDoc
fn TomlDoc::root() -> U32
fn TomlDoc::error_code(self: &TomlDoc) -> U32
fn TomlDoc::error_pos(self: &TomlDoc) -> U32
fn TomlDoc::node_count(self: &TomlDoc) -> U32
fn TomlDoc::parse(self: &TomlDoc, src: &Array<U8>) -> Bool
fn TomlDoc::node_kind(self: &TomlDoc, id: U32) -> U32
fn TomlDoc::len(self: &TomlDoc, id: U32) -> U32
fn TomlDoc::first_child(self: &TomlDoc, node: U32) -> U32
fn TomlDoc::next_sibling(self: &TomlDoc, node: U32) -> U32
fn TomlDoc::as_raw_bounds(self: &TomlDoc, id: U32) -> U64
fn TomlDoc::is_datetime(self: &TomlDoc, id: U32) -> Bool
fn TomlDoc::as_bool(self: &TomlDoc, src: &Array<U8>, id: U32) -> Option<Bool>
fn TomlDoc::as_i64(self: &TomlDoc, src: &Array<U8>, id: U32) -> Option<I64>
fn TomlDoc::as_f64(self: &TomlDoc, src: &Array<U8>, id: U32) -> Option<F64>
fn TomlDoc::as_str(self: &TomlDoc, src: &Array<U8>, id: U32, out: &Array<U8>) -> Bool
fn TomlDoc::array_get(self: &TomlDoc, arr_id: U32, index: U32) -> Option<U32>
fn TomlDoc::table_get_bytes(self: &TomlDoc, src: &Array<U8>, tbl_id: U32, key: &Array<U8>) -> Option<U32>
fn TomlDoc::table_get(self: &TomlDoc, src: &Array<U8>, tbl_id: U32, key: String) -> Option<U32>
fn TomlDoc::path_get(self: &TomlDoc, src: &Array<U8>, path: String) -> Option<U32>`],
    ['csv', "CSV", `
type CsvReader
struct CsvWriter
fn csv_write_field(field: &Array<U8>, delim: U8, out: &Array<U8>) -> U32
fn csv_write_field_str(field: String, delim: U8, out: &Array<U8>) -> U32
fn CsvReader::new(delim: U8) -> CsvReader
fn CsvReader::default() -> CsvReader
fn CsvReader::pos(self: &CsvReader) -> U32
fn CsvReader::delim(self: &CsvReader) -> U8
fn CsvReader::has_error(self: &CsvReader) -> Bool
fn CsvReader::is_eof(self: &CsvReader, src: &Array<U8>) -> Bool
fn CsvReader::next_row(self: &CsvReader, src: &Array<U8>, fields: &Array<U32>) -> Option<U32>
fn CsvReader::decode_field(self: &CsvReader, src: &Array<U8>, fields: &Array<U32>, col: U32, out: &Array<U8>) -> Bool
fn CsvWriter::new(out: &Array<U8>, state: &Array<U32>, delim: U8) -> CsvWriter
fn CsvWriter::default(out: &Array<U8>, state: &Array<U32>) -> CsvWriter
fn CsvWriter::field(w: &CsvWriter, value: String) -> U32
fn CsvWriter::field_bytes(w: &CsvWriter, value: &Array<U8>) -> U32
fn CsvWriter::end_row(w: &CsvWriter) -> U32
fn CsvWriter::end_row_crlf(w: &CsvWriter) -> U32
fn CsvWriter::col_count(w: &CsvWriter) -> U32
fn CsvWriter::len(w: &CsvWriter) -> U32`],
    ['base64', "Base64", `
struct Base64
fn base64_encode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn base64_decode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn base64_encode_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool
fn base64_decode_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool
fn base64url_encode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn base64url_decode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn base64url_encode_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool
fn base64url_decode_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::encode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::decode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::encode_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::decode_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::encode_url(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::decode_url(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::encode_url_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Base64::decode_url_nopad(input: &Array<U8>, output: &Array<U8>) -> Bool`],
    ['hex', "Hex", `
struct Hex
fn hex_encode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn hex_decode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Hex::encode(input: &Array<U8>, output: &Array<U8>) -> Bool
fn Hex::decode(input: &Array<U8>, output: &Array<U8>) -> Bool`],
    ['uuid', "UUIDs, versions 4 and 7", `
struct Uuid
fn uuid_nil() -> Uuid
fn uuid_max() -> Uuid
fn uuid_equal(a: Uuid, b: Uuid) -> Bool
fn uuid_compare(a: Uuid, b: Uuid) -> I32
fn uuid_version(u: Uuid) -> U32
fn uuid_variant(u: Uuid) -> U32
fn uuid_from_bytes(buf: &Array<U8>, off: U32) -> Option<Uuid>
fn uuid_to_bytes(u: Uuid, out: &Array<U8>) -> U32
fn uuid_v4_from_bytes(rand16: &Array<U8>) -> Option<Uuid>
fn uuid_v7_from_parts(unix_ms: U64, rand_a_12: U32, rand_b_62: U64) -> Uuid
fn uuid_parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<Uuid>
fn uuid_parse_bytes(buf: &Array<U8>) -> Option<Uuid>
fn uuid_parse(text: String) -> Option<Uuid>
fn uuid_format(u: Uuid, out: &Array<U8>) -> U32
fn uuid_format_upper(u: Uuid, out: &Array<U8>) -> U32
fn Uuid::nil() -> Uuid
fn Uuid::max() -> Uuid
fn Uuid::eq(a: Uuid, b: Uuid) -> Bool
fn Uuid::compare(a: Uuid, b: Uuid) -> I32
fn Uuid::hash(u: Uuid) -> U64
fn Uuid::default() -> Uuid
fn Uuid::version(u: Uuid) -> U32
fn Uuid::variant(u: Uuid) -> U32
fn Uuid::from_bytes(buf: &Array<U8>, off: U32) -> Option<Uuid>
fn Uuid::to_bytes(u: Uuid, out: &Array<U8>) -> U32
fn Uuid::v4_from_bytes(rand16: &Array<U8>) -> Option<Uuid>
fn Uuid::v7_from_parts(unix_ms: U64, rand_a_12: U32, rand_b_62: U64) -> Uuid
fn Uuid::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<Uuid>
fn Uuid::parse_bytes(buf: &Array<U8>) -> Option<Uuid>
fn Uuid::parse(text: String) -> Option<Uuid>
fn Uuid::format(u: Uuid, out: &Array<U8>) -> U32
fn Uuid::format_upper(u: Uuid, out: &Array<U8>) -> U32`],
    ['semver', "Version numbers and ranges", `
struct SemVer
fn semver_parse_slice(buf: StrView, start: U32, end: U32) -> Option<SemVer>
fn semver_parse(text: StrView) -> Option<SemVer>
fn semver_parse_bytes(buf: StrView) -> Option<SemVer>
fn semver_is_valid(text: StrView) -> Bool
fn semver_is_valid_bytes(buf: StrView) -> Bool
fn semver_compare(a: StrView, b: StrView) -> Option<I32>
fn semver_compare_bytes(a: StrView, b: StrView) -> Option<I32>
fn semver_format(v: SemVer, src: StrView, out: &Array<U8>) -> U32
fn semver_matches_req(req: StrView, ver: StrView) -> Bool
fn semver_matches_req_bytes(req: StrView, ver: StrView) -> Bool
fn SemVer::parse_slice(buf: StrView, start: U32, end: U32) -> Option<SemVer>
fn SemVer::parse_bytes(buf: StrView) -> Option<SemVer>
fn SemVer::parse(text: StrView) -> Option<SemVer>
fn SemVer::is_valid_bytes(buf: StrView) -> Bool
fn SemVer::is_valid(text: StrView) -> Bool
fn SemVer::compare_bytes(a: StrView, b: StrView) -> Option<I32>
fn SemVer::compare(a: StrView, b: StrView) -> Option<I32>
fn SemVer::format(v: &SemVer, src: StrView, out: &Array<U8>) -> U32
fn SemVer::matches_req_bytes(req: StrView, ver: StrView) -> Bool
fn SemVer::matches_req(req: StrView, ver: StrView) -> Bool`],
    ['compress', "gzip, zlib and DEFLATE", `
struct Deflate
struct Gzip
struct Zlib
enum Adler32
fn adler32_update(state: U32, data: &Array<U8>) -> U32
fn adler32(data: &Array<U8>) -> U32
fn deflate_decompress(src: &Array<U8>, out: &Array<U8>, max_out: U32) -> Bool
fn deflate_compress(src: &Array<U8>, out: &Array<U8>) -> U32
fn zlib_compress(src: &Array<U8>, out: &Array<U8>) -> U32
fn zlib_decompress(src: &Array<U8>, out: &Array<U8>, max_out: U32) -> Bool
fn gzip_compress(src: &Array<U8>, out: &Array<U8>) -> U32
fn gzip_decompress(src: &Array<U8>, out: &Array<U8>, max_out: U32) -> Bool
fn Deflate::compress(src: &Array<U8>, out: &Array<U8>) -> U32
fn Deflate::decompress(src: &Array<U8>, out: &Array<U8>, max_out: U32) -> Bool
fn Gzip::compress(src: &Array<U8>, out: &Array<U8>) -> U32
fn Gzip::decompress(src: &Array<U8>, out: &Array<U8>, max_out: U32) -> Bool
fn Zlib::compress(src: &Array<U8>, out: &Array<U8>) -> U32
fn Zlib::decompress(src: &Array<U8>, out: &Array<U8>, max_out: U32) -> Bool
fn Adler32::new() -> Adler32
fn Adler32::from_raw(state: U32) -> Adler32
fn Adler32::finish(h: Adler32) -> U32
fn Adler32::update(h: Adler32, data: &Array<U8>) -> Adler32
fn Adler32::update_slice(h: Adler32, data: &Array<U8>, start: U32, end: U32) -> Adler32`],
    ['crypto', "SHA, BLAKE3, HMAC and key derivation", `
type Sha256State
enum Crc32
enum Fnv1a64
struct Crypto
fn ct_bytes_equal(a: &Array<U8>, b: &Array<U8>) -> Bool
fn fnv1a64_update_slice(seed: U64, data: &Array<U8>, start: U32, end: U32) -> U64
fn fnv1a64_update(seed: U64, data: &Array<U8>) -> U64
fn fnv1a64(data: &Array<U8>) -> U64
fn fnv1a64_str(seed: U64, text: String) -> U64
fn crc32_update_slice(initial: U32, data: &Array<U8>, start: U32, end: U32) -> U32
fn crc32_update(initial: U32, data: &Array<U8>) -> U32
fn crc32(data: &Array<U8>) -> U32
fn sha1(data: &Array<U8>, out_20: &Array<U8>) -> U32
fn sha1_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn sha256(data: &Array<U8>, out_32: &Array<U8>) -> U32
fn sha256_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn hmac_sha256(key: &Array<U8>, msg: &Array<U8>, out_32: &Array<U8>) -> U32
fn hmac_sha256_hex(key: &Array<U8>, msg: &Array<U8>, out_hex: &Array<U8>) -> U32
fn sha512(data: &Array<U8>, out_64: &Array<U8>) -> U32
fn sha512_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn hmac_sha512(key: &Array<U8>, msg: &Array<U8>, out_64: &Array<U8>) -> U32
fn hmac_sha512_hex(key: &Array<U8>, msg: &Array<U8>, out_hex: &Array<U8>) -> U32
fn blake3(data: &Array<U8>, out_32: &Array<U8>) -> U32
fn blake3_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn blake3_keyed(key_32: &Array<U8>, data: &Array<U8>, out_32: &Array<U8>) -> Bool
fn blake3_derive_key(context: String, key_material: &Array<U8>, out_32: &Array<U8>) -> U32
fn hkdf_sha256_extract(salt: &Array<U8>, ikm: &Array<U8>, out_prk_32: &Array<U8>) -> U32
fn hkdf_sha256_expand(prk: &Array<U8>, info: &Array<U8>, out_len: U32, out: &Array<U8>) -> Bool
fn hkdf_sha256(salt: &Array<U8>, ikm: &Array<U8>, info: &Array<U8>, out_len: U32, out: &Array<U8>) -> Bool
fn pbkdf2_hmac_sha256(password: &Array<U8>, salt: &Array<U8>, iterations: U32, out_len: U32, out: &Array<U8>) -> Bool
fn Sha256State::new() -> Sha256State
fn Sha256State::update_slice(self: &Sha256State, data: &Array<U8>, start: U32, end: U32) -> Unit
fn Sha256State::update(self: &Sha256State, data: &Array<U8>) -> Unit
fn Sha256State::finalize(self: &Sha256State, out_32: &Array<U8>) -> U32
fn Sha256State::finalize_hex(self: &Sha256State, out_hex: &Array<U8>) -> U32
fn Crc32::new() -> Crc32
fn Crc32::from_raw(state: U32) -> Crc32
fn Crc32::finish(h: Crc32) -> U32
fn Crc32::update(h: Crc32, data: &Array<U8>) -> Crc32
fn Crc32::update_slice(h: Crc32, data: &Array<U8>, start: U32, end: U32) -> Crc32
fn Fnv1a64::new() -> Fnv1a64
fn Fnv1a64::from_seed(seed: U64) -> Fnv1a64
fn Fnv1a64::finish(h: Fnv1a64) -> U64
fn Fnv1a64::update(h: Fnv1a64, data: &Array<U8>) -> Fnv1a64
fn Fnv1a64::update_slice(h: Fnv1a64, data: &Array<U8>, start: U32, end: U32) -> Fnv1a64
fn Fnv1a64::update_str(h: Fnv1a64, text: String) -> Fnv1a64
fn Crypto::ct_eq(a: &Array<U8>, b: &Array<U8>) -> Bool
fn Crypto::crc32(data: &Array<U8>) -> U32
fn Crypto::fnv1a64(data: &Array<U8>) -> U64
fn Crypto::sha1(data: &Array<U8>, out_20: &Array<U8>) -> U32
fn Crypto::sha1_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn Crypto::sha256(data: &Array<U8>, out_32: &Array<U8>) -> U32
fn Crypto::sha256_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn Crypto::sha512(data: &Array<U8>, out_64: &Array<U8>) -> U32
fn Crypto::sha512_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn Crypto::hmac_sha256(key: &Array<U8>, msg: &Array<U8>, out_32: &Array<U8>) -> U32
fn Crypto::hmac_sha256_hex(key: &Array<U8>, msg: &Array<U8>, out_hex: &Array<U8>) -> U32
fn Crypto::hmac_sha512(key: &Array<U8>, msg: &Array<U8>, out_64: &Array<U8>) -> U32
fn Crypto::hmac_sha512_hex(key: &Array<U8>, msg: &Array<U8>, out_hex: &Array<U8>) -> U32
fn Crypto::blake3(data: &Array<U8>, out_32: &Array<U8>) -> U32
fn Crypto::blake3_hex(data: &Array<U8>, out_hex: &Array<U8>) -> U32
fn Crypto::blake3_keyed(key_32: &Array<U8>, data: &Array<U8>, out_32: &Array<U8>) -> Bool
fn Crypto::blake3_derive_key(context: String, key_material: &Array<U8>, out_32: &Array<U8>) -> U32
fn Crypto::hkdf_sha256_extract(salt: &Array<U8>, ikm: &Array<U8>, out_prk_32: &Array<U8>) -> U32
fn Crypto::hkdf_sha256_expand(prk: &Array<U8>, info: &Array<U8>, out_len: U32, out: &Array<U8>) -> Bool
fn Crypto::hkdf_sha256(salt: &Array<U8>, ikm: &Array<U8>, info: &Array<U8>, out_len: U32, out: &Array<U8>) -> Bool
fn Crypto::pbkdf2_hmac_sha256(password: &Array<U8>, salt: &Array<U8>, iterations: U32, out_len: U32, out: &Array<U8>) -> Bool`],
  ]],
  ["Numbers", [
    ['math', "Square roots, powers, trigonometry", `
struct MathDD
struct MathTrigRed
fn rotl32(x: U32, n: U32) -> U32
fn rotr32(x: U32, n: U32) -> U32
fn rotl64(x: U64, n: U32) -> U64
fn rotr64(x: U64, n: U32) -> U64
fn popcnt32(word: U32) -> U32
fn popcnt64(word: U64) -> U32
fn ctz32(x: U32) -> U32
fn ctz64(x: U64) -> U32
fn clz32(x: U32) -> U32
fn clz64(x: U64) -> U32
fn bswap16(x: U16) -> U16
fn bswap32(x: U32) -> U32
fn bswap64(x: U64) -> U64
fn is_pow2_u32(x: U32) -> Bool
fn is_pow2_u64(x: U64) -> Bool
fn next_pow2_u32(x: U32) -> U32
fn next_pow2_u64(x: U64) -> U64
fn f64_pos_inf() -> F64
fn f64_neg_inf() -> F64
fn f64_nan() -> F64
fn f64_is_nan(x: F64) -> Bool
fn f64_is_finite(x: F64) -> Bool
fn f64_is_inf(x: F64) -> Bool
fn f64_is_sign_neg(x: F64) -> Bool
fn f64_abs(x: F64) -> F64
fn f64_copysign(mag: F64, sign: F64) -> F64
fn f32_pos_inf() -> F32
fn f32_neg_inf() -> F32
fn f32_nan() -> F32
fn f32_is_nan(x: F32) -> Bool
fn f32_is_finite(x: F32) -> Bool
fn f32_is_inf(x: F32) -> Bool
fn f32_abs(x: F32) -> F32
fn f32_copysign(mag: F32, sign: F32) -> F32
fn f64_from_u32(n: U32) -> F64
fn f64_from_u64(n: U64) -> F64
fn f64_from_i64(n: I64) -> F64
fn f64_trunc_u64(x: F64) -> U64
fn f64_trunc(x: F64) -> F64
fn f64_floor(x: F64) -> F64
fn f64_ceil(x: F64) -> F64
fn f64_round(x: F64) -> F64
fn f64_fract(x: F64) -> F64
fn f64_mod(x: F64, y: F64) -> F64
fn f64_lerp(a: F64, b: F64, t: F64) -> F64
fn f64_sqrt(x: F64) -> F64
fn f64_hypot(x: F64, y: F64) -> F64
fn f64_exp(x: F64) -> F64
fn f64_ln(x: F64) -> F64
fn f64_log2(x: F64) -> F64
fn f64_log10(x: F64) -> F64
fn f64_pow(base: F64, exp: F64) -> F64
fn f64_sin(x: F64) -> F64
fn f64_cos(x: F64) -> F64
fn f64_tan(x: F64) -> F64
fn f64_atan(x: F64) -> F64
fn f64_atan2(y: F64, x: F64) -> F64
fn f64_asin(x: F64) -> F64
fn f64_acos(x: F64) -> F64
fn f64_erfc(x: F64) -> F64
fn f64_erf(x: F64) -> F64
fn f64_from_f32(x: F32) -> F64
fn f32_from_f64(x: F64) -> F32
fn f64_cbrt(x: F64) -> F64
fn f64_expm1(x: F64) -> F64
fn f64_log1p(x: F64) -> F64
fn f64_sinh(x: F64) -> F64
fn f64_cosh(x: F64) -> F64
fn f64_tanh(x: F64) -> F64
fn f32_sqrt(x: F32) -> F32
fn f32_cbrt(x: F32) -> F32
fn f32_hypot(x: F32, y: F32) -> F32
fn f32_exp(x: F32) -> F32
fn f32_expm1(x: F32) -> F32
fn f32_ln(x: F32) -> F32
fn f32_log1p(x: F32) -> F32
fn f32_log2(x: F32) -> F32
fn f32_log10(x: F32) -> F32
fn f32_pow(x: F32, y: F32) -> F32
fn f32_sin(x: F32) -> F32
fn f32_cos(x: F32) -> F32
fn f32_tan(x: F32) -> F32
fn f32_atan(x: F32) -> F32
fn f32_atan2(y: F32, x: F32) -> F32
fn f32_asin(x: F32) -> F32
fn f32_acos(x: F32) -> F32
fn f32_sinh(x: F32) -> F32
fn f32_cosh(x: F32) -> F32
fn f32_tanh(x: F32) -> F32
fn U16::bswap(x: U16) -> U16
fn U32::rotl(x: U32, n: U32) -> U32
fn U32::rotr(x: U32, n: U32) -> U32
fn U32::popcnt(word: U32) -> U32
fn U32::ctz(x: U32) -> U32
fn U32::clz(x: U32) -> U32
fn U32::bswap(x: U32) -> U32
fn U32::is_pow2(x: U32) -> Bool
fn U32::next_pow2(x: U32) -> U32
fn U64::rotl(x: U64, n: U32) -> U64
fn U64::rotr(x: U64, n: U32) -> U64
fn U64::popcnt(word: U64) -> U32
fn U64::ctz(x: U64) -> U32
fn U64::clz(x: U64) -> U32
fn U64::bswap(x: U64) -> U64
fn U64::is_pow2(x: U64) -> Bool
fn U64::next_pow2(x: U64) -> U64
fn F64::pos_inf() -> F64
fn F64::neg_inf() -> F64
fn F64::nan() -> F64
fn F64::is_nan(x: F64) -> Bool
fn F64::is_finite(x: F64) -> Bool
fn F64::is_inf(x: F64) -> Bool
fn F64::is_sign_neg(x: F64) -> Bool
fn F64::abs(x: F64) -> F64
fn F64::copysign(mag: F64, sign: F64) -> F64
fn F64::from_u32(n: U32) -> F64
fn F64::from_u64(n: U64) -> F64
fn F64::from_i64(n: I64) -> F64
fn F64::from_f32(x: F32) -> F64
fn F64::to_f32(x: F64) -> F32
fn F64::trunc_u64(x: F64) -> U64
fn F64::trunc(x: F64) -> F64
fn F64::floor(x: F64) -> F64
fn F64::ceil(x: F64) -> F64
fn F64::round(x: F64) -> F64
fn F64::fract(x: F64) -> F64
fn F64::rem(x: F64, y: F64) -> F64
fn F64::lerp(a: F64, b: F64, t: F64) -> F64
fn F64::sqrt(x: F64) -> F64
fn F64::cbrt(x: F64) -> F64
fn F64::hypot(x: F64, y: F64) -> F64
fn F64::exp(x: F64) -> F64
fn F64::expm1(x: F64) -> F64
fn F64::ln(x: F64) -> F64
fn F64::log1p(x: F64) -> F64
fn F64::log2(x: F64) -> F64
fn F64::log10(x: F64) -> F64
fn F64::pow(base: F64, exp: F64) -> F64
fn F64::sin(x: F64) -> F64
fn F64::cos(x: F64) -> F64
fn F64::tan(x: F64) -> F64
fn F64::atan(x: F64) -> F64
fn F64::atan2(y: F64, x: F64) -> F64
fn F64::asin(x: F64) -> F64
fn F64::acos(x: F64) -> F64
fn F64::sinh(x: F64) -> F64
fn F64::cosh(x: F64) -> F64
fn F64::tanh(x: F64) -> F64
fn F64::erf(x: F64) -> F64
fn F64::erfc(x: F64) -> F64
fn F32::pos_inf() -> F32
fn F32::neg_inf() -> F32
fn F32::nan() -> F32
fn F32::is_nan(x: F32) -> Bool
fn F32::is_finite(x: F32) -> Bool
fn F32::is_inf(x: F32) -> Bool
fn F32::abs(x: F32) -> F32
fn F32::copysign(mag: F32, sign: F32) -> F32
fn F32::from_f64(x: F64) -> F32
fn F32::to_f64(x: F32) -> F64
fn F32::sqrt(x: F32) -> F32
fn F32::cbrt(x: F32) -> F32
fn F32::hypot(x: F32, y: F32) -> F32
fn F32::exp(x: F32) -> F32
fn F32::expm1(x: F32) -> F32
fn F32::ln(x: F32) -> F32
fn F32::log1p(x: F32) -> F32
fn F32::log2(x: F32) -> F32
fn F32::log10(x: F32) -> F32
fn F32::pow(x: F32, y: F32) -> F32
fn F32::sin(x: F32) -> F32
fn F32::cos(x: F32) -> F32
fn F32::tan(x: F32) -> F32
fn F32::atan(x: F32) -> F32
fn F32::atan2(y: F32, x: F32) -> F32
fn F32::asin(x: F32) -> F32
fn F32::acos(x: F32) -> F32
fn F32::sinh(x: F32) -> F32
fn F32::cosh(x: F32) -> F32
fn F32::tanh(x: F32) -> F32`],
    ['numbers', "Turn numbers into text and back", `
fn append_u32_decimal(output: &Array<U8>, value: U32) -> U32
fn append_u64_decimal(output: &Array<U8>, value: U64) -> U32
fn append_i32_decimal(output: &Array<U8>, value: I32) -> U32
fn append_i64_decimal(output: &Array<U8>, value: I64) -> U32
fn append_u32_hex(output: &Array<U8>, value: U32, upper: Bool) -> U32
fn append_u32_hex_padded(output: &Array<U8>, value: U32, upper: Bool) -> U32
fn append_u64_hex(output: &Array<U8>, value: U64, upper: Bool) -> U32
fn append_u64_hex_padded(output: &Array<U8>, value: U64, upper: Bool) -> U32
fn append_u32_bin(output: &Array<U8>, value: U32) -> U32
fn append_u64_bin(output: &Array<U8>, value: U64) -> U32
fn parse_u32_decimal(text: String) -> Option<U32>
fn parse_u64_decimal(text: String) -> Option<U64>
fn parse_i32_decimal(text: String) -> Option<I32>
fn parse_i64_decimal(text: String) -> Option<I64>
fn parse_u32_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U32>
fn parse_u32_decimal_bytes(buf: &Array<U8>) -> Option<U32>
fn parse_u64_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U64>
fn parse_u64_decimal_slice_or(buf: &Array<U8>, start: U32, end: U32, default: U64) -> U64
fn parse_u64_decimal_or(text: String, default: U64) -> U64
fn parse_u64_decimal_bytes(buf: &Array<U8>) -> Option<U64>
fn parse_i32_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I32>
fn parse_i32_decimal_bytes(buf: &Array<U8>) -> Option<I32>
fn parse_i64_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I64>
fn parse_i64_decimal_slice_or(buf: &Array<U8>, start: U32, end: U32, default: I64) -> I64
fn parse_i64_decimal_or(text: String, default: I64) -> I64
fn parse_i64_decimal_bytes(buf: &Array<U8>) -> Option<I64>
fn parse_u8_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U8>
fn parse_u16_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U16>
fn parse_i8_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I8>
fn parse_i16_decimal_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I16>
fn parse_u32_hex_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U32>
fn parse_u32_hex_bytes(buf: &Array<U8>) -> Option<U32>
fn parse_u32_hex(text: String) -> Option<U32>
fn parse_u64_hex_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U64>
fn parse_u64_hex_bytes(buf: &Array<U8>) -> Option<U64>
fn parse_u64_hex(text: String) -> Option<U64>
fn parse_u64_radix_slice(buf: &Array<U8>, start: U32, end: U32, radix: U32) -> Option<U64>
fn parse_f64_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<F64>
fn parse_f64_bytes(buf: &Array<U8>) -> Option<F64>
fn parse_f64(text: String) -> Option<F64>
fn parse_f32_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<F32>
fn parse_f32_bytes(buf: &Array<U8>) -> Option<F32>
fn parse_f32(text: String) -> Option<F32>
fn parse_f64_slice_or(buf: &Array<U8>, start: U32, end: U32, default: F64) -> F64
fn parse_f64_bytes_or(buf: &Array<U8>, default: F64) -> F64
fn parse_f64_or(text: String, default: F64) -> F64
fn parse_f32_slice_or(buf: &Array<U8>, start: U32, end: U32, default: F32) -> F32
fn parse_f32_bytes_or(buf: &Array<U8>, default: F32) -> F32
fn parse_f32_or(text: String, default: F32) -> F32
fn append_f64_decimal(output: &Array<U8>, val: F64) -> U32
fn append_f32_decimal(output: &Array<U8>, val: F32) -> U32
fn append_f64_fixed(output: &Array<U8>, val: F64, decimals: U32) -> U32
fn u32_checked_add(a: U32, b: U32) -> Option<U32>
fn u32_checked_sub(a: U32, b: U32) -> Option<U32>
fn u32_checked_mul(a: U32, b: U32) -> Option<U32>
fn u32_saturating_add(a: U32, b: U32) -> U32
fn u32_saturating_sub(a: U32, b: U32) -> U32
fn u32_saturating_mul(a: U32, b: U32) -> U32
fn u64_checked_add(a: U64, b: U64) -> Option<U64>
fn u64_checked_sub(a: U64, b: U64) -> Option<U64>
fn u64_mul_hi(a: U64, b: U64) -> U64
fn u64_checked_mul(a: U64, b: U64) -> Option<U64>
fn u64_saturating_add(a: U64, b: U64) -> U64
fn u64_saturating_sub(a: U64, b: U64) -> U64
fn u64_saturating_mul(a: U64, b: U64) -> U64
fn i32_checked_add(a: I32, b: I32) -> Option<I32>
fn i32_checked_sub(a: I32, b: I32) -> Option<I32>
fn i32_checked_mul(a: I32, b: I32) -> Option<I32>
fn i32_saturating_add(a: I32, b: I32) -> I32
fn i32_saturating_sub(a: I32, b: I32) -> I32
fn i64_checked_add(a: I64, b: I64) -> Option<I64>
fn i64_checked_sub(a: I64, b: I64) -> Option<I64>
fn i64_checked_mul(a: I64, b: I64) -> Option<I64>
fn i64_saturating_add(a: I64, b: I64) -> I64
fn i64_saturating_sub(a: I64, b: I64) -> I64
fn U8::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U8>
fn I8::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I8>
fn U16::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U16>
fn I16::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I16>
fn U32::parse(text: String) -> Option<U32>
fn U32::parse_bytes(buf: &Array<U8>) -> Option<U32>
fn U32::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U32>
fn U32::parse_hex(text: String) -> Option<U32>
fn U32::parse_hex_bytes(buf: &Array<U8>) -> Option<U32>
fn U32::parse_hex_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U32>
fn U32::checked_add(a: U32, b: U32) -> Option<U32>
fn U32::checked_sub(a: U32, b: U32) -> Option<U32>
fn U32::checked_mul(a: U32, b: U32) -> Option<U32>
fn U32::saturating_add(a: U32, b: U32) -> U32
fn U32::saturating_sub(a: U32, b: U32) -> U32
fn U32::saturating_mul(a: U32, b: U32) -> U32
fn U64::parse(text: String) -> Option<U64>
fn U64::parse_bytes(buf: &Array<U8>) -> Option<U64>
fn U64::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U64>
fn U64::parse_or(text: String, default: U64) -> U64
fn U64::parse_slice_or(buf: &Array<U8>, start: U32, end: U32, default: U64) -> U64
fn U64::parse_hex(text: String) -> Option<U64>
fn U64::parse_hex_bytes(buf: &Array<U8>) -> Option<U64>
fn U64::parse_hex_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<U64>
fn U64::parse_radix_slice(buf: &Array<U8>, start: U32, end: U32, radix: U32) -> Option<U64>
fn U64::checked_add(a: U64, b: U64) -> Option<U64>
fn U64::checked_sub(a: U64, b: U64) -> Option<U64>
fn U64::mul_hi(a: U64, b: U64) -> U64
fn U64::checked_mul(a: U64, b: U64) -> Option<U64>
fn U64::saturating_add(a: U64, b: U64) -> U64
fn U64::saturating_sub(a: U64, b: U64) -> U64
fn U64::saturating_mul(a: U64, b: U64) -> U64
fn I32::parse(text: String) -> Option<I32>
fn I32::parse_bytes(buf: &Array<U8>) -> Option<I32>
fn I32::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I32>
fn I32::checked_add(a: I32, b: I32) -> Option<I32>
fn I32::checked_sub(a: I32, b: I32) -> Option<I32>
fn I32::checked_mul(a: I32, b: I32) -> Option<I32>
fn I32::saturating_add(a: I32, b: I32) -> I32
fn I32::saturating_sub(a: I32, b: I32) -> I32
fn I64::parse(text: String) -> Option<I64>
fn I64::parse_bytes(buf: &Array<U8>) -> Option<I64>
fn I64::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<I64>
fn I64::parse_or(text: String, default: I64) -> I64
fn I64::parse_slice_or(buf: &Array<U8>, start: U32, end: U32, default: I64) -> I64
fn I64::checked_add(a: I64, b: I64) -> Option<I64>
fn I64::checked_sub(a: I64, b: I64) -> Option<I64>
fn I64::checked_mul(a: I64, b: I64) -> Option<I64>
fn I64::saturating_add(a: I64, b: I64) -> I64
fn I64::saturating_sub(a: I64, b: I64) -> I64
fn F32::parse(text: String) -> Option<F32>
fn F32::parse_bytes(buf: &Array<U8>) -> Option<F32>
fn F32::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<F32>
fn F32::parse_or(text: String, default: F32) -> F32
fn F32::parse_bytes_or(buf: &Array<U8>, default: F32) -> F32
fn F32::parse_slice_or(buf: &Array<U8>, start: U32, end: U32, default: F32) -> F32
fn F64::parse(text: String) -> Option<F64>
fn F64::parse_bytes(buf: &Array<U8>) -> Option<F64>
fn F64::parse_slice(buf: &Array<U8>, start: U32, end: U32) -> Option<F64>
fn F64::parse_or(text: String, default: F64) -> F64
fn F64::parse_bytes_or(buf: &Array<U8>, default: F64) -> F64
fn F64::parse_slice_or(buf: &Array<U8>, start: U32, end: U32, default: F64) -> F64`],
    ['checked_math', "Arithmetic that catches overflow", `
fn add_no_overflow_u32(a: U32, b: U32) -> Bool
fn add_no_overflow_u64(a: U64, b: U64) -> Bool
fn window_in_bounds(off: U32, stride: U32, len: U32) -> Bool
fn window_in_bounds_u64(off: U64, stride: U64, len: U64) -> Bool
fn window_end_u32(off: U32, stride: U32, len: U32) -> Option<U32>
fn saturating_add_u32(a: U32, b: U32) -> U32
fn saturating_sub_u32(a: U32, b: U32) -> U32
fn saturating_mul_u32(a: U32, b: U32) -> U32
fn saturating_add_u64(a: U64, b: U64) -> U64
fn saturating_sub_u64(a: U64, b: U64) -> U64
fn checked_add_u32(a: U32, b: U32) -> Option<U32>
fn checked_sub_u32(a: U32, b: U32) -> Option<U32>
fn checked_mul_u32(a: U32, b: U32) -> Option<U32>
fn checked_add_u64(a: U64, b: U64) -> Option<U64>
fn checked_sub_u64(a: U64, b: U64) -> Option<U64>
fn window_end_u64(off: U64, stride: U64, len: U64) -> Option<U64>`],
    ['random', "Repeatable random numbers", `
type SplitMix64
fn SplitMix64::new(seed: U64) -> SplitMix64
fn SplitMix64::state(self: &SplitMix64) -> U64
fn SplitMix64::next_u64(self: &SplitMix64) -> U64
fn SplitMix64::next_u32(self: &SplitMix64) -> U32
fn SplitMix64::bounded(self: &SplitMix64, bound: U32) -> U32
fn SplitMix64::bounded_u64(self: &SplitMix64, bound: U64) -> U64
fn SplitMix64::next_bool(self: &SplitMix64) -> Bool
fn SplitMix64::next_f64(self: &SplitMix64) -> F64
fn SplitMix64::fill_bytes(self: &SplitMix64, out: &Array<U8>, count: U32) -> U32
fn SplitMix64::shuffle_u32(self: &SplitMix64, items: &Array<U32>) -> Unit
fn SplitMix64::shuffle_u64(self: &SplitMix64, items: &Array<U64>) -> Unit
fn SplitMix64::shuffle<T>(self: &SplitMix64, items: &Array<T>) -> Unit`],
    ['stats', "Averages, medians and spread", `
struct Stats
fn stats_sum(xs: &Array<F64>) -> F64
fn stats_mean(xs: &Array<F64>) -> Option<F64>
fn stats_min(xs: &Array<F64>) -> Option<F64>
fn stats_max(xs: &Array<F64>) -> Option<F64>
fn stats_variance(xs: &Array<F64>) -> Option<F64>
fn stats_sample_variance(xs: &Array<F64>) -> Option<F64>
fn stats_stddev(xs: &Array<F64>) -> Option<F64>
fn stats_sample_stddev(xs: &Array<F64>) -> Option<F64>
fn stats_percentile(xs: &Array<F64>, p: F64) -> Option<F64>
fn stats_median(xs: &Array<F64>) -> Option<F64>
fn stats_iqr(xs: &Array<F64>) -> Option<F64>
fn stats_mad(xs: &Array<F64>) -> Option<F64>
fn stats_dot(a: &Array<F64>, b: &Array<F64>) -> Option<F64>
fn stats_covariance(a: &Array<F64>, b: &Array<F64>) -> Option<F64>
fn stats_sample_covariance(a: &Array<F64>, b: &Array<F64>) -> Option<F64>
fn stats_correlation(a: &Array<F64>, b: &Array<F64>) -> Option<F64>
fn Stats::sum(xs: &Array<F64>) -> F64
fn Stats::mean(xs: &Array<F64>) -> Option<F64>
fn Stats::min(xs: &Array<F64>) -> Option<F64>
fn Stats::max(xs: &Array<F64>) -> Option<F64>
fn Stats::variance(xs: &Array<F64>) -> Option<F64>
fn Stats::sample_variance(xs: &Array<F64>) -> Option<F64>
fn Stats::stddev(xs: &Array<F64>) -> Option<F64>
fn Stats::sample_stddev(xs: &Array<F64>) -> Option<F64>
fn Stats::median(xs: &Array<F64>) -> Option<F64>
fn Stats::percentile(xs: &Array<F64>, p: F64) -> Option<F64>
fn Stats::iqr(xs: &Array<F64>) -> Option<F64>
fn Stats::mad(xs: &Array<F64>) -> Option<F64>
fn Stats::dot(a: &Array<F64>, b: &Array<F64>) -> Option<F64>
fn Stats::covariance(a: &Array<F64>, b: &Array<F64>) -> Option<F64>
fn Stats::sample_covariance(a: &Array<F64>, b: &Array<F64>) -> Option<F64>
fn Stats::correlation(a: &Array<F64>, b: &Array<F64>) -> Option<F64>`],
  ]],
  ["Low level", [
    ['atomic', "Atomics, locks and ring buffers", `
struct AtomicU32
struct AtomicU64
struct AtomicUSize
struct AtomicBool
struct SpinLock
struct Once
struct RwSpinLock
struct WaitGroup
struct SpscRing<t>
fn atomic_u32_init(v: U32) -> AtomicU32
fn atomic_u64_init(v: U64) -> AtomicU64
fn atomic_usize_init(v: USize) -> AtomicUSize
fn atomic_bool_init(v: Bool) -> AtomicBool
fn fence_acquire() -> Unit
fn fence_release() -> Unit
fn fence_acq_rel() -> Unit
fn fence_seq_cst() -> Unit
fn compiler_barrier_acq_rel() -> Unit
unsafe fn atomic_u32_load_relaxed(p: Ptr<AtomicU32>) -> U32
unsafe fn atomic_u32_load_acquire(p: Ptr<AtomicU32>) -> U32
unsafe fn atomic_u32_load_seq_cst(p: Ptr<AtomicU32>) -> U32
unsafe fn atomic_u32_store_relaxed(p: MutPtr<AtomicU32>, v: U32) -> Unit
unsafe fn atomic_u32_store_release(p: MutPtr<AtomicU32>, v: U32) -> Unit
unsafe fn atomic_u32_store_seq_cst(p: MutPtr<AtomicU32>, v: U32) -> Unit
unsafe fn atomic_u32_swap(p: MutPtr<AtomicU32>, v: U32) -> U32
unsafe fn atomic_u32_fetch_add(p: MutPtr<AtomicU32>, delta: U32) -> U32
unsafe fn atomic_u32_fetch_sub(p: MutPtr<AtomicU32>, delta: U32) -> U32
unsafe fn atomic_u32_fetch_and(p: MutPtr<AtomicU32>, mask: U32) -> U32
unsafe fn atomic_u32_fetch_or(p: MutPtr<AtomicU32>, mask: U32) -> U32
unsafe fn atomic_u32_fetch_xor(p: MutPtr<AtomicU32>, mask: U32) -> U32
unsafe fn atomic_u32_cas(p: MutPtr<AtomicU32>, expected: U32, desired: U32) -> U32
unsafe fn atomic_u64_load_relaxed(p: Ptr<AtomicU64>) -> U64
unsafe fn atomic_u64_load_acquire(p: Ptr<AtomicU64>) -> U64
unsafe fn atomic_u64_load_seq_cst(p: Ptr<AtomicU64>) -> U64
unsafe fn atomic_u64_store_relaxed(p: MutPtr<AtomicU64>, v: U64) -> Unit
unsafe fn atomic_u64_store_release(p: MutPtr<AtomicU64>, v: U64) -> Unit
unsafe fn atomic_u64_store_seq_cst(p: MutPtr<AtomicU64>, v: U64) -> Unit
unsafe fn atomic_u64_swap(p: MutPtr<AtomicU64>, v: U64) -> U64
unsafe fn atomic_u64_fetch_add(p: MutPtr<AtomicU64>, delta: U64) -> U64
unsafe fn atomic_u64_fetch_sub(p: MutPtr<AtomicU64>, delta: U64) -> U64
unsafe fn atomic_u64_fetch_and(p: MutPtr<AtomicU64>, mask: U64) -> U64
unsafe fn atomic_u64_fetch_or(p: MutPtr<AtomicU64>, mask: U64) -> U64
unsafe fn atomic_u64_fetch_xor(p: MutPtr<AtomicU64>, mask: U64) -> U64
unsafe fn atomic_u64_cas(p: MutPtr<AtomicU64>, expected: U64, desired: U64) -> U64
unsafe fn atomic_usize_load_relaxed(p: Ptr<AtomicUSize>) -> USize
unsafe fn atomic_usize_load_acquire(p: Ptr<AtomicUSize>) -> USize
unsafe fn atomic_usize_load_seq_cst(p: Ptr<AtomicUSize>) -> USize
unsafe fn atomic_usize_store_relaxed(p: MutPtr<AtomicUSize>, v: USize) -> Unit
unsafe fn atomic_usize_store_release(p: MutPtr<AtomicUSize>, v: USize) -> Unit
unsafe fn atomic_usize_store_seq_cst(p: MutPtr<AtomicUSize>, v: USize) -> Unit
unsafe fn atomic_usize_swap(p: MutPtr<AtomicUSize>, v: USize) -> USize
unsafe fn atomic_usize_fetch_add(p: MutPtr<AtomicUSize>, delta: USize) -> USize
unsafe fn atomic_usize_fetch_sub(p: MutPtr<AtomicUSize>, delta: USize) -> USize
unsafe fn atomic_usize_fetch_and(p: MutPtr<AtomicUSize>, mask: USize) -> USize
unsafe fn atomic_usize_fetch_or(p: MutPtr<AtomicUSize>, mask: USize) -> USize
unsafe fn atomic_usize_fetch_xor(p: MutPtr<AtomicUSize>, mask: USize) -> USize
unsafe fn atomic_usize_cas(p: MutPtr<AtomicUSize>, expected: USize, desired: USize) -> USize
unsafe fn atomic_bool_load_relaxed(p: Ptr<AtomicBool>) -> Bool
unsafe fn atomic_bool_load_acquire(p: Ptr<AtomicBool>) -> Bool
unsafe fn atomic_bool_load_seq_cst(p: Ptr<AtomicBool>) -> Bool
unsafe fn atomic_bool_store_relaxed(p: MutPtr<AtomicBool>, v: Bool) -> Unit
unsafe fn atomic_bool_store_release(p: MutPtr<AtomicBool>, v: Bool) -> Unit
unsafe fn atomic_bool_store_seq_cst(p: MutPtr<AtomicBool>, v: Bool) -> Unit
unsafe fn atomic_bool_swap_acq_rel(p: MutPtr<AtomicBool>, v: Bool) -> Bool
unsafe fn atomic_bool_swap_seq_cst(p: MutPtr<AtomicBool>, v: Bool) -> Bool
unsafe fn atomic_bool_cas_acq_rel(p: MutPtr<AtomicBool>, expected: Bool, desired: Bool) -> Bool
unsafe fn atomic_bool_cas_seq_cst(p: MutPtr<AtomicBool>, expected: Bool, desired: Bool) -> Bool
fn spinlock_init() -> SpinLock
unsafe fn spinlock_is_locked(lock: Ptr<SpinLock>) -> Bool
unsafe fn spinlock_try_lock(lock: MutPtr<SpinLock>) -> Bool
unsafe fn spinlock_lock(lock: MutPtr<SpinLock>) -> Unit
unsafe fn spinlock_unlock(lock: MutPtr<SpinLock>) -> Unit
fn once_init() -> Once
unsafe fn once_is_done(o: Ptr<Once>) -> Bool
unsafe fn once_begin(o: MutPtr<Once>) -> Bool
unsafe fn once_complete(o: MutPtr<Once>) -> Unit
fn rwlock_init() -> RwSpinLock
unsafe fn rwlock_reader_count(lock: Ptr<RwSpinLock>) -> U32
unsafe fn rwlock_is_write_locked(lock: Ptr<RwSpinLock>) -> Bool
unsafe fn rwlock_try_read_lock(lock: MutPtr<RwSpinLock>) -> Bool
unsafe fn rwlock_read_lock(lock: MutPtr<RwSpinLock>) -> Unit
unsafe fn rwlock_read_unlock(lock: MutPtr<RwSpinLock>) -> Unit
unsafe fn rwlock_try_write_lock(lock: MutPtr<RwSpinLock>) -> Bool
unsafe fn rwlock_write_lock(lock: MutPtr<RwSpinLock>) -> Unit
unsafe fn rwlock_write_unlock(lock: MutPtr<RwSpinLock>) -> Unit
fn waitgroup_init() -> WaitGroup
unsafe fn waitgroup_add(wg: MutPtr<WaitGroup>, delta: U32) -> Unit
unsafe fn waitgroup_done(wg: MutPtr<WaitGroup>) -> Unit
unsafe fn waitgroup_count(wg: Ptr<WaitGroup>) -> U32
unsafe fn waitgroup_wait(wg: Ptr<WaitGroup>) -> Unit
fn spsc_init<t>(buf: MutPtr<t>, capacity_pow2: U32) -> SpscRing<t>
unsafe fn spsc_capacity<t>(r: Ptr<SpscRing<t>>) -> U32
unsafe fn spsc_len<t>(r: Ptr<SpscRing<t>>) -> U32
unsafe fn spsc_is_empty<t>(r: Ptr<SpscRing<t>>) -> Bool
unsafe fn spsc_is_full<t>(r: Ptr<SpscRing<t>>) -> Bool
unsafe fn spsc_try_push<t>(r: MutPtr<SpscRing<t>>, val: t) -> Bool
unsafe fn spsc_try_pop<t>(r: MutPtr<SpscRing<t>>) -> Option<t>
fn AtomicU32::init(v: U32) -> AtomicU32
unsafe fn AtomicU32::load_relaxed(p: Ptr<AtomicU32>) -> U32
unsafe fn AtomicU32::load_acquire(p: Ptr<AtomicU32>) -> U32
unsafe fn AtomicU32::load_seq_cst(p: Ptr<AtomicU32>) -> U32
unsafe fn AtomicU32::store_relaxed(p: MutPtr<AtomicU32>, v: U32) -> Unit
unsafe fn AtomicU32::store_release(p: MutPtr<AtomicU32>, v: U32) -> Unit
unsafe fn AtomicU32::store_seq_cst(p: MutPtr<AtomicU32>, v: U32) -> Unit
unsafe fn AtomicU32::swap(p: MutPtr<AtomicU32>, v: U32) -> U32
unsafe fn AtomicU32::fetch_add(p: MutPtr<AtomicU32>, delta: U32) -> U32
unsafe fn AtomicU32::fetch_sub(p: MutPtr<AtomicU32>, delta: U32) -> U32
unsafe fn AtomicU32::fetch_and(p: MutPtr<AtomicU32>, mask: U32) -> U32
unsafe fn AtomicU32::fetch_or(p: MutPtr<AtomicU32>, mask: U32) -> U32
unsafe fn AtomicU32::fetch_xor(p: MutPtr<AtomicU32>, mask: U32) -> U32
unsafe fn AtomicU32::cas(p: MutPtr<AtomicU32>, expected: U32, desired: U32) -> U32
fn AtomicU64::init(v: U64) -> AtomicU64
unsafe fn AtomicU64::load_relaxed(p: Ptr<AtomicU64>) -> U64
unsafe fn AtomicU64::load_acquire(p: Ptr<AtomicU64>) -> U64
unsafe fn AtomicU64::load_seq_cst(p: Ptr<AtomicU64>) -> U64
unsafe fn AtomicU64::store_relaxed(p: MutPtr<AtomicU64>, v: U64) -> Unit
unsafe fn AtomicU64::store_release(p: MutPtr<AtomicU64>, v: U64) -> Unit
unsafe fn AtomicU64::store_seq_cst(p: MutPtr<AtomicU64>, v: U64) -> Unit
unsafe fn AtomicU64::swap(p: MutPtr<AtomicU64>, v: U64) -> U64
unsafe fn AtomicU64::fetch_add(p: MutPtr<AtomicU64>, delta: U64) -> U64
unsafe fn AtomicU64::fetch_sub(p: MutPtr<AtomicU64>, delta: U64) -> U64
unsafe fn AtomicU64::fetch_and(p: MutPtr<AtomicU64>, mask: U64) -> U64
unsafe fn AtomicU64::fetch_or(p: MutPtr<AtomicU64>, mask: U64) -> U64
unsafe fn AtomicU64::fetch_xor(p: MutPtr<AtomicU64>, mask: U64) -> U64
unsafe fn AtomicU64::cas(p: MutPtr<AtomicU64>, expected: U64, desired: U64) -> U64
fn AtomicUSize::init(v: USize) -> AtomicUSize
unsafe fn AtomicUSize::load_relaxed(p: Ptr<AtomicUSize>) -> USize
unsafe fn AtomicUSize::load_acquire(p: Ptr<AtomicUSize>) -> USize
unsafe fn AtomicUSize::load_seq_cst(p: Ptr<AtomicUSize>) -> USize
unsafe fn AtomicUSize::store_relaxed(p: MutPtr<AtomicUSize>, v: USize) -> Unit
unsafe fn AtomicUSize::store_release(p: MutPtr<AtomicUSize>, v: USize) -> Unit
unsafe fn AtomicUSize::store_seq_cst(p: MutPtr<AtomicUSize>, v: USize) -> Unit
unsafe fn AtomicUSize::swap(p: MutPtr<AtomicUSize>, v: USize) -> USize
unsafe fn AtomicUSize::fetch_add(p: MutPtr<AtomicUSize>, delta: USize) -> USize
unsafe fn AtomicUSize::fetch_sub(p: MutPtr<AtomicUSize>, delta: USize) -> USize
unsafe fn AtomicUSize::fetch_and(p: MutPtr<AtomicUSize>, mask: USize) -> USize
unsafe fn AtomicUSize::fetch_or(p: MutPtr<AtomicUSize>, mask: USize) -> USize
unsafe fn AtomicUSize::fetch_xor(p: MutPtr<AtomicUSize>, mask: USize) -> USize
unsafe fn AtomicUSize::cas(p: MutPtr<AtomicUSize>, expected: USize, desired: USize) -> USize
fn AtomicBool::init(v: Bool) -> AtomicBool
unsafe fn AtomicBool::load_relaxed(p: Ptr<AtomicBool>) -> Bool
unsafe fn AtomicBool::load_acquire(p: Ptr<AtomicBool>) -> Bool
unsafe fn AtomicBool::load_seq_cst(p: Ptr<AtomicBool>) -> Bool
unsafe fn AtomicBool::store_relaxed(p: MutPtr<AtomicBool>, v: Bool) -> Unit
unsafe fn AtomicBool::store_release(p: MutPtr<AtomicBool>, v: Bool) -> Unit
unsafe fn AtomicBool::store_seq_cst(p: MutPtr<AtomicBool>, v: Bool) -> Unit
unsafe fn AtomicBool::swap_acq_rel(p: MutPtr<AtomicBool>, v: Bool) -> Bool
unsafe fn AtomicBool::swap_seq_cst(p: MutPtr<AtomicBool>, v: Bool) -> Bool
unsafe fn AtomicBool::cas_acq_rel(p: MutPtr<AtomicBool>, expected: Bool, desired: Bool) -> Bool
unsafe fn AtomicBool::cas_seq_cst(p: MutPtr<AtomicBool>, expected: Bool, desired: Bool) -> Bool
fn SpinLock::init() -> SpinLock
unsafe fn SpinLock::is_locked(lock: Ptr<SpinLock>) -> Bool
unsafe fn SpinLock::try_lock(lock: MutPtr<SpinLock>) -> Bool
unsafe fn SpinLock::lock(lock: MutPtr<SpinLock>) -> Unit
unsafe fn SpinLock::unlock(lock: MutPtr<SpinLock>) -> Unit
fn Once::init() -> Once
unsafe fn Once::is_done(o: Ptr<Once>) -> Bool
unsafe fn Once::begin(o: MutPtr<Once>) -> Bool
unsafe fn Once::complete(o: MutPtr<Once>) -> Unit
fn RwSpinLock::init() -> RwSpinLock
unsafe fn RwSpinLock::reader_count(lock: Ptr<RwSpinLock>) -> U32
unsafe fn RwSpinLock::is_write_locked(lock: Ptr<RwSpinLock>) -> Bool
unsafe fn RwSpinLock::try_read_lock(lock: MutPtr<RwSpinLock>) -> Bool
unsafe fn RwSpinLock::read_lock(lock: MutPtr<RwSpinLock>) -> Unit
unsafe fn RwSpinLock::read_unlock(lock: MutPtr<RwSpinLock>) -> Unit
unsafe fn RwSpinLock::try_write_lock(lock: MutPtr<RwSpinLock>) -> Bool
unsafe fn RwSpinLock::write_lock(lock: MutPtr<RwSpinLock>) -> Unit
unsafe fn RwSpinLock::write_unlock(lock: MutPtr<RwSpinLock>) -> Unit
fn WaitGroup::init() -> WaitGroup
unsafe fn WaitGroup::add(wg: MutPtr<WaitGroup>, delta: U32) -> Unit
unsafe fn WaitGroup::done(wg: MutPtr<WaitGroup>) -> Unit
unsafe fn WaitGroup::count(wg: Ptr<WaitGroup>) -> U32
unsafe fn WaitGroup::wait(wg: Ptr<WaitGroup>) -> Unit
fn SpscRing::init<t>(buf: MutPtr<t>, capacity_pow2: U32) -> SpscRing<t>
unsafe fn SpscRing::capacity<t>(r: Ptr<SpscRing<t>>) -> U32
unsafe fn SpscRing::len<t>(r: Ptr<SpscRing<t>>) -> U32
unsafe fn SpscRing::is_empty<t>(r: Ptr<SpscRing<t>>) -> Bool
unsafe fn SpscRing::is_full<t>(r: Ptr<SpscRing<t>>) -> Bool
unsafe fn SpscRing::try_push<t>(r: MutPtr<SpscRing<t>>, val: t) -> Bool
unsafe fn SpscRing::try_pop<t>(r: MutPtr<SpscRing<t>>) -> Option<t>`],
    ['ptr', "Typed raw pointers", `
type Ptr<t>
type MutPtr<t>
type NonNull<t>
fn ptr_null<t>() -> Ptr<t>
fn mut_ptr_null<t>() -> MutPtr<t>
fn ptr_from_addr<t>(addr: USize) -> Ptr<t>
fn mut_ptr_from_addr<t>(addr: USize) -> MutPtr<t>
fn ptr_addr<t>(p: Ptr<t>) -> USize
fn mut_ptr_addr<t>(p: MutPtr<t>) -> USize
fn ptr_is_null<t>(p: Ptr<t>) -> Bool
fn mut_ptr_is_null<t>(p: MutPtr<t>) -> Bool
fn ptr_is_aligned<t>(p: Ptr<t>) -> Bool
fn mut_ptr_is_aligned<t>(p: MutPtr<t>) -> Bool
fn ptr_cast<a, b>(p: Ptr<a>) -> Ptr<b>
fn mut_ptr_cast<a, b>(p: MutPtr<a>) -> MutPtr<b>
fn mut_ptr_as_const<t>(p: MutPtr<t>) -> Ptr<t>
unsafe fn ptr_as_mut<t>(p: Ptr<t>) -> MutPtr<t>
fn ptr_eq<t>(a: Ptr<t>, b: Ptr<t>) -> Bool
fn mut_ptr_eq<t>(a: MutPtr<t>, b: MutPtr<t>) -> Bool
unsafe fn ptr_add<t>(p: Ptr<t>, count: USize) -> Ptr<t>
unsafe fn mut_ptr_add<t>(p: MutPtr<t>, count: USize) -> MutPtr<t>
unsafe fn ptr_sub<t>(p: Ptr<t>, count: USize) -> Ptr<t>
unsafe fn mut_ptr_sub<t>(p: MutPtr<t>, count: USize) -> MutPtr<t>
unsafe fn ptr_offset<t>(p: Ptr<t>, count: ISize) -> Ptr<t>
unsafe fn mut_ptr_offset<t>(p: MutPtr<t>, count: ISize) -> MutPtr<t>
unsafe fn ptr_byte_add<t>(p: Ptr<t>, bytes: USize) -> Ptr<t>
unsafe fn mut_ptr_byte_add<t>(p: MutPtr<t>, bytes: USize) -> MutPtr<t>
unsafe fn ptr_byte_offset<t>(p: Ptr<t>, bytes: ISize) -> Ptr<t>
unsafe fn mut_ptr_byte_offset<t>(p: MutPtr<t>, bytes: ISize) -> MutPtr<t>
unsafe fn ptr_diff<t>(a: Ptr<t>, b: Ptr<t>) -> ISize
unsafe fn ptr_read<t>(p: Ptr<t>) -> t
unsafe fn ptr_read_unaligned<t>(p: Ptr<t>) -> t
unsafe fn ptr_read_volatile<t>(p: Ptr<t>) -> t
unsafe fn mut_ptr_read<t>(p: MutPtr<t>) -> t
unsafe fn mut_ptr_read_unaligned<t>(p: MutPtr<t>) -> t
unsafe fn mut_ptr_read_volatile<t>(p: MutPtr<t>) -> t
unsafe fn mut_ptr_write<t>(p: MutPtr<t>, value: t) -> Unit
unsafe fn mut_ptr_write_unaligned<t>(p: MutPtr<t>, value: t) -> Unit
unsafe fn mut_ptr_write_volatile<t>(p: MutPtr<t>, value: t) -> Unit
unsafe fn ptr_copy_nonoverlapping<t>(dst: MutPtr<t>, src: Ptr<t>, count: USize) -> Unit
unsafe fn ptr_copy<t>(dst: MutPtr<t>, src: Ptr<t>, count: USize) -> Unit
unsafe fn ptr_write_bytes<t>(dst: MutPtr<t>, byte: U8, count: USize) -> Unit
fn non_null_from_addr<t>(addr: USize) -> Option<NonNull<t>>
fn non_null_new<t>(p: MutPtr<t>) -> Option<NonNull<t>>
unsafe fn non_null_new_unchecked<t>(p: MutPtr<t>) -> NonNull<t>
fn non_null_addr<t>(nn: NonNull<t>) -> USize
fn non_null_as_ptr<t>(nn: NonNull<t>) -> Ptr<t>
fn non_null_as_mut_ptr<t>(nn: NonNull<t>) -> MutPtr<t>
fn non_null_cast<a, b>(nn: NonNull<a>) -> NonNull<b>
fn non_null_eq<t>(a: NonNull<t>, b: NonNull<t>) -> Bool
unsafe fn non_null_read<t>(nn: NonNull<t>) -> t
unsafe fn non_null_write<t>(nn: NonNull<t>, value: t) -> Unit
fn Ptr::null_ptr<t>() -> Ptr<t>
fn Ptr::from_addr<t>(addr: USize) -> Ptr<t>
fn Ptr::addr<t>(p: Ptr<t>) -> USize
fn Ptr::is_null<t>(p: Ptr<t>) -> Bool
fn Ptr::is_aligned<t>(p: Ptr<t>) -> Bool
fn Ptr::cast<a, b>(p: Ptr<a>) -> Ptr<b>
unsafe fn Ptr::as_mut<t>(p: Ptr<t>) -> MutPtr<t>
fn Ptr::eq<t>(a: Ptr<t>, b: Ptr<t>) -> Bool
unsafe fn Ptr::add<t>(p: Ptr<t>, count: USize) -> Ptr<t>
unsafe fn Ptr::sub<t>(p: Ptr<t>, count: USize) -> Ptr<t>
unsafe fn Ptr::offset<t>(p: Ptr<t>, count: ISize) -> Ptr<t>
unsafe fn Ptr::byte_add<t>(p: Ptr<t>, bytes: USize) -> Ptr<t>
unsafe fn Ptr::byte_offset<t>(p: Ptr<t>, bytes: ISize) -> Ptr<t>
unsafe fn Ptr::diff<t>(a: Ptr<t>, b: Ptr<t>) -> ISize
unsafe fn Ptr::read<t>(p: Ptr<t>) -> t
unsafe fn Ptr::read_unaligned<t>(p: Ptr<t>) -> t
unsafe fn Ptr::read_volatile<t>(p: Ptr<t>) -> t
fn MutPtr::null_ptr<t>() -> MutPtr<t>
fn MutPtr::from_addr<t>(addr: USize) -> MutPtr<t>
fn MutPtr::addr<t>(p: MutPtr<t>) -> USize
fn MutPtr::is_null<t>(p: MutPtr<t>) -> Bool
fn MutPtr::is_aligned<t>(p: MutPtr<t>) -> Bool
fn MutPtr::cast<a, b>(p: MutPtr<a>) -> MutPtr<b>
fn MutPtr::as_const<t>(p: MutPtr<t>) -> Ptr<t>
fn MutPtr::eq<t>(a: MutPtr<t>, b: MutPtr<t>) -> Bool
unsafe fn MutPtr::add<t>(p: MutPtr<t>, count: USize) -> MutPtr<t>
unsafe fn MutPtr::sub<t>(p: MutPtr<t>, count: USize) -> MutPtr<t>
unsafe fn MutPtr::offset<t>(p: MutPtr<t>, count: ISize) -> MutPtr<t>
unsafe fn MutPtr::byte_add<t>(p: MutPtr<t>, bytes: USize) -> MutPtr<t>
unsafe fn MutPtr::byte_offset<t>(p: MutPtr<t>, bytes: ISize) -> MutPtr<t>
unsafe fn MutPtr::read<t>(p: MutPtr<t>) -> t
unsafe fn MutPtr::read_unaligned<t>(p: MutPtr<t>) -> t
unsafe fn MutPtr::read_volatile<t>(p: MutPtr<t>) -> t
unsafe fn MutPtr::write<t>(p: MutPtr<t>, value: t) -> Unit
unsafe fn MutPtr::write_unaligned<t>(p: MutPtr<t>, value: t) -> Unit
unsafe fn MutPtr::write_volatile<t>(p: MutPtr<t>, value: t) -> Unit
unsafe fn MutPtr::copy_nonoverlapping<t>(dst: MutPtr<t>, src: Ptr<t>, count: USize) -> Unit
unsafe fn MutPtr::copy<t>(dst: MutPtr<t>, src: Ptr<t>, count: USize) -> Unit
unsafe fn MutPtr::write_bytes<t>(dst: MutPtr<t>, byte: U8, count: USize) -> Unit
fn NonNull::from_addr<t>(addr: USize) -> Option<NonNull<t>>
fn NonNull::new<t>(p: MutPtr<t>) -> Option<NonNull<t>>
unsafe fn NonNull::new_unchecked<t>(p: MutPtr<t>) -> NonNull<t>
fn NonNull::addr<t>(nn: NonNull<t>) -> USize
fn NonNull::as_ptr<t>(nn: NonNull<t>) -> Ptr<t>
fn NonNull::as_mut_ptr<t>(nn: NonNull<t>) -> MutPtr<t>
fn NonNull::cast<a, b>(nn: NonNull<a>) -> NonNull<b>
fn NonNull::eq<t>(a: NonNull<t>, b: NonNull<t>) -> Bool
unsafe fn NonNull::read<t>(nn: NonNull<t>) -> t
unsafe fn NonNull::write<t>(nn: NonNull<t>, value: t) -> Unit`],
    ['slice', "Views into raw memory", `
struct Slice<t>
struct MutSlice<t>
fn slice_empty<t>() -> Slice<t>
fn mut_slice_empty<t>() -> MutSlice<t>
unsafe fn slice_from_raw_parts<t>(ptr: Ptr<t>, len: USize) -> Slice<t>
unsafe fn mut_slice_from_raw_parts<t>(ptr: MutPtr<t>, len: USize) -> MutSlice<t>
fn slice_len<t>(s: Slice<t>) -> USize
fn slice_is_empty<t>(s: Slice<t>) -> Bool
fn slice_as_ptr<t>(s: Slice<t>) -> Ptr<t>
fn mut_slice_len<t>(s: MutSlice<t>) -> USize
fn mut_slice_is_empty<t>(s: MutSlice<t>) -> Bool
fn mut_slice_as_ptr<t>(s: MutSlice<t>) -> MutPtr<t>
fn mut_slice_as_const<t>(s: MutSlice<t>) -> Slice<t>
fn slice_get<t>(s: Slice<t>, idx: USize) -> Option<t>
fn slice_at<t>(s: Slice<t>, idx: USize) -> t
unsafe fn slice_get_unchecked<t>(s: Slice<t>, idx: USize) -> t
fn mut_slice_get<t>(s: MutSlice<t>, idx: USize) -> Option<t>
fn mut_slice_at<t>(s: MutSlice<t>, idx: USize) -> t
fn mut_slice_set<t>(s: MutSlice<t>, idx: USize, value: t) -> Unit
unsafe fn mut_slice_set_unchecked<t>(s: MutSlice<t>, idx: USize, value: t) -> Unit
fn slice_subrange<t>(s: Slice<t>, start: USize, end: USize) -> Slice<t>
fn mut_slice_subrange<t>(s: MutSlice<t>, start: USize, end: USize) -> MutSlice<t>
fn mut_slice_fill_bytes(s: MutSlice<U8>, byte: U8) -> Unit
fn mut_slice_fill<t>(s: MutSlice<t>, value: t) -> Unit
fn mut_slice_copy_from<t>(dst: MutSlice<t>, src: Slice<t>) -> Unit
fn Slice::empty<t>() -> Slice<t>
unsafe fn Slice::from_raw_parts<t>(ptr: Ptr<t>, len: USize) -> Slice<t>
fn Slice::len<t>(s: Slice<t>) -> USize
fn Slice::is_empty<t>(s: Slice<t>) -> Bool
fn Slice::as_ptr<t>(s: Slice<t>) -> Ptr<t>
fn Slice::get<t>(s: Slice<t>, idx: USize) -> Option<t>
fn Slice::at<t>(s: Slice<t>, idx: USize) -> t
unsafe fn Slice::get_unchecked<t>(s: Slice<t>, idx: USize) -> t
fn Slice::subrange<t>(s: Slice<t>, start: USize, end: USize) -> Slice<t>
fn MutSlice::empty<t>() -> MutSlice<t>
unsafe fn MutSlice::from_raw_parts<t>(ptr: MutPtr<t>, len: USize) -> MutSlice<t>
fn MutSlice::len<t>(s: MutSlice<t>) -> USize
fn MutSlice::is_empty<t>(s: MutSlice<t>) -> Bool
fn MutSlice::as_ptr<t>(s: MutSlice<t>) -> MutPtr<t>
fn MutSlice::as_const<t>(s: MutSlice<t>) -> Slice<t>
fn MutSlice::get<t>(s: MutSlice<t>, idx: USize) -> Option<t>
fn MutSlice::at<t>(s: MutSlice<t>, idx: USize) -> t
fn MutSlice::set<t>(s: MutSlice<t>, idx: USize, value: t) -> Unit
unsafe fn MutSlice::set_unchecked<t>(s: MutSlice<t>, idx: USize, value: t) -> Unit
fn MutSlice::subrange<t>(s: MutSlice<t>, start: USize, end: USize) -> MutSlice<t>
fn MutSlice::fill_bytes(s: MutSlice<U8>, byte: U8) -> Unit
fn MutSlice::fill<t>(s: MutSlice<t>, value: t) -> Unit
fn MutSlice::copy_from<t>(dst: MutSlice<t>, src: Slice<t>) -> Unit`],
    ['addr', "Address types for kernels", `
type PhysAddr
type VirtAddr
type PageAddr
type FrameId
type DmaAddr
type UserPtr<t>
type MmioPtr<t>
type PerCpuPtr<t>
type Handle<t>
fn phys_addr_new(raw: U64) -> PhysAddr
fn phys_addr_raw(a: PhysAddr) -> U64
fn phys_addr_is_page_aligned(a: PhysAddr) -> Bool
fn phys_addr_align_down(a: PhysAddr) -> PageAddr
fn phys_addr_align_up(a: PhysAddr) -> Option<PageAddr>
fn phys_addr_add(a: PhysAddr, bytes: U64) -> PhysAddr
fn phys_addr_page_offset(a: PhysAddr) -> U64
fn page_addr_from_phys(a: PhysAddr) -> Option<PageAddr>
fn page_addr_raw(p: PageAddr) -> U64
fn page_addr_to_phys(p: PageAddr) -> PhysAddr
fn page_addr_to_frame(p: PageAddr) -> FrameId
fn frame_id_new(index: U64) -> FrameId
fn frame_id_raw(f: FrameId) -> U64
fn frame_id_to_page(f: FrameId) -> PageAddr
fn frame_id_to_phys(f: FrameId) -> PhysAddr
fn virt_addr_new(raw: USize) -> VirtAddr
fn virt_addr_raw(v: VirtAddr) -> USize
fn virt_addr_is_page_aligned(v: VirtAddr) -> Bool
fn virt_addr_align_down(v: VirtAddr) -> VirtAddr
fn virt_addr_add(v: VirtAddr, bytes: USize) -> VirtAddr
unsafe fn virt_addr_as_ptr<t>(v: VirtAddr) -> Ptr<t>
unsafe fn virt_addr_as_mut_ptr<t>(v: VirtAddr) -> MutPtr<t>
fn virt_addr_from_ptr<t>(p: Ptr<t>) -> VirtAddr
fn dma_addr_new(raw: U64) -> DmaAddr
fn dma_addr_raw(d: DmaAddr) -> U64
fn dma_addr_add(d: DmaAddr, bytes: U64) -> DmaAddr
fn user_ptr_new<t>(raw: USize) -> UserPtr<t>
fn user_ptr_addr<t>(u: UserPtr<t>) -> USize
fn user_ptr_is_null<t>(u: UserPtr<t>) -> Bool
fn user_ptr_in_low_half<t>(u: UserPtr<t>, limit: USize) -> Bool
unsafe fn mmio_ptr_new<t>(addr: USize) -> MmioPtr<t>
fn mmio_ptr_addr<t>(m: MmioPtr<t>) -> USize
unsafe fn mmio_read<t>(m: MmioPtr<t>) -> t
unsafe fn mmio_write<t>(m: MmioPtr<t>, value: t) -> Unit
unsafe fn per_cpu_ptr_new<t>(offset: USize) -> PerCpuPtr<t>
fn per_cpu_ptr_offset<t>(p: PerCpuPtr<t>) -> USize
fn handle_new<t>(id: U32) -> Handle<t>
fn handle_raw<t>(h: Handle<t>) -> U32
fn handle_eq<t>(a: Handle<t>, b: Handle<t>) -> Bool
fn PhysAddr::new(raw: U64) -> PhysAddr
fn PhysAddr::raw(a: PhysAddr) -> U64
fn PhysAddr::is_page_aligned(a: PhysAddr) -> Bool
fn PhysAddr::align_down(a: PhysAddr) -> PageAddr
fn PhysAddr::align_up(a: PhysAddr) -> Option<PageAddr>
fn PhysAddr::add(a: PhysAddr, bytes: U64) -> PhysAddr
fn PhysAddr::page_offset(a: PhysAddr) -> U64
fn PageAddr::from_phys(a: PhysAddr) -> Option<PageAddr>
fn PageAddr::raw(p: PageAddr) -> U64
fn PageAddr::to_phys(p: PageAddr) -> PhysAddr
fn PageAddr::to_frame(p: PageAddr) -> FrameId
fn FrameId::new(index: U64) -> FrameId
fn FrameId::raw(f: FrameId) -> U64
fn FrameId::to_page(f: FrameId) -> PageAddr
fn FrameId::to_phys(f: FrameId) -> PhysAddr
fn VirtAddr::new(raw: USize) -> VirtAddr
fn VirtAddr::raw(v: VirtAddr) -> USize
fn VirtAddr::is_page_aligned(v: VirtAddr) -> Bool
fn VirtAddr::align_down(v: VirtAddr) -> VirtAddr
fn VirtAddr::add(v: VirtAddr, bytes: USize) -> VirtAddr
unsafe fn VirtAddr::as_ptr<t>(v: VirtAddr) -> Ptr<t>
unsafe fn VirtAddr::as_mut_ptr<t>(v: VirtAddr) -> MutPtr<t>
fn VirtAddr::from_ptr<t>(p: Ptr<t>) -> VirtAddr
fn DmaAddr::new(raw: U64) -> DmaAddr
fn DmaAddr::raw(d: DmaAddr) -> U64
fn DmaAddr::add(d: DmaAddr, bytes: U64) -> DmaAddr
fn UserPtr::new<t>(raw: USize) -> UserPtr<t>
fn UserPtr::addr<t>(u: UserPtr<t>) -> USize
fn UserPtr::is_null<t>(u: UserPtr<t>) -> Bool
fn UserPtr::in_low_half<t>(u: UserPtr<t>, limit: USize) -> Bool
unsafe fn MmioPtr::new<t>(addr: USize) -> MmioPtr<t>
fn MmioPtr::addr<t>(m: MmioPtr<t>) -> USize
unsafe fn MmioPtr::read<t>(m: MmioPtr<t>) -> t
unsafe fn MmioPtr::write<t>(m: MmioPtr<t>, value: t) -> Unit
unsafe fn PerCpuPtr::new<t>(offset: USize) -> PerCpuPtr<t>
fn PerCpuPtr::offset<t>(p: PerCpuPtr<t>) -> USize
fn Handle::new<t>(id: U32) -> Handle<t>
fn Handle::raw<t>(h: Handle<t>) -> U32
fn Handle::eq<t>(a: Handle<t>, b: Handle<t>) -> Bool`],
  ]],
];
