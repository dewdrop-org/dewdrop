-- Wave 2 E2E fixture: standalone `.lean` executable entry point.
-- `dew run fixtures/lean/entry_main.lean` and
-- `dew build -o <out> fixtures/lean/entry_main.lean` execute natively and exit 42.

def add_scaled (x y : UInt32) : UInt32 :=
  x * 3 + y

def clamp_sub_u32 (a b : UInt32) : UInt32 :=
  if a >= b then a - b else 0

theorem add_scaled_linear (x y : Nat) : x * 3 + y = x + x + x + y := by
  omega

theorem xor_roundtrip_u32 (v k : UInt32) : (v ^^^ k) ^^^ k = v := by
  bv_decide

theorem diff_squares_check (a b : Int) : (a + b) * (a - b) = a * a - b * b := by
  ring

def main : UInt32 :=
  let base := add_scaled 12 10
  let adjusted := clamp_sub_u32 base 4
  adjusted
