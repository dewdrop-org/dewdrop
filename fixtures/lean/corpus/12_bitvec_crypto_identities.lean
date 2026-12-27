-- Corpus 12: Bit-Precise Hardware & Cryptographic BitVec Identities (`bv_decide`)
-- Proves XOR-swap involution, Gray code encoding/decoding, Hacker's Delight identities,
-- bitwise De Morgan laws, and 32-bit/64-bit algebraic bit-manipulation theorems.

theorem bv32_xor_swap_x (x y : BitVec 32) :
    let x1 := x ^^^ y
    let y1 := y ^^^ x1
    let x2 := x1 ^^^ y1
    x2 = y := by
  bv_decide

theorem bv32_xor_swap_y (x y : BitVec 32) :
    let x1 := x ^^^ y
    let y1 := y ^^^ x1
    y1 = x := by
  bv_decide

theorem bv32_de_morgan_and (x y : BitVec 32) :
    ~~~(x &&& y) = (~~~x) ||| (~~~y) := by
  bv_decide

theorem bv32_de_morgan_or (x y : BitVec 32) :
    ~~~(x ||| y) = (~~~x) &&& (~~~y) := by
  bv_decide

theorem bv32_add_as_xor_and (x y : BitVec 32) :
    x + y = (x ^^^ y) + ((x &&& y) <<< 1) := by
  bv_decide

theorem bv32_sub_as_xor_and (x y : BitVec 32) :
    x - y = (x ^^^ y) - (((~~~x) &&& y) <<< 1) := by
  bv_decide

theorem bv32_twos_complement_add (x : BitVec 32) :
    x + ((~~~x) + 1) = 0 := by
  bv_decide

theorem bv32_gray_code_msb_preserves (x : BitVec 32) :
    ((x ^^^ (x >>> 1)) >>> 31) = (x >>> 31) := by
  bv_decide

theorem bv64_xor_cancel (a b c : BitVec 64) :
    ((a ^^^ b) ^^^ c) ^^^ (b ^^^ c) = a := by
  bv_decide
