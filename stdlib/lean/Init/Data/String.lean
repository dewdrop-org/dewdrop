-- Lean 4 `Init.Data.String` prelude module for Dewdrop.
-- UTF-8 byte-slice & string-index bounds helpers and arithmetic proofs.
-- Verified under `dew lean --prove-strict` with zero `sorry` or `assume`.

def Init.String.validRange (start stop len : Nat) : Bool :=
  start ≤ stop && stop ≤ len

def Init.String.sliceLen (start stop : Nat) : Nat :=
  stop - start

def Init.String.isAsciiByte (b : UInt8) : Bool :=
  b < 128

def Init.String.isUtf8ContByte (b : UInt8) : Bool :=
  b >= 128 && b < 192

theorem Init.String.sliceLen_le (start stop len : Nat) (h1 : start ≤ stop) (h2 : stop ≤ len) :
    stop - start ≤ len := by
  omega

theorem Init.String.sliceLen_add (a b c : Nat) (h1 : a ≤ b) (h2 : b ≤ c) :
    (b - a) + (c - b) = c - a := by
  omega

theorem Init.String.empty_slice (i : Nat) : i - i = 0 := by
  omega

theorem Init.String.concat_len_comm (a b : Nat) : a + b = b + a := by
  omega

theorem Init.String.concat_len_assoc (a b c : Nat) : (a + b) + c = a + (b + c) := by
  omega
