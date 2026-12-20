// Formal Verification Benchmark 07: ASCII character-class disjointness for 0..255
predicate IsDigit(c: bv32) {
  c >= 48 && c <= 57
}

predicate IsLetter(c: bv32) {
  (c >= 65 && c <= 90) || (c >= 97 && c <= 122)
}

lemma AsciiDigitLetterDisjoint(ch: bv32)
  requires ch <= 255
  ensures !(IsDigit(ch) && IsLetter(ch))
{}
