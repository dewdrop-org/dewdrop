-- Formal Verification Benchmark 07: Exhaustive 256-state ASCII character-class disjointness
def isDigit (c : UInt32) : Bool := c ≥ 48 && c ≤ 57
def isLetter (c : UInt32) : Bool := (c ≥ 65 && c ≤ 90) || (c ≥ 97 && c ≤ 122)

theorem ascii_digit_letter_disjoint :
    (List.range 256).all (fun n =>
      let c := UInt32.ofNat n
      !(isDigit c && isLetter c)) = true := by decide +kernel
