-- Wave A Positive 3: Top-level declarations, modifiers, attributes, commands & multi-line notations

universes u v

inductive MyEmpty where

opaque extCount : UInt64
opaque extProp : Prop
opaque extEmpty : MyEmpty

@[extern "c_my_helper"]
opaque externHelper (x : UInt64) : UInt64

@[extern "c_def_helper"]
def externDef (x : UInt64) : UInt64

@[export my_exported_add]
def exportedAdd (a b : UInt64) : UInt64 := a + b

nonrec def nonrecVal : UInt64 := 12

noncomputable section
def ncDouble (n : Nat) : Nat := n + n
end

def compDouble (n : UInt64) : UInt64 := n + n

theorem simpRule (n : Nat) : n + 0 = n := by omega
attribute [simp] simpRule
local attribute [reducible] compDouble
attribute [local simp] simpRule
attribute [scoped simp] simpRule

theorem usesSimpRule (n : Nat) : n + 0 = n := by
  simp [simpRule]

initialize myInitState : UInt64 := 0
register_simp_attr my_wave_a_simp

#align old_exported_add exportedAdd
#synth Inhabited Nat
#where

def waveAdd (a b : UInt64) : UInt64 := a + b + 1

infixl:65 " ⊕ " =>
  waveAdd

notation:70 "⟪" x "⟫" =>
  waveAdd x x

def main : IO UInt32 := do
  let a := exportedAdd 20 22
  let b := nonrecVal
  let c := compDouble 5
  let d := 10 ⊕ 5
  let e := ⟪4⟫
  if a == 42 && b == 12 && c == 10 && d == 16 && e == 9 then
    return 0
  else
    return 1
