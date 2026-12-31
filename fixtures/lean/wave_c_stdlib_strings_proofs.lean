-- Wave C Positive Fixture 3: Stdlib dot-methods (String, Char, Nat/Int/UInt*, ByteArray),
-- real `s!"..."` interpolation, prelude functions, math bitwise, BigInt Nat literals,
-- bounded quantifiers, and term-mode `show`/`suffices`/`by`/`nomatch`.

-- Proof-mode bitwise on `Nat` (`TY_MATH_NAT`)
theorem math_shl_mask : (1 <<< 63) - 1 > 0 := by omega
theorem math_shr_val : (1024 >>> 3) = 128 := by omega
theorem math_band_val : (255 &&& 15) = 15 := by omega
theorem math_bor_val : (240 ||| 15) = 255 := by omega
theorem math_bxor_val : (255 ^^^ 15) = 240 := by omega

-- Arbitrary-precision Nat literals > U64_MAX (2^64 and secp256k1 256-bit prime)
theorem bigint_u64_eq : 18446744073709551616 = 18446744073709551616 := by rfl
theorem bigint_hex_prime_eq :
    0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F =
    0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F := by rfl

-- Bounded quantifiers (`∀ x < n, P`, `∀ x ≤ n, P`, `∀ x ∈ s, P`, `∃ x < n, P`)
theorem bquant_lt : true ∧ (∀ x < 10, x < 20) := by omega
theorem bquant_le : (∀ x ≤ 5, x + 1 ≤ 6) := by omega
theorem bquant_mem : (∀ x ∈ [1, 2, 3], x ≥ 0) := by omega
theorem bquant_exists : (∃ x < 5, x = 3) := by
  exists 3
  omega

-- Term-mode `show`, `suffices`, `by` in expression position, and unreachable `nomatch`
def testShowTerm (n : UInt64) : UInt64 :=
  show UInt64 from n + 1

theorem testSuffices (x : Nat) (h : x > 5) : x > 1 :=
  suffices h2 : x > 3 from by omega

def safeDiv (a b : Nat) (hb : b > 0) : Nat :=
  if h0 : b = 0 then
    nomatch h0
  else
    a / b

def checkInterp (name : String) (n : UInt64) (flag : Bool) : String :=
  s!"name={name},n={n},flag={flag}"

def main : IO UInt32 := do
  -- 1. Real `s!"..."` interpolation & dynamic `++` & comparisons
  let interp := checkInterp "dew" 42 true
  if interp != "name=dew,n=42,flag=true" then return 1
  let part1 := "hel"
  let part2 := "lo"
  let joined := part1 ++ part2
  if joined != "hello" then return 2
  if !("abc" < "abd") then return 3
  if !("abc" ≤ "abc") then return 4
  if !("z" > "a") then return 5
  if !("b" ≥ "b") then return 6

  -- 2. String dot-methods
  if joined.length != 5 then return 7
  if joined.utf8ByteSize != 5 then return 8
  if !"".isEmpty then return 9
  if joined.isEmpty then return 10
  if "AbC1".toLower != "abc1" then return 11
  if "AbC1".toUpper != "ABC1" then return 12
  if "  hi \t\n".trim != "hi" then return 13
  if "  ok  ".trimAscii != "ok" then return 14
  if !"foobar".startsWith "foo" then return 15
  if "foobar".startsWith "bar" then return 16
  if !"foobar".endsWith "bar" then return 17
  if "foobar".endsWith "foo" then return 18
  if "a-b-c".replace "-" ":" != "a:b:c" then return 19
  let parts := "x,y,z".splitOn ","
  if parts.length != 3 then return 20
  if parts[1]! != "y" then return 21
  if !"12345".all (·.isDigit) then return 22
  if "12a45".all (·.isDigit) then return 23
  if !"12a45".any (·.isAlpha) then return 24
  let clist := "AB".toList
  if clist.length != 2 then return 25
  if clist[0]!.toNat != 65 then return 26

  -- 3. Char dot-methods
  let ca := 'A'
  let cz := 'z'
  let c5 := '5'
  let csp := ' '
  if ca.val != 65 then return 27
  if !ca.isAlpha || !ca.isUpper || ca.isLower then return 28
  if !cz.isAlpha || !cz.isLower || cz.isUpper then return 29
  if !c5.isDigit || !c5.isAlphanum then return 30
  if !csp.isWhitespace || csp.isAlphanum then return 31

  -- 4. Nat / Int / UInt* dot-methods
  let n : Nat := 300
  if n.toUInt8 != 44 then return 32
  if n.toUInt16 != 300 then return 33
  if n.toUInt32 != 300 then return 34
  if n.toUInt64 != 300 then return 35
  let neg : Int := -17
  if neg.natAbs != 17 then return 36
  let pos : Int := 23
  if pos.toNat != 23 then return 37
  if (5 : Nat).toInt != 5 then return 38

  -- 5. ByteArray (`Array<U8>`) methods and `==` / `!=`
  let ba1 := "abcd".toUTF8
  let ba2 := "abcd".toUTF8
  let ba3 := "abce".toUTF8
  if ba1 != ba2 then return 39
  if ba1 == ba3 then return 40
  if ba1.size != 4 then return 41
  if ba1.get! 1 != 98 then return 42
  let sub := ba1.extract 1 3
  if sub.size != 2 then return 43
  if sub.get! 0 != 98 || sub.get! 1 != 99 then return 44
  let ba4 := ba1.push 101
  if ba4.size != 5 || ba4.get! 4 != 101 then return 45
  let bl := sub.toList
  if bl.length != 2 then return 46

  -- 6. Prelude functions: `decide`, `max`, `min`, `Nat.xor`/`land`/`lor`/`shiftLeft`/`shiftRight`
  if !decide (3 < 5) then return 47
  if decide (5 < 3) then return 48
  if max 3 9 != 9 then return 49
  if min 3 9 != 3 then return 50
  if Nat.xor 15 6 != 9 then return 51
  if Nat.land 15 6 != 6 then return 52
  if Nat.lor 8 3 != 11 then return 53
  if Nat.shiftLeft 1 4 != 16 then return 54
  if Nat.shiftRight 32 2 != 8 then return 55
  if testShowTerm 41 != 42 then return 56

  return 0
