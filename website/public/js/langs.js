// The six languages, each as the caller (main) and the one being called (lib).

const LANGS = [
  {
    name: 'Rust', ext: 'rs',
    main: 'fn main() {\n    println!("{}", area(6, 7));\n}',
    lib: '#[no_mangle]\npub extern "C" fn area(w: i64, h: i64) -> i64 {\n    w * h\n}',
  },
  {
    name: 'Zig', ext: 'zig',
    main: 'extern "c" fn area(w: i64, h: i64) i64;\n\npub fn main() u8 {\n    return @intCast(area(6, 7));\n}',
    lib: 'export fn area(w: i64, h: i64) i64 {\n    return w * h;\n}',
  },
  {
    name: 'C', ext: 'c',
    main: 'int main(void) {\n    return area(6, 7);\n}',
    lib: 'long long area(long long w, long long h) {\n    return w * h;\n}',
  },
  {
    name: 'Lean', ext: 'lean',
    main: 'def main : UInt32 :=\n  if area 6 7 == 42 then 42 else 1',
    lib: 'def area (w h : Int64) : Int64 :=\n  w * h',
  },
  {
    name: 'K1', ext: 'k1',
    main: 'fn main(): i32 {\n  area(6, 7).as[i32]()\n}',
    lib: '@export("area")\nfn area(w: i64, h: i64): i64 {\n  w * h\n}',
  },
  {
    name: 'Dew', ext: 'dew',
    main: 'pub fn main() -> I32 {\n    if area(6i64, 7i64) == 42i64 { return 42i32; }\n    1i32\n}',
    lib: 'pub fn area(w: I64, h: I64) -> I64 {\n    w * h\n}',
  },
];

// What one side can change to while the other stays put.
const choices = (picked, side) => LANGS.map((_, n) => n).filter((n) => n !== picked.main && n !== picked.lib);

const after = (picked, side) => {
  const open = choices(picked, side);
  return open.find((n) => n > picked[side]) ?? open[0];
};
