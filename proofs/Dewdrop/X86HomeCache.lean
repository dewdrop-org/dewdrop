import Dewdrop.X86Scalar

/-! Semantics of the four x86 stack-home cache slots in self_host/30_backends/native_tape.dew.
A home names a disjoint eight-byte spill slot. A full-width store updates that
slot. The model assumes correct addressing by native_slot, valid metadata and
a fixed register reservation policy. Cache entries are erased at an unknown
clobber. Actual row-by-row placement of these invalidations is separate. -/
namespace Dewdrop.X86HomeCache

abbrev Reg := X86Scalar.Reg
abbrev Home := UInt32
abbrev Slots := Home → UInt64

inductive Kind where
  | zext32 | full64 | both
  deriving DecidableEq, Repr

structure Entry where
  home : Home
  kind : Kind
  deriving DecidableEq, Repr

abbrev Cache := Reg → Option Entry

def low (x : UInt64) : UInt64 := x.toUInt32.toUInt64

@[simp] theorem low_low (x : UInt64) : low (low x) = low x := by
  simp only [low, UInt32.toUInt32_toUInt64]

def value (wide : Bool) (x : UInt64) := if wide then x else low x

def Claims : Kind → UInt64 → UInt64 → Prop
  | .full64, r, m => r = m
  | .zext32, r, m => r = low m
  | .both, r, m => r = m ∧ r = low m

def usable (kind : Kind) (wide : Bool) := !wide || kind != .zext32

theorem claims_value {k : Kind} {r m : UInt64} {w : Bool}
    (h : Claims k r m) (ok : usable k w = true) : value w r = value w m := by
  cases k <;> cases w <;> simp_all [Claims, usable, value]

def registers : List Reg := [0, 1, 2, 7]

structure Config where
  enabled : Bool
  reservedRDI : Bool
  registerHome : Home → Bool

def tracked (c : Config) (r : Reg) :=
  c.enabled && registers.contains r && !(r == 7 && c.reservedRDI)

def stackEligible (c : Config) (h : Home) :=
  c.enabled && h != 0 && h < 0x40000000 && !c.registerHome h

def Sound (c : Config) (cache : Cache) (s : X86Scalar.State) (slots : Slots) :=
  ∀ r e, cache r = some e →
    tracked c r = true ∧ stackEligible c e.home = true ∧ Claims e.kind (s.regs r) (slots e.home)

def setAt {α β : Type} [DecidableEq α] (m : α → β) (k : α) (v : β) :=
  fun j => if j = k then v else m j

def clear : Cache := fun _ => none

theorem clear_sound (c : Config) (s : X86Scalar.State) (slots : Slots) :
    Sound c clear s slots := by simp [Sound, clear]

def assign (c : Config) (cache : Cache) (r : Reg) (e : Entry) : Cache :=
  if tracked c r && stackEligible c e.home then setAt cache r (some e) else cache

def killReg (cache : Cache) (r : Reg) := setAt cache r none

def killHome (cache : Cache) (h : Home) : Cache := fun r =>
  (cache r).filter (fun e => e.home != h)

/-- A change to a physical register is safe after invalidating that register. -/
theorem killReg_sound {c : Config} {cache : Cache} {before after : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache before slots) (r : Reg)
    (frame : ∀ j, j ≠ r → after.regs j = before.regs j) :
    Sound c (killReg cache r) after slots := by
  intro j e found
  by_cases same : j = r
  · simp [killReg, setAt, same] at found
  · rw [frame j same]
    exact sound j e (by simpa [killReg, setAt, same] using found)

/-- A store invalidates every copy of that home, including aliases in several registers. -/
theorem killHome_sound {c : Config} {cache : Cache} {s : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache s slots) (h : Home) (v : UInt64) :
    Sound c (killHome cache h) s (setAt slots h v) := by
  intro r e found
  cases old : cache r <;> simp [killHome, old] at found
  obtain ⟨rfl, other⟩ := found
  simpa [setAt, other] using sound r _ old

private theorem assign_sound {c : Config} {cache : Cache} {s : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache s slots) (r : Reg) (e : Entry)
    (claim : Claims e.kind (s.regs r) (slots e.home)) :
    Sound c (assign c cache r e) s slots := by
  by_cases enabled : tracked c r && stackEligible c e.home
  · obtain ⟨ht, he⟩ := Bool.and_eq_true_iff.mp enabled
    intro j x found
    by_cases same : j = r
    · subst j
      obtain rfl : e = x := by simpa [assign, enabled, setAt] using found
      exact ⟨ht, he, claim⟩
    · exact sound j x (by simpa [assign, enabled, setAt, same] using found)
  · simpa [assign, enabled] using sound

def store (c : Config) (cache : Cache) (r : Reg) (h : Home) (k : Option Kind) :=
  match k with
  | none => killHome cache h
  | some kind => assign c (killHome cache h) r ⟨h, kind⟩

theorem store_sound {c : Config} {cache : Cache} {s : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache s slots) (r : Reg) (h : Home) (k : Option Kind)
    (normalized : ∀ kind, k = some kind → Claims kind (s.regs r) (s.regs r)) :
    Sound c (store c cache r h k) s (setAt slots h (s.regs r)) := by
  cases k with
  | none => exact killHome_sound sound h _
  | some kind =>
    exact assign_sound (killHome_sound sound h _) _ _ (by simpa [setAt] using normalized kind rfl)

def fits (cache : Cache) (h : Home) (wide : Bool) (r : Reg) : Bool :=
  match cache r with
  | none => false
  | some e => e.home == h && usable e.kind wide

def findOther (cache : Cache) (dst : Reg) (h : Home) (wide : Bool) :=
  registers.find? fun r => r != dst && fits cache h wide r

private theorem other_valid {cache : Cache} {dst src : Reg} {h : Home} {wide : Bool}
    (found : findOther cache dst h wide = some src) :
    ∃ k, cache src = some ⟨h, k⟩ ∧ usable k wide = true := by
  have check := List.find?_some found
  have ok : fits cache h wide src = true := (Bool.and_eq_true_iff.mp check).2
  cases hit : cache src <;> simp [fits, hit] at ok
  case some e => rcases e with ⟨home, kind⟩; exact ⟨kind, by simp [← ok.1], ok.2⟩

inductive Action where
  | retain
  | copy (src : Reg)
  | readSlot
  deriving DecidableEq, Repr

structure Plan where
  action : Action
  learn : Option Kind
  deriving DecidableEq, Repr

private def otherPlan (cache : Cache) (dst : Reg) (h : Home) (wide : Bool) : Plan :=
  match findOther cache dst h wide with
  | none => ⟨.readSlot, some (if wide then .full64 else .zext32)⟩
  | some src =>
    let k := (cache src).map Entry.kind
    ⟨.copy src, if wide then k else some .zext32⟩

def plan (c : Config) (cache : Cache) (dst : Reg) (h : Home) (wide : Bool) : Plan :=
  if !stackEligible c h then ⟨.readSlot, none⟩ else
  match cache dst with
  | some e =>
    if e.home == h then
      match wide, e.kind with
      | true, .full64 | true, .both | false, .zext32 | false, .both => ⟨.retain, none⟩
      | false, .full64 => ⟨.copy dst, some .zext32⟩
      | true, .zext32 => otherPlan cache dst h wide
    else otherPlan cache dst h wide
  | none => otherPlan cache dst h wide

def run (p : Plan) (wide : Bool) (dst : Reg) (h : Home) (s : X86Scalar.State) (slots : Slots) :=
  match p.action with
  | .retain => s
  | .copy src => X86Scalar.step s (if wide then .mov64 dst src else .mov32 dst src)
  | .readSlot => { s with regs := setAt s.regs dst (value wide (slots h)) }

def finishCache (c : Config) (p : Plan) (dst : Reg) (h : Home) (cache : Cache) :=
  match p.action with
  | .retain => cache
  | .readSlot | .copy _ =>
    let base := match p.action with
      | .readSlot => killReg cache dst
      | _ => cache
    match p.learn with
    | some k => assign c base dst ⟨h, k⟩
    | none => base

private theorem move_regs (s : X86Scalar.State) (dst src : Reg) (wide : Bool) (j : Reg) :
    (X86Scalar.step s (if wide then .mov64 dst src else .mov32 dst src)).regs j =
      if j = dst then value wide (s.regs src) else s.regs j := by cases wide <;> rfl

theorem preserves_other (p : Plan) (s : X86Scalar.State) (slots : Slots)
    (dst : Reg) (h : Home) (wide : Bool) (j : Reg) (other : j ≠ dst) :
    (run p wide dst h s slots).regs j = s.regs j := by
  rcases p with ⟨action, _⟩
  cases action <;> simp [run, setAt, move_regs, other]

theorem preserves_carry (p : Plan) (s : X86Scalar.State) (slots : Slots)
    (dst : Reg) (h : Home) (wide : Bool) :
    (run p wide dst h s slots).carry = s.carry := by
  rcases p with ⟨action, _⟩
  cases action <;> cases wide <;> rfl

private structure Correct (p : Plan) (c : Config) (dst : Reg) (h : Home) (w : Bool)
    (s : X86Scalar.State) (slots : Slots) : Prop where
  loaded : (run p w dst h s slots).regs dst = value w (slots h)
  learned : ∀ k, p.learn = some k → Claims k (value w (slots h)) (slots h)
  copying : ∀ src, p.action = .copy src → stackEligible c h = true ∧ ∃ k, p.learn = some k

private theorem read_correct (c : Config) (dst : Reg) (h : Home) (w : Bool)
    (s : X86Scalar.State) (slots : Slots) (cacheable : Bool) :
    Correct ⟨.readSlot, if cacheable then some (if w then .full64 else .zext32) else none⟩
      c dst h w s slots := by
  refine ⟨by simp [run, setAt], ?_, by simp⟩
  cases cacheable <;> cases w <;> simp [value, Claims]

private theorem other_correct {c : Config} {cache : Cache} {s : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache s slots) (dst : Reg) (h : Home) (w : Bool) (eligible : stackEligible c h) :
    Correct (otherPlan cache dst h w) c dst h w s slots := by
  cases found : findOther cache dst h w with
  | none => simpa [otherPlan, found] using read_correct c dst h w s slots true
  | some src =>
    obtain ⟨kind, hit, ok⟩ := other_valid found
    have claim := (sound src _ hit).2.2
    have bits := claims_value claim ok
    simp only [otherPlan, found, hit, Option.map_some]
    refine ⟨by simpa [run, move_regs] using bits, ?_, by cases w <;> simp [eligible]⟩
    cases w <;> cases kind <;> simp_all [Claims, value, usable] <;> grind

private theorem plan_correct {c : Config} {cache : Cache} {s : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache s slots) (dst : Reg) (h : Home) (w : Bool) :
    Correct (plan c cache dst h w) c dst h w s slots := by
  unfold plan
  by_cases eligible : stackEligible c h
  · simp only [eligible, Bool.not_true, Bool.false_eq_true, reduceIte]
    cases hit : cache dst with
    | none => exact other_correct sound dst h w eligible
    | some e =>
      rcases e with ⟨home, kind⟩
      by_cases same : home = h
      · subst home
        have claim := (sound dst _ hit).2.2
        simp only [beq_self_eq_true, reduceIte]
        have _ := move_regs s dst dst false dst
        cases w <;> cases kind
        all_goals first
          | exact other_correct sound dst h _ eligible
          | constructor <;> simp_all [run, value, Claims] <;> grind
      · simpa [same] using other_correct sound dst h w eligible
  · simpa [eligible] using read_correct c dst h w s slots false

/-- Every fast load and cache miss produces the exact result of a stack load
of the requested width, even when only the low word was previously cached. -/
theorem load_value {c : Config} {cache : Cache} {s : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache s slots) (dst : Reg) (h : Home) (w : Bool) :
    (run (plan c cache dst h w) w dst h s slots).regs dst = value w (slots h) :=
  (plan_correct sound dst h w).loaded

theorem load_sound {c : Config} {cache : Cache} {s : X86Scalar.State} {slots : Slots}
    (sound : Sound c cache s slots) (dst : Reg) (h : Home) (w : Bool) :
    Sound c (finishCache c (plan c cache dst h w) dst h cache)
      (run (plan c cache dst h w) w dst h s slots) slots := by
  have correct := plan_correct sound dst h w
  generalize hp : plan c cache dst h w = p at correct ⊢
  have frame := preserves_other p s slots dst h w
  rcases p with ⟨action, learn⟩
  cases action with
  | retain => exact sound
  | readSlot =>
    have killed := killReg_sound sound dst frame
    cases learn with
    | none => exact killed
    | some k => exact assign_sound killed dst ⟨h, k⟩ (correct.loaded ▸ correct.learned k rfl)
  | copy src =>
    obtain ⟨eligible, k, rfl⟩ := correct.copying src rfl
    intro j entry found
    by_cases same : j = dst
    · subst j
      by_cases tr : tracked c dst
      · obtain rfl : ⟨h, k⟩ = entry := by simpa [finishCache, assign, tr, eligible, setAt] using found
        exact ⟨tr, eligible, correct.loaded ▸ correct.learned k rfl⟩
      · exact absurd (sound dst entry (by simpa [finishCache, assign, tr] using found)).1 tr
    · rw [frame j same]
      exact sound j entry (by
        by_cases tr : tracked c dst <;> simpa [finishCache, assign, tr, eligible, setAt, same] using found)

end Dewdrop.X86HomeCache
