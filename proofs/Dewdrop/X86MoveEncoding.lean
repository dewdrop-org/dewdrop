import Dewdrop.X86HomeCache

/-!
Register-to-register `MOV` emission in `self_host/30_backends/x86.dew:x86_move` and its
use by `self_host/30_backends/native_tape.dew:x86_rc_load_slot`. The packed word models
the arguments to `code_bytes`, and `littleEndian` gives the low bytes that
`ds_compiler_append_code` appends to a valid code stream. The model observes
the appended bytes and register/carry effects.
-/
namespace Dewdrop.X86MoveEncoding

open X86Scalar (Instr Reg State)

private def regWord (reg : Reg) : UInt32 := UInt32.ofNat reg.toNat

/-- The exact bit fields placed in the packed word passed to `code_bytes`. -/
def packedMove (dst src : Reg) (wide : Bool) : Option (UInt32 × Nat) :=
  if dst = src ∧ wide then none else
  let dst := regWord dst
  let src := regWord src
  let rex := (if wide then (72 : UInt32) else 64) ||| ((src >>> 3) <<< 2) ||| (dst >>> 3)
  let instruction := (137 : UInt32) ||| (((192 : UInt32) ||| ((src &&& 7) <<< 3) ||| (dst &&& 7)) <<< 8)
  some (if rex ≠ 64 then (rex ||| (instruction <<< 8), 3) else (instruction, 2))

def littleEndian (bits : UInt32) : Nat → List UInt8
  | 0 => []
  | count + 1 => bits.toUInt8 :: littleEndian (bits >>> 8) count

def encode (dst src : Reg) (wide : Bool) : List UInt8 :=
  match packedMove dst src wide with
  | none => []
  | some (bits, count) => littleEndian bits count

private def rexByte (dst src : Reg) (wide : Bool) : UInt8 :=
  UInt8.ofNat (64 + (if wide then 8 else 0) + 4 * (src.toNat / 8) + dst.toNat / 8)

private def modRM (dst src : Reg) : UInt8 :=
  UInt8.ofNat (192 + 8 * (src.toNat % 8) + dst.toNat % 8)

private def byteFields (dst src : Reg) (wide : Bool) : List UInt8 :=
  if dst = src ∧ wide then [] else
  let instruction := [0x89, modRM dst src]
  if wide ∨ 8 ≤ src.toNat ∨ 8 ≤ dst.toNat then rexByte dst src wide :: instruction else instruction

set_option maxRecDepth 2048 in
private theorem encode_fields_fin : ∀ (dst src : Fin 16) (wide : Bool),
    encode (.ofFin dst) (.ofFin src) wide = byteFields (.ofFin dst) (.ofFin src) wide := by
  decide +kernel

/-- Exact little-endian byte order and ModR/M field placement for all
general-purpose registers and both operand widths. -/
theorem encode_fields (dst src : Reg) (wide : Bool) :
    encode dst src wide =
      if dst = src ∧ wide then [] else
      let instruction := [0x89, UInt8.ofNat (192 + 8 * (src.toNat % 8) + dst.toNat % 8)]
      if wide ∨ 8 ≤ src.toNat ∨ 8 ≤ dst.toNat then
        UInt8.ofNat (64 + (if wide then 8 else 0) + 4 * (src.toNat / 8) + dst.toNat / 8) :: instruction
      else instruction :=
  encode_fields_fin dst.toFin src.toFin wide

def move (dst src : Reg) (wide : Bool) : Instr :=
  if wide then .mov64 dst src else .mov32 dst src

/-- A cache hit emits either no instruction or one complete instruction.
Require any decoded instruction to consume the whole emitted slice. -/
def decodeMove : List UInt8 → Option (List Instr)
  | [] => some []
  | byte :: bytes => do
    let (instruction, rest) ← X86Scalar.decodeOne (byte :: bytes)
    if rest.isEmpty then some [instruction] else none

set_option maxRecDepth 2048 in
private theorem decode_encode_fin : ∀ (dst src : Fin 16) (wide : Bool),
    decodeMove (encode (.ofFin dst) (.ofFin src) wide) =
      some (if BitVec.ofFin (w := 4) dst = BitVec.ofFin src ∧ wide then []
        else [move (.ofFin dst) (.ofFin src) wide]) := by
  decide +kernel

theorem decode_encode (dst src : Reg) (wide : Bool) :
    decodeMove (encode dst src wide) = some (if dst = src ∧ wide then [] else [move dst src wide]) :=
  decode_encode_fin dst.toFin src.toFin wide

/-- In a longer instruction stream a non-elided move consumes exactly the
emitter's bytes, leaving the next instruction untouched. -/
theorem decodeOne_encode (dst src : Reg) (wide : Bool) (suffix : List UInt8)
    (emitted : ¬ (dst = src ∧ wide)) :
    X86Scalar.decodeOne (encode dst src wide ++ suffix) = some (move dst src wide, suffix) := by
  have whole := decode_encode dst src wide
  rw [ite_eq_right emitted] at whole
  cases bytesEq : encode dst src wide with
  | nil => simp [bytesEq, decodeMove] at whole
  | cons byte bytes =>
    cases parsed : X86Scalar.decodeOne (byte :: bytes) with
    | none => simp [bytesEq, decodeMove, parsed] at whole
    | some pair =>
      obtain ⟨instruction, rest⟩ := pair
      cases rest with
      | nil =>
        have same : instruction = move dst src wide := by simpa [bytesEq, decodeMove, parsed] using whole
        subst instruction
        simpa using X86Scalar.decodeOne_append parsed suffix
      | cons next rest => simp [bytesEq, decodeMove, parsed] at whole

def executeBytes (initial : State) (bytes : List UInt8) : Option State :=
  (decodeMove bytes).map (X86Scalar.finishCode initial)

private theorem move64_self (initial : State) (reg : Reg) :
    X86Scalar.step initial (.mov64 reg reg) = initial := by
  cases initial with
  | mk regs carry =>
    change State.mk (fun id => if id = reg then regs reg else regs id) carry = State.mk regs carry
    congr
    funext id
    by_cases same : id = reg <;> simp [same]

/-- This equality also covers an elided 64-bit self-move. The 32-bit
self-move executes and zero-extends the original low half. -/
theorem execute_encode (initial : State) (dst src : Reg) (wide : Bool) :
    executeBytes initial (encode dst src wide) = some (X86Scalar.step initial (move dst src wide)) := by
  rw [executeBytes, decode_encode]
  by_cases skip : dst = src ∧ wide
  · obtain ⟨rfl, rfl⟩ := skip
    simp [X86Scalar.finishCode, move, move64_self]
  · simp [skip, X86Scalar.finishCode]

theorem move_registers (initial : State) (dst src : Reg) (wide : Bool) (reg : Reg) :
    (X86Scalar.step initial (move dst src wide)).regs reg =
      if reg = dst then X86HomeCache.value wide (initial.regs src) else initial.regs reg := by
  cases wide <;> rfl

theorem move_preserves_carry (initial : State) (dst src : Reg) (wide : Bool) :
    (X86Scalar.step initial (move dst src wide)).carry = initial.carry := by
  cases wide <;> rfl

/-- The no-load paths in `x86_rc_load_slot`: retain the register, or
emit `x86_move` for another cached register or a narrowed self-hit. -/
def encodeHit (plan : X86HomeCache.Plan) (dst : Reg) (wide : Bool) : Option (List UInt8) :=
  match plan.action with
  | .retain => some []
  | .copy src => some (encode dst src wide)
  | .readSlot => none

theorem cache_hit_execution {plan : X86HomeCache.Plan} (dst : Reg) (home : X86HomeCache.Home)
    (wide : Bool) (initial : State) (slots : X86HomeCache.Slots) {bytes : List UInt8}
    (hit : encodeHit plan dst wide = some bytes) :
    executeBytes initial bytes = some (X86HomeCache.run plan wide dst home initial slots) := by
  cases action : plan.action with
  | retain =>
    have empty : [] = bytes := by simpa [encodeHit, action] using hit
    subst bytes
    simp [executeBytes, decodeMove, X86Scalar.finishCode, X86HomeCache.run, action]
  | copy src =>
    have encoded : encode dst src wide = bytes := by simpa [encodeHit, action] using hit
    subst bytes
    simpa only [X86HomeCache.run, action, move] using execute_encode initial dst src wide
  | readSlot => simp [encodeHit, action] at hit

/-- The bytes for a hit yield the value of the requested stack-home load,
and the resulting cache metadata remains sound for their executed state. -/
theorem cache_hit_load {config : X86HomeCache.Config} {cache : X86HomeCache.Cache}
    {initial : State} {slots : X86HomeCache.Slots}
    (sound : X86HomeCache.Sound config cache initial slots)
    (dst : Reg) (home : X86HomeCache.Home) (wide : Bool) {bytes : List UInt8}
    (hit : encodeHit (X86HomeCache.plan config cache dst home wide) dst wide = some bytes) :
    ∃ final, executeBytes initial bytes = some final ∧
      final.regs dst = X86HomeCache.value wide (slots home) ∧
      X86HomeCache.Sound config
        (X86HomeCache.finishCache config (X86HomeCache.plan config cache dst home wide) dst home cache)
        final slots :=
  ⟨_, cache_hit_execution dst home wide initial slots hit,
    X86HomeCache.load_value sound dst home wide, X86HomeCache.load_sound sound dst home wide⟩

end Dewdrop.X86MoveEncoding
