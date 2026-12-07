import Dewdrop.WasmModule
import Dewdrop.ScalarSourceText
import Dewdrop.ProductionDecode

namespace Dewdrop.CheckedArtifact

open WasmModule ScalarSource ScalarSourceText
open ProductionWasm

inductive Entry where
  | quotient | unsignedLt | divide

def Entry.name : Entry → ExportName
  | .quotient => .quotient
  | .unsignedLt => .unsignedLt
  | .divide => .divide

def Entry.result : Entry → Ty
  | .unsignedLt => .bool
  | _ => .u32

def Entry.expr : (e : Entry) → Expr 2 e.result
  | .quotient => .ite (.compare .eq (.arg 1) (.literal 0)) (.literal 17) (.divide (.arg 0) (.arg 1))
  | .unsignedLt => .compare .lt (.arg 0) (.arg 1)
  | .divide => .divide (.arg 0) (.arg 1)

def Entry.index : Entry → Nat
  | .quotient => 0
  | .unsignedLt => 1
  | .divide => 2

def Entry.body : Entry → Bytes
  | .quotient => quotientBytes
  | .unsignedLt => unsignedLtBytes
  | .divide => divideBytes

def entries : List Entry := [.quotient, .unsignedLt, .divide]

def declarations := entries.map fun e => Declaration.mk e.name 2 e.result e.expr

def sections := checkedSections (entries.map fun e => ⟨e.name.spelling, 2, e.body⟩)

def accepts (source wasm : ByteArray) : Bool :=
  sourceMatches source declarations && matchesImage wasm sections

/-- Section validation binds all import and export indices. Each invocation
    independently extracts and decodes the selected body from the supplied file. -/
def invoke (wasm : ByteArray) (e : Entry) (n d top : UInt32) : Option Outcome := do
  let bodies ← extractBodies wasm (sections.take 5) 3
  let body ← bodies[e.index]?
  executeBody body [n, d] top

def expected (e : Entry) (n d top : UInt32) : Outcome :=
  match eval #v[n, d] e.expr with
  | .error .divideByZero => .trapped (.numericTrap 0) [.mark top, .numericTrap 0]
  | .ok v => .returned (encodeValue v) [.mark top, .restore top]

private theorem bodies_of_match {wasm : ByteArray} (ok : matchesImage wasm sections = true) :
    extractBodies wasm (sections.take 5) 3 = some (entries.map Entry.body) := by
  unfold extractBodies
  rw [matches_sound ok]
  decide +kernel

theorem invoke_correct {wasm : ByteArray} (ok : matchesImage wasm sections = true)
    (e : Entry) (n d top : UInt32) : invoke wasm e n d top = some (expected e n d top) := by
  unfold invoke
  rw [bodies_of_match ok]
  cases e with
  | quotient =>
    change executeBody quotientBytes [n,d] top = _
    rw [quotient_body_correct]
    by_cases h : d = 0 <;> simp [expected, Entry.expr, eval, Comparison.eval, h, encodeValue, Entry.result, Bind.bind, Except.bind, Pure.pure, Except.pure] <;> rfl
  | unsignedLt =>
    change executeBody unsignedLtBytes [n,d] top = _
    rw [unsignedLt_body_correct]
    simp [expected, Entry.expr, eval, Comparison.eval, encodeValue, boolWord, Entry.result, Bind.bind, Except.bind, Pure.pure, Except.pure]
  | divide =>
    change executeBody divideBytes [n,d] top = _
    rw [divide_body_correct]
    by_cases h : d = 0 <;> simp [expected, Entry.expr, eval, h, encodeValue, Entry.result, Bind.bind, Except.bind, Pure.pure, Except.pure] <;> rfl

/-- One acceptance judgment covers the entire source text and entire emitted
    module. Running any of its three exports agrees with source evaluation for
    every pair of U32 arguments, for any initial scratch mark, under the three
    runtime-import contracts in ProductionWasm. -/
theorem accepted_pair_sound {source wasm : ByteArray} (ok : accepts source wasm = true) :
    (∃ text, ModuleSpells declarations text ∧ text.toUTF8 = source ∧
      (exportNames declarations).Nodup) ∧
    (∀ e n d top, invoke wasm e n d top = some (expected e n d top)) := by
  simp only [accepts, Bool.and_eq_true] at ok
  obtain ⟨src, obj⟩ := ok
  exact ⟨sourceMatches_sound _ _ src, invoke_correct obj⟩

end Dewdrop.CheckedArtifact
