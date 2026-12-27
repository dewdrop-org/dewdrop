-- Lean 4 `Init.Data.Char` — ASCII/Unicode character classification & bounds.

def Init.Char.isAsciiDigitU32 (c : UInt32) : Bool :=
  c >= 48 && c <= 57

def Init.Char.isAsciiUpperU32 (c : UInt32) : Bool :=
  c >= 65 && c <= 90

def Init.Char.isAsciiLowerU32 (c : UInt32) : Bool :=
  c >= 97 && c <= 122

theorem Init.Char.digit_upper_disjoint (c : UInt32) :
    !(Init.Char.isAsciiDigitU32 c && Init.Char.isAsciiUpperU32 c) := by
  unfold Init.Char.isAsciiDigitU32
  unfold Init.Char.isAsciiUpperU32
  omega

theorem Init.Char.upper_lower_disjoint (c : UInt32) :
    !(Init.Char.isAsciiUpperU32 c && Init.Char.isAsciiLowerU32 c) := by
  unfold Init.Char.isAsciiUpperU32
  unfold Init.Char.isAsciiLowerU32
  omega
