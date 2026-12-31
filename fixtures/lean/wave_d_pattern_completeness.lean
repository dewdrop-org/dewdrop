-- Wave D Positive E2E Regression Fixture: Lean 4 Pattern Matching Completeness
-- Exercises:
--   1. Wildcard rest `..` in constructor, tuple, and anonymous constructor patterns
--   2. Or-patterns (binding-free `OP_I32_OR` and binding per-alternative branches + exhaustiveness)
--   3. String literal patterns (empty, short <= 16B, long > 16B, near-miss, constant-fold)
--   4. Full List/Array patterns (`[]`, `[a, b]`, `x :: xs`, `x :: y :: rest`, `#[...]`, nested `| .fin [] =>`)
--   5. `match h : e with` discriminant equality binders (single and multi-scrutinee)
--   6. Struct named-field patterns (`{ x := a, y := b }`, punning `{ x, y }`, `{ x, .. }`, nested)

-- === 1. Wildcard rest `..` ===

inductive StreamEvent where
  | opened (sid : UInt32) (port : UInt32) (flags : UInt32)
  | closed (sid : UInt32) (code : UInt32)
  | ping (seq : UInt32) (ts : UInt32)
  | empty

def eventTagScore (ev : StreamEvent) : UInt32 :=
  match ev with
  | .opened sid .. => sid + 100
  | .closed sid .. => sid + 200
  | .ping .. => 999
  | .empty => 0

def eventParenRest (ev : StreamEvent) : UInt32 :=
  match ev with
  | StreamEvent.opened(sid, ..) => sid
  | StreamEvent.closed(sid, ..) => sid + 1
  | _ => 0

structure Triple where
  a : UInt32
  b : UInt32
  c : UInt32

def tripleFirstAnon (t : Triple) : UInt32 :=
  match t with
  | ⟨x, ..⟩ => x

def pairFirstRest (p : UInt32 × UInt32) : UInt32 :=
  match p with
  | (x, ..) => x

-- === 2. Or-patterns (binding-free & binding, plus exhaustiveness) ===

inductive Color where
  | red
  | green
  | blue

def isWarmOrBlue (c : Color) : UInt32 :=
  match c with
  | .red | .blue => 1
  | .green => 2

def multiLineOr (c : Color) : UInt32 :=
  match c with
  | .red
  | .green => 10
  | .blue => 20

def classifySmall (n : UInt32) : UInt32 :=
  match n with
  | 0 | 1 | 2 => 10
  | 3 | 4 => 20
  | _ => 30

def eventSidOr (ev : StreamEvent) : UInt32 :=
  match ev with
  | .opened a .. | .closed a .. => a
  | .ping .. | .empty => 0

inductive TwoPay where
  | left (a : UInt32) (extra : UInt32)
  | right (a : UInt32)

def twoPayExtract (x : TwoPay) : UInt32 :=
  match x with
  | .left a .. | .right a => a

def eqOrMulti : UInt32 → UInt32 → UInt32
  | 0, 0 | 1, 1 => 11
  | _, _ => 22

def parenOrTuple (n : UInt32) (flag : Bool) : UInt32 :=
  match n, flag with
  | (0 | 1), true => 77
  | _, _ => 88

-- === 3. String literal patterns ===

def routeAction (cmd : String) : UInt32 :=
  match cmd with
  | "" => 1
  | "confirm_email" => 2
  | "reset_pw" | "verify_phone" => 3
  | "https://example.org/provenstream/v1/confirm_email" => 4
  | _ => 9

theorem wave_d_str_const_match :
    (match "confirm_email" with | "confirm_email" => (1 : Nat) | _ => 0) = 1 := by
  omega

-- === 4. Full List/Array patterns (runtime + nested + proof MathSeq) ===

def listClassify (xs : List UInt32) : UInt32 :=
  match xs with
  | [] => 0
  | [a] => a + 10
  | [0, b] => b + 200
  | [a, b] => a + b
  | x :: y :: _ => x * 10 + y

def listSum : List UInt32 → UInt32
  | [] => 0
  | x :: rest => x + listSum rest

def arrMatch (xs : Array UInt32) : UInt32 :=
  match xs with
  | #[] => 0
  | #[a, b] => a + b
  | x :: _ => x

inductive ListBox where
  | empty
  | fin (xs : Array UInt32)
  | node (k : UInt32) (xs : Array UInt32)

def boxScore (b : ListBox) : UInt32 :=
  match b with
  | .empty => 1
  | .fin [] => 2
  | .fin [a, b] => a + b
  | .fin (x :: rest) => x + listSum rest + 100
  | .node k [a, b] => k + a * b
  | .node k _ => k

theorem wave_d_mathseq_exhaustive (xs : List Nat) :
    (match xs with | [] => (1 : Nat) | _ :: _ => 1) = 1 := by
  omega

theorem wave_d_mathseq_fixed (a b : Nat) :
    (match (a :: b :: List.nil) with | [x, y] => x + y | _ => 0) = a + b := by
  simp

-- === 5. `match h : e with` discriminant equality binder ===

def matchWithHyp (n : UInt32) : UInt32 :=
  match h : n with
  | 0 => if h then 10 else 99
  | k + 1 => k + 1

def matchMultiHyp (a b : UInt32) : UInt32 :=
  match h1 : a, h2 : b with
  | 0, 0 => if h1 && h2 then 5 else 0
  | x, y => x + y

theorem wave_d_match_hyp_proof (n : Nat) :
    (match h : n with | 0 => if h then (1 : Nat) else 0 | _ + 1 => 1) = 1 := by
  cases n
  · omega
  · omega

-- === 6. Struct named-field patterns ===

structure Point where
  x : UInt32
  y : UInt32

def pointExplicit (p : Point) : UInt32 :=
  match p with
  | { y := b, x := a } => a * 10 + b

def pointPun (p : Point) : UInt32 :=
  match p with
  | { x, y } => x + y

def pointRest (p : Point) : UInt32 :=
  match p with
  | { x, .. } => x

def pointRefutable (p : Point) : UInt32 :=
  match p with
  | { x := 0, y } => y + 100
  | { x, y } => x + y

inductive WrappedPoint where
  | none
  | some (p : Point)

def wrappedPointScore (w : WrappedPoint) : UInt32 :=
  match w with
  | .none => 0
  | .some { x := a, y } => a * 2 + y

-- === Runtime end-to-end verification ===

def main : IO UInt32 := do
  -- 1. Wildcard rest `..`
  if eventTagScore (StreamEvent.opened 7 80 1) != 107 then return 1
  if eventTagScore (StreamEvent.closed 9 404) != 209 then return 2
  if eventTagScore (StreamEvent.ping 1 2) != 999 then return 3
  if eventTagScore StreamEvent.empty != 0 then return 4
  if eventParenRest (StreamEvent.opened 12 80 0) != 12 then return 5
  if eventParenRest (StreamEvent.closed 12 0) != 13 then return 6
  if tripleFirstAnon (Triple.mk 42 1 2) != 42 then return 7
  if pairFirstRest (55, 66) != 55 then return 8

  -- 2. Or-patterns
  if isWarmOrBlue Color.red != 1 then return 10
  if isWarmOrBlue Color.blue != 1 then return 11
  if isWarmOrBlue Color.green != 2 then return 12
  if multiLineOr Color.red != 10 then return 13
  if multiLineOr Color.green != 10 then return 14
  if multiLineOr Color.blue != 20 then return 15
  if classifySmall 0 != 10 then return 16
  if classifySmall 2 != 10 then return 17
  if classifySmall 4 != 20 then return 18
  if classifySmall 9 != 30 then return 19
  if eventSidOr (StreamEvent.opened 31 80 1) != 31 then return 20
  if eventSidOr (StreamEvent.closed 41 0) != 41 then return 21
  if eventSidOr (StreamEvent.ping 1 2) != 0 then return 22
  if eventSidOr StreamEvent.empty != 0 then return 23
  if twoPayExtract (TwoPay.left 51 999) != 51 then return 24
  if twoPayExtract (TwoPay.right 61) != 61 then return 25
  if eqOrMulti 0 0 != 11 then return 26
  if eqOrMulti 1 1 != 11 then return 27
  if eqOrMulti 0 1 != 22 then return 28
  if parenOrTuple 1 true != 77 then return 29
  if parenOrTuple 2 true != 88 then return 30

  -- 3. String literal patterns
  if routeAction "" != 1 then return 31
  if routeAction "confirm_email" != 2 then return 32
  if routeAction "confirm_emaiX" != 9 then return 33
  if routeAction "reset_pw" != 3 then return 34
  if routeAction "verify_phone" != 3 then return 35
  if routeAction "https://example.org/provenstream/v1/confirm_email" != 4 then return 36
  if routeAction "https://example.org/provenstream/v1/confirm_emaiX" != 9 then return 37
  if routeAction "other" != 9 then return 38

  -- 4. List/Array patterns & nested constructor payloads
  let l0 : List UInt32 := #[]
  let l1 : List UInt32 := #[5]
  let l2a : List UInt32 := #[0, 9]
  let l2b : List UInt32 := #[3, 4]
  let l3 : List UInt32 := #[2, 6, 8]
  if listClassify l0 != 0 then return 40
  if listClassify l1 != 15 then return 41
  if listClassify l2a != 209 then return 42
  if listClassify l2b != 7 then return 43
  if listClassify l3 != 26 then return 44
  if listSum l0 != 0 then return 45
  if listSum l3 != 16 then return 46
  let a0 : Array UInt32 := #[]
  let a2 : Array UInt32 := #[10, 20]
  let a3 : Array UInt32 := #[7, 8, 9]
  if arrMatch a0 != 0 then return 47
  if arrMatch a2 != 30 then return 48
  if arrMatch a3 != 7 then return 49
  if boxScore ListBox.empty != 1 then return 50
  if boxScore (ListBox.fin a0) != 2 then return 51
  if boxScore (ListBox.fin l2b) != 7 then return 52
  if boxScore (ListBox.fin l3) != 116 then return 53
  if boxScore (ListBox.node 5 l2b) != 17 then return 54
  if boxScore (ListBox.node 5 a0) != 5 then return 55

  -- 5. `match h : e with`
  if matchWithHyp 0 != 10 then return 60
  if matchWithHyp 5 != 5 then return 61
  if matchMultiHyp 0 0 != 5 then return 62
  if matchMultiHyp 3 4 != 7 then return 63

  -- 6. Struct named-field patterns
  let p1 := Point.mk 3 4
  let p0 := Point.mk 0 7
  if pointExplicit p1 != 34 then return 70
  if pointPun p1 != 7 then return 71
  if pointRest p1 != 3 then return 72
  if pointRefutable p0 != 107 then return 73
  if pointRefutable p1 != 7 then return 74
  if wrappedPointScore WrappedPoint.none != 0 then return 75
  if wrappedPointScore (WrappedPoint.some p1) != 10 then return 76

  return 0
