-- Corpus 30: 4-Level Recursive SLG Typeclass Synthesis, Superclasses, Coercions & Native Execution

class CorpEq (α : Type) where
  ceq : α → α → Bool

instance : CorpEq Nat where
  ceq a b := Nat.beq a b

instance : CorpEq Bool where
  ceq a b := match a with
    | Bool.true => b
    | Bool.false => match b with | Bool.true => Bool.false | Bool.false => Bool.true

instance [CorpEq α] [CorpEq β] : CorpEq (Prod α β) where
  ceq p q := match p with
    | Prod.mk a1 b1 => match q with
      | Prod.mk a2 b2 => match CorpEq.ceq a1 a2 with
        | Bool.true => CorpEq.ceq b1 b2
        | Bool.false => Bool.false

instance [CorpEq α] : CorpEq (Option α) where
  ceq x y := match x with
    | Option.none => match y with | Option.none => Bool.true | Option.some _ => Bool.false
    | Option.some a => match y with | Option.none => Bool.false | Option.some b => CorpEq.ceq a b

instance [CorpEq α] : CorpEq (List α) where
  ceq xs ys := match xs with
    | List.nil => match ys with | List.nil => Bool.true | List.cons _ _ => Bool.false
    | List.cons a _ => match ys with | List.nil => Bool.false | List.cons b _ => CorpEq.ceq a b

def corpCheckEq {α : Type} [CorpEq α] (x y : α) : Bool := CorpEq.ceq x y

-- 4-level SLG synthesis: `CorpEq (List (Option (Prod Nat Bool)))` via both `inferInstance` & method call!
theorem corp_nested_infer_inst : CorpEq (List (Option (Prod Nat Bool))) := inferInstance

theorem corp_nested_infer_inst_as : CorpEq (Option Nat) := inferInstanceAs (CorpEq (Option Nat))

theorem corp_nested_slg_true :
    corpCheckEq (List.cons (Option.some (Prod.mk 9 true)) List.nil)
                (List.cons (Option.some (Prod.mk 9 true)) List.nil) = true := rfl

theorem corp_nested_slg_false :
    corpCheckEq (List.cons (Option.some (Prod.mk 9 true)) List.nil)
                (List.cons (Option.some (Prod.mk 9 false)) List.nil) = false := rfl

-- Executable custom operator + transitive coercion chain
structure Km where
  v : UInt64

structure Mtr where
  v : UInt64

structure Cm where
  v : UInt64

instance : Coe Km Mtr where
  coe k := Mtr.mk (k.v * 1000)

instance : Coe Mtr Cm where
  coe m := Cm.mk (m.v * 100)

def acceptCm (c : Cm) : UInt64 := c.v

def main : IO UInt32 := do
  let d := Km.mk 3
  let cm_val := acceptCm d
  if cm_val == 300000 then
    return 0
  else
    return 1
