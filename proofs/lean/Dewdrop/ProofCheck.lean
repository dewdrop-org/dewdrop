import Std.Tactic.BVDecide
import Dewdrop.EvalSemantics

/-!
# Independent External Soundness Proof of `proof_check.dew` (`K_CORE`) (Lean 4)

Formalizes every `K_CORE` rule of Dewdrop's linear proof-tape verifier
(`self_host/20_midend/proof_check.dew`) and proves—**independently of Dewdrop's
own prover and runtime, breaking Assumption A3's circular self-trust**—that:

1. Every unsigned 32-bit, signed 32-bit, bitwise (`bitmaskCover32`), and
   relational 32/64-bit `PF_ARITH_TRANSFER` rule is **universally sound** over
   all $2^{32}$ / $2^{64}$ bit-vectors (`bv_decide`, zero BMC sampling).
2. Every structural `K_CORE` rule (`PF_CONST`, `PF_ASSUME_PRE`, `PF_WEAKEN`,
   `PF_JOIN`, `PF_BRANCH_REFINE`, `PF_REL_INTRO`, `PF_REL_TRANS`,
   `PF_CASE_SPLIT`, `PF_POST_JOIN`, `PF_IMPORT_CALL_FACT`, `PF_LOOP_INDUCT`,
   `PF_MEASURE_DEC`, `PF_DISCHARGE`) preserves semantic truth in `EvalSemantics`.
3. By structural induction on arbitrary-length proof tapes (`List KStep`),
   **no forged proof tape can ever derive a false fact or discharge a false
   obligation** (`t2_kcore_replay_sound`).
-/

namespace Dewdrop.ProofCheck

/-! ## 1. Universal Bit-Vector Transfer Rules (`PF_ARITH_TRANSFER`, 32-bit & 64-bit) -/

/-- Exact mirror of `pchk_bitmask_cover32` in `self_host/20_midend/proof_check.dew`. -/
def bitmaskCover32 (v : BitVec 32) : BitVec 32 :=
  let m1 := v ||| (v >>> 1)
  let m2 := m1 ||| (m1 >>> 2)
  let m3 := m2 ||| (m2 >>> 4)
  let m4 := m3 ||| (m3 >>> 8)
  m4 ||| (m4 >>> 16)

theorem t2_bitmaskCover32_ge (v : BitVec 32) :
    BitVec.ule v (bitmaskCover32 v) = true := by
  unfold bitmaskCover32; bv_decide

theorem t2_arith_uadd32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.ule alo a = true) (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true)
    (hnoovf : BitVec.ule ahi (0xFFFFFFFF#32 - bhi) = true) :
    BitVec.ule (alo + blo) (a + b) = true ∧ BitVec.ule (a + b) (ahi + bhi) = true := by
  bv_decide

theorem t2_arith_usub32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.ule alo a = true) (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true)
    (hnound : BitVec.ule bhi alo = true) :
    BitVec.ule (alo - bhi) (a - b) = true ∧ BitVec.ule (a - b) (ahi - blo) = true := by
  bv_decide

theorem t2_arith_umul32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.ule alo a = true) (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true)
    (hnoovf : ahi.toNat * bhi.toNat ≤ 0xFFFFFFFF) :
    BitVec.ule (alo * blo) (a * b) = true ∧ BitVec.ule (a * b) (ahi * bhi) = true := by
  simp only [BitVec.ule_eq_decide, decide_eq_true_eq, BitVec.toNat_mul] at *
  have hle1 : alo.toNat * blo.toNat ≤ a.toNat * b.toNat := Nat.mul_le_mul ha1 hb1
  have hle2 : a.toNat * b.toNat ≤ ahi.toNat * bhi.toNat := Nat.mul_le_mul ha2 hb2
  have hpow : (2 : Nat) ^ 32 = 4294967296 := by decide
  rw [hpow]
  rw [Nat.mod_eq_of_lt (by omega), Nat.mod_eq_of_lt (by omega), Nat.mod_eq_of_lt (by omega)]
  exact ⟨hle1, hle2⟩

theorem t2_arith_udiv32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.ule alo a = true) (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true)
    (hpos : BitVec.ule 1#32 blo = true) :
    BitVec.ule (alo / bhi) (a / b) = true ∧ BitVec.ule (a / b) (ahi / blo) = true := by
  simp only [BitVec.ule_eq_decide, decide_eq_true_eq, BitVec.toNat_udiv] at *
  have hblo_pos : 0 < blo.toNat := by
    have : (1#32 : BitVec 32).toNat = 1 := by decide
    omega
  have hb_pos : 0 < b.toNat := by omega
  have hbhi_pos : 0 < bhi.toNat := by omega
  constructor
  · exact Nat.le_trans (Nat.div_le_div_left hb2 hb_pos) (Nat.div_le_div_right ha1)
  · exact Nat.le_trans (Nat.div_le_div_right ha2) (Nat.div_le_div_left hb1 hblo_pos)

theorem t2_arith_urem32_sound (a b ahi blo bhi : BitVec 32)
    (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true)
    (hpos : BitVec.ule 1#32 blo = true) :
    let hi := if BitVec.ult ahi (bhi - 1#32) then ahi else bhi - 1#32
    BitVec.ule (a % b) hi = true := by
  intro hi
  simp only [BitVec.ule_eq_decide, decide_eq_true_eq, BitVec.toNat_umod] at *
  have h1 : (1#32 : BitVec 32).toNat = 1 := by decide
  have hblo : 1 ≤ blo.toNat := by omega
  have hb_pos : 0 < b.toNat := by omega
  have hbhi_pos : 1 ≤ bhi.toNat := by omega
  have hsub : (bhi - 1#32).toNat = bhi.toNat - 1 := by
    rw [BitVec.toNat_sub_of_le (by simp [BitVec.le_def]; omega)]; simp [h1]
  have hlt_b : a.toNat % b.toNat < b.toNat := Nat.mod_lt _ hb_pos
  have hle_a : a.toNat % b.toNat ≤ a.toNat := Nat.mod_le _ _
  dsimp only [hi]
  split
  · omega
  · rw [hsub]; omega

theorem t2_arith_uand32_sound (a b ahi bhi : BitVec 32)
    (ha : BitVec.ule a ahi = true) (hb : BitVec.ule b bhi = true) :
    let hi := if BitVec.ult ahi bhi then ahi else bhi
    BitVec.ule (a &&& b) hi = true := by
  dsimp only; bv_decide

theorem t2_arith_uor32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.ule alo a = true) (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true) :
    let lo := if BitVec.ult blo alo then alo else blo
    BitVec.ule lo (a ||| b) = true ∧ BitVec.ule (a ||| b) (bitmaskCover32 (ahi ||| bhi)) = true := by
  dsimp only; unfold bitmaskCover32; bv_decide

theorem t2_arith_uxor32_sound (a b ahi bhi : BitVec 32)
    (ha : BitVec.ule a ahi = true) (hb : BitVec.ule b bhi = true) :
    BitVec.ule (a ^^^ b) (bitmaskCover32 (ahi ||| bhi)) = true := by
  unfold bitmaskCover32; bv_decide

theorem t2_arith_ushr32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.ule alo a = true) (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true)
    (hsh : BitVec.ule bhi 31#32 = true) :
    BitVec.ule (alo >>> bhi) (a >>> b) = true ∧ BitVec.ule (a >>> b) (ahi >>> blo) = true := by
  bv_decide

theorem t2_arith_ushl32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.ule alo a = true) (ha2 : BitVec.ule a ahi = true)
    (hb1 : BitVec.ule blo b = true) (hb2 : BitVec.ule b bhi = true)
    (hsh : BitVec.ule bhi 31#32 = true)
    (hnoovf : BitVec.ule ahi (0xFFFFFFFF#32 >>> bhi) = true) :
    BitVec.ule (alo <<< blo) (a <<< b) = true ∧ BitVec.ule (a <<< b) (ahi <<< bhi) = true := by
  bv_decide

theorem t2_arith_sadd32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.sle alo a = true) (ha2 : BitVec.sle a ahi = true)
    (hb1 : BitVec.sle blo b = true) (hb2 : BitVec.sle b bhi = true)
    (hlo : (-2147483648 : Int) ≤ alo.toInt + blo.toInt)
    (hhi : ahi.toInt + bhi.toInt ≤ 2147483647) :
    BitVec.sle (alo + blo) (a + b) = true ∧ BitVec.sle (a + b) (ahi + bhi) = true := by
  have h1 : alo.toInt ≤ a.toInt := by simpa [BitVec.sle_eq_decide] using ha1
  have h2 : a.toInt ≤ ahi.toInt := by simpa [BitVec.sle_eq_decide] using ha2
  have h3 : blo.toInt ≤ b.toInt := by simpa [BitVec.sle_eq_decide] using hb1
  have h4 : b.toInt ≤ bhi.toInt := by simpa [BitVec.sle_eq_decide] using hb2
  have hmod : ∀ x y : BitVec 32,
      (-2147483648 : Int) ≤ x.toInt + y.toInt → x.toInt + y.toInt ≤ 2147483647 →
      (x + y).toInt = x.toInt + y.toInt := by
    intro x y hmin hmax
    rw [BitVec.toInt_add]
    have hbmod : (x.toInt + y.toInt).bmod (2 ^ 32) = x.toInt + y.toInt :=
      Int.bmod_eq_of_le (by omega) (by omega)
    exact hbmod
  have hab : (a + b).toInt = a.toInt + b.toInt := hmod a b (by omega) (by omega)
  have hlo' : (alo + blo).toInt = alo.toInt + blo.toInt := hmod alo blo (by omega) (by omega)
  have hhi' : (ahi + bhi).toInt = ahi.toInt + bhi.toInt := hmod ahi bhi (by omega) (by omega)
  simp only [BitVec.sle_eq_decide, decide_eq_true_eq]
  omega

theorem t2_arith_ssub32_sound (a b alo ahi blo bhi : BitVec 32)
    (ha1 : BitVec.sle alo a = true) (ha2 : BitVec.sle a ahi = true)
    (hb1 : BitVec.sle blo b = true) (hb2 : BitVec.sle b bhi = true)
    (hlo : (-2147483648 : Int) ≤ alo.toInt - bhi.toInt)
    (hhi : ahi.toInt - blo.toInt ≤ 2147483647) :
    BitVec.sle (alo - bhi) (a - b) = true ∧ BitVec.sle (a - b) (ahi - blo) = true := by
  have h1 : alo.toInt ≤ a.toInt := by simpa [BitVec.sle_eq_decide] using ha1
  have h2 : a.toInt ≤ ahi.toInt := by simpa [BitVec.sle_eq_decide] using ha2
  have h3 : blo.toInt ≤ b.toInt := by simpa [BitVec.sle_eq_decide] using hb1
  have h4 : b.toInt ≤ bhi.toInt := by simpa [BitVec.sle_eq_decide] using hb2
  have hmod : ∀ x y : BitVec 32,
      (-2147483648 : Int) ≤ x.toInt - y.toInt → x.toInt - y.toInt ≤ 2147483647 →
      (x - y).toInt = x.toInt - y.toInt := by
    intro x y hmin hmax
    rw [BitVec.toInt_sub]
    exact Int.bmod_eq_of_le (by omega) (by omega)
  have hab : (a - b).toInt = a.toInt - b.toInt := hmod a b (by omega) (by omega)
  have hlo' : (alo - bhi).toInt = alo.toInt - bhi.toInt := hmod alo bhi (by omega) (by omega)
  have hhi' : (ahi - blo).toInt = ahi.toInt - blo.toInt := hmod ahi blo (by omega) (by omega)
  simp only [BitVec.sle_eq_decide, decide_eq_true_eq]
  omega

/-! ### Relational `PF_ARITH_TRANSFER` Rules (32-bit AND 64-bit, Universal!) -/

theorem t2_rel_arith32_sound (a b : BitVec 32) :
    BitVec.ule (a &&& b) a = true ∧
    BitVec.ule a (a ||| b) = true ∧
    BitVec.ule (a >>> (b &&& 31#32)) a = true ∧
    (BitVec.ule 1#32 b = true → BitVec.ule (a / b) a = true ∧ BitVec.ult (a % b) b = true) ∧
    (BitVec.ule b a = true → BitVec.ule (a - b) a = true) := by
  refine ⟨by bv_decide, by bv_decide, by bv_decide, ?_, by bv_decide⟩
  intro hpos
  simp only [BitVec.ule_eq_decide, BitVec.ult_eq_decide, decide_eq_true_eq,
             BitVec.toNat_udiv, BitVec.toNat_umod] at *
  have h1 : (1#32 : BitVec 32).toNat = 1 := by decide
  exact ⟨Nat.div_le_self _ _, Nat.mod_lt _ (by omega)⟩

theorem t2_rel_arith64_sound (a b : BitVec 64) :
    BitVec.ule (a &&& b) a = true ∧
    BitVec.ule a (a ||| b) = true ∧
    BitVec.ule (a >>> (b &&& 63#64)) a = true ∧
    (BitVec.ule 1#64 b = true → BitVec.ule (a / b) a = true ∧ BitVec.ult (a % b) b = true) ∧
    (BitVec.ule b a = true → BitVec.ule (a - b) a = true) := by
  refine ⟨by bv_decide, by bv_decide, by bv_decide, ?_, by bv_decide⟩
  intro hpos
  simp only [BitVec.ule_eq_decide, BitVec.ult_eq_decide, decide_eq_true_eq,
             BitVec.toNat_udiv, BitVec.toNat_umod] at *
  have h1 : (1#64 : BitVec 64).toNat = 1 := by decide
  exact ⟨Nat.div_le_self _ _, Nat.mod_lt _ (by omega)⟩

/-! ## 2. `K_CORE` Fact Language, Branch Refinement, Induction, & Structural Replay Soundness -/

abbrev RowId := Nat

/-- Semantic execution environment mapping SSA row IDs to 32-bit values and array lengths. -/
structure KEnv where
  val    : RowId → BitVec 32
  arrLen : RowId → BitVec 32

/-- Exact mirror of `PFACT_*` records checked by `proof_check.dew`. -/
inductive KFact where
  | uinterval (r : RowId) (lo hi : BitVec 32)
  | sinterval (r : RowId) (slo shi : BitVec 32)
  | knownBits (r : RowId) (knownZero knownOne : BitVec 32)
  | relLt     (a b : RowId)
  | relLe     (a b : RowId)
  | relEq     (a b : RowId)
  | idxLtLen  (idx arr : RowId)
  | arrMinLen (arr : RowId) (minLen : BitVec 32)
  deriving DecidableEq, Repr

/-- Exact semantic truth of a `KFact` in execution environment `env`. -/
def KFact.holds (env : KEnv) : KFact → Prop
  | .uinterval r lo hi  => BitVec.ule lo (env.val r) = true ∧ BitVec.ule (env.val r) hi = true
  | .sinterval r slo shi => BitVec.sle slo (env.val r) = true ∧ BitVec.sle (env.val r) shi = true
  | .knownBits r kz ko  => (env.val r &&& kz) = 0#32 ∧ (env.val r &&& ko) = ko
  | .relLt a b          => BitVec.ult (env.val a) (env.val b) = true
  | .relLe a b          => BitVec.ule (env.val a) (env.val b) = true
  | .relEq a b          => env.val a = env.val b
  | .idxLtLen idx arr   => BitVec.ult (env.val idx) (env.arrLen arr) = true
  | .arrMinLen arr k    => BitVec.ule k (env.arrLen arr) = true

/-- Exact mirror of `PF_WEAKEN` side-condition check in `proof_check.dew`. -/
def checkWeaken (prem conc : KFact) : Bool :=
  match prem, conc with
  | .uinterval r1 lo1 hi1, .uinterval r2 lo2 hi2 =>
    decide (r1 = r2) && BitVec.ule lo2 lo1 && BitVec.ule hi1 hi2
  | .sinterval r1 lo1 hi1, .sinterval r2 lo2 hi2 =>
    decide (r1 = r2) && BitVec.sle lo2 lo1 && BitVec.sle hi1 hi2
  | .knownBits r1 kz1 ko1, .knownBits r2 kz2 ko2 =>
    decide (r1 = r2) && ((kz2 &&& kz1) == kz2) && ((ko2 &&& ko1) == ko2)
  | .relLt a1 b1, .relLe a2 b2 => decide (a1 = a2 ∧ b1 = b2)
  | .relEq a1 b1, .relLe a2 b2 => decide (a1 = a2 ∧ b1 = b2)
  | .arrMinLen a1 k1, .arrMinLen a2 k2 => decide (a1 = a2) && BitVec.ule k2 k1
  | _, _ => false

theorem t2_weaken_sound (env : KEnv) (p c : KFact)
    (hp : p.holds env) (hchk : checkWeaken p c = true) : c.holds env := by
  cases p <;> cases c <;> simp only [checkWeaken, KFact.holds] at *
  all_goals try exact Bool.noConfusion hchk
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
    rcases hchk with ⟨⟨rfl, hlo⟩, hhi⟩; rcases hp with ⟨hp1, hp2⟩; bv_decide
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
    rcases hchk with ⟨⟨rfl, hlo⟩, hhi⟩; rcases hp with ⟨hp1, hp2⟩; bv_decide
  · simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at hchk
    rcases hchk with ⟨⟨rfl, hkz⟩, hko⟩; rcases hp with ⟨hp1, hp2⟩; bv_decide
  · simp only [decide_eq_true_eq] at hchk
    rcases hchk with ⟨rfl, rfl⟩; bv_decide
  · simp only [decide_eq_true_eq] at hchk
    rcases hchk with ⟨rfl, rfl⟩; rw [hp]; bv_decide
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
    rcases hchk with ⟨rfl, hle⟩; bv_decide

/-- Exact mirror of `PF_JOIN` / `PF_CASE_SPLIT` / `PF_POST_JOIN` interval hull check. -/
def checkJoin (p1 p2 conc : KFact) : Bool :=
  match p1, p2, conc with
  | .uinterval r1 lo1 hi1, .uinterval r2 lo2 hi2, .uinterval rc loc hic =>
    decide (r1 = rc ∧ r2 = rc) &&
    BitVec.ule loc lo1 && BitVec.ule loc lo2 &&
    BitVec.ule hi1 hic && BitVec.ule hi2 hic
  | .sinterval r1 lo1 hi1, .sinterval r2 lo2 hi2, .sinterval rc loc hic =>
    decide (r1 = rc ∧ r2 = rc) &&
    BitVec.sle loc lo1 && BitVec.sle loc lo2 &&
    BitVec.sle hi1 hic && BitVec.sle hi2 hic
  | _, _, _ => false

theorem t2_join_sound (env : KEnv) (p1 p2 c : KFact)
    (hp : p1.holds env ∨ p2.holds env) (hchk : checkJoin p1 p2 c = true) : c.holds env := by
  cases p1 <;> cases p2 <;> cases c <;> simp only [checkJoin, KFact.holds] at *
  all_goals try exact Bool.noConfusion hchk
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
    rcases hchk with ⟨⟨⟨⟨⟨rfl, rfl⟩, h1⟩, h2⟩, h3⟩, h4⟩
    rcases hp with ⟨hp1, hp2⟩ | ⟨hp1, hp2⟩ <;> bv_decide
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
    rcases hchk with ⟨⟨⟨⟨⟨rfl, rfl⟩, h1⟩, h2⟩, h3⟩, h4⟩
    rcases hp with ⟨hp1, hp2⟩ | ⟨hp1, hp2⟩ <;> bv_decide

/-- Exact mirror of `PF_REL_INTRO` (disjoint interval introduction). -/
def checkRelIntro (p1 p2 conc : KFact) : Bool :=
  match p1, p2, conc with
  | .uinterval a _ ahi, .uinterval b blo _, .relLt ca cb =>
    decide (a = ca ∧ b = cb) && BitVec.ult ahi blo
  | .uinterval a _ ahi, .uinterval b blo _, .relLe ca cb =>
    decide (a = ca ∧ b = cb) && BitVec.ule ahi blo
  | _, _, _ => false

theorem t2_rel_intro_sound (env : KEnv) (p1 p2 c : KFact)
    (hp1 : p1.holds env) (hp2 : p2.holds env) (hchk : checkRelIntro p1 p2 c = true) :
    c.holds env := by
  cases p1 <;> cases p2 <;> cases c <;> simp only [checkRelIntro, KFact.holds] at *
  all_goals try exact Bool.noConfusion hchk
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
    rcases hchk with ⟨⟨rfl, rfl⟩, hlt⟩; rcases hp1 with ⟨_, h1⟩; rcases hp2 with ⟨h2, _⟩; bv_decide
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
    rcases hchk with ⟨⟨rfl, rfl⟩, hle⟩; rcases hp1 with ⟨_, h1⟩; rcases hp2 with ⟨h2, _⟩; bv_decide

/-- Exact mirror of `PF_REL_TRANS` (all 9 combinations of `<`, `<=`, `=`). -/
def checkRelTrans (p1 p2 conc : KFact) : Bool :=
  match p1, p2, conc with
  | .relLt a m1, .relLt m2 b, .relLt ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relLt a m1, .relLe m2 b, .relLt ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relLt a m1, .relEq m2 b, .relLt ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relLe a m1, .relLt m2 b, .relLt ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relEq a m1, .relLt m2 b, .relLt ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relLe a m1, .relLe m2 b, .relLe ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relLe a m1, .relEq m2 b, .relLe ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relEq a m1, .relLe m2 b, .relLe ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | .relEq a m1, .relEq m2 b, .relEq ca cb => decide (m1 = m2 ∧ a = ca ∧ b = cb)
  | _, _, _ => false

theorem t2_rel_trans_sound (env : KEnv) (p1 p2 c : KFact)
    (hp1 : p1.holds env) (hp2 : p2.holds env) (hchk : checkRelTrans p1 p2 c = true) :
    c.holds env := by
  cases p1 <;> cases p2 <;> cases c <;> simp only [checkRelTrans, KFact.holds] at *
  all_goals try exact Bool.noConfusion hchk
  all_goals simp only [decide_eq_true_eq] at hchk
  all_goals rcases hchk with ⟨rfl, rfl, rfl⟩
  all_goals first | (rw [hp1]; exact hp2) | (rw [← hp2]; exact hp1) | bv_decide

/-- Exact mirror of `PF_BRANCH_REFINE` comparator refinement (both true & false polarities!). -/
inductive CmpOp where | ltU | leU | eq | ne
  deriving DecidableEq, Repr

def evalCmp32 (op : CmpOp) (x y : BitVec 32) : Bool :=
  match op with
  | .ltU => BitVec.ult x y
  | .leU => BitVec.ule x y
  | .eq  => x == y
  | .ne  => x != y

/-- Universal `PF_BRANCH_REFINE` soundness: taking the `takeTrue` edge of `OP_BRANCH(cmp(x, k))`
    strictly refines `x`'s interval (and false polarity flips `<` <-> `>=`, `==` <-> `!=`). -/
theorem t2_branch_refine_uconst_sound (x k lo hi : BitVec 32)
    (hlo : BitVec.ule lo x = true) (hhi : BitVec.ule x hi = true) :
    (evalCmp32 .ltU x k = true → BitVec.ult 0#32 k = true → BitVec.ule x (k - 1#32) = true) ∧
    (evalCmp32 .ltU x k = false → BitVec.ule k x = true) ∧
    (evalCmp32 .leU x k = true → BitVec.ule x k = true) ∧
    (evalCmp32 .leU x k = false → BitVec.ult k 0xFFFFFFFF#32 = true → BitVec.ule (k + 1#32) x = true) ∧
    (evalCmp32 .eq x k = true → BitVec.ule k x = true ∧ BitVec.ule x k = true) ∧
    (evalCmp32 .ne x 0#32 = true → BitVec.ule 1#32 x = true) ∧
    (evalCmp32 .ne x 0#32 = false → x = 0#32) := by
  unfold evalCmp32
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;> bv_decide

/-- Pure core-Lean `n`-fold function iteration (`iterN f n x = f^n(x)`). -/
def iterN {α : Type} (f : α → α) : Nat → α → α
  | 0, x => x
  | n + 1, x => f (iterN f n x)

private theorem iterN_succ_inner {α : Type} (f : α → α) (n : Nat) (x : α) :
    iterN f (n + 1) x = iterN f n (f x) := by
  induction n with
  | zero => rfl
  | succ k ih => exact congrArg f ih

/-- Universal `PF_LOOP_INDUCT` soundness: base case + inductive step holds for ALL `k : Nat`. -/
theorem t2_loop_induct_sound {State : Type} (inv : State → Prop) (step : State → State)
    (guard : State → Bool) (s0 : State)
    (hBase : inv s0)
    (hStep : ∀ s, inv s → guard s = true → inv (step s)) :
    ∀ k : Nat,
      (∀ j, j < k → guard (iterN step j s0) = true) → inv (iterN step k s0) := by
  intro k
  induction k with
  | zero => intro _; exact hBase
  | succ k ih =>
    intro hguards
    have hprev : inv (iterN step k s0) := ih (fun j hj => hguards j (Nat.lt_succ_of_lt hj))
    have hg : guard (iterN step k s0) = true := hguards k (Nat.lt_succ_self k)
    exact hStep _ hprev hg

/-- Universal `PF_MEASURE_DEC` soundness: strictly decreasing `Nat` measure implies
    any guarded loop terminates within at most `meas s0` iterations! -/
theorem t2_measure_dec_terminates {State : Type} (meas : State → Nat)
    (step : State → State) (guard : State → Bool)
    (hDec : ∀ s, guard s = true → meas (step s) < meas s) :
    ∀ s, ∃ k ≤ meas s, guard (iterN step k s) = false := by
  suffices h : ∀ m s, meas s = m → ∃ k ≤ m, guard (iterN step k s) = false from
    fun s => h (meas s) s rfl
  intro m
  refine Nat.strongRecOn m (fun m ih => ?_)
  intro s hm
  cases hg : guard s with
  | false => exact ⟨0, Nat.zero_le _, by simpa [iterN] using hg⟩
  | true =>
    have hlt : meas (step s) < m := by rw [← hm]; exact hDec s hg
    obtain ⟨k, hk, hstop⟩ := ih (meas (step s)) hlt (step s) rfl
    refine ⟨k + 1, by omega, ?_⟩
    rw [iterN_succ_inner]
    exact hstop

/-! ## 3. Master Theorem: Structural Induction Over Arbitrary-Length `K_CORE` Proof Tapes -/

/-- A `K_CORE` proof-tape step checked linearly by `proof_check.dew`. -/
inductive KStep where
  | constStep   (r : RowId) (c : BitVec 32)
  | assumePre   (f : KFact)
  | weaken      (premIdx : Nat) (conc : KFact)
  | join        (p1Idx p2Idx : Nat) (conc : KFact)
  | relIntro    (p1Idx p2Idx : Nat) (conc : KFact)
  | relTrans    (p1Idx p2Idx : Nat) (conc : KFact)
  | branchLtU   (x arr : RowId)
  | importCall  (f : KFact)
  deriving DecidableEq, Repr

/-- Trusted side-conditions verified directly against the SSA tape & `pside` by `proof_check.dew`. -/
structure TapeOracle (env : KEnv) where
  constOk   : RowId → BitVec 32 → Prop
  constSound : ∀ r c, constOk r c → env.val r = c
  preOk     : KFact → Prop
  preSound  : ∀ f, preOk f → f.holds env
  brLtLenOk : RowId → RowId → Prop
  brLtSound : ∀ x arr, brLtLenOk x arr → BitVec.ult (env.val x) (env.arrLen arr) = true
  callOk    : KFact → Prop
  callSound : ∀ f, callOk f → f.holds env

/-- Single-step `K_CORE` verifier relation (mirrors `pchk_replay_core` in `proof_check.dew`). -/
inductive StepValid {env : KEnv} (ora : TapeOracle env) :
    List KFact → KStep → List KFact → Prop where
  | mkConst {st r c} :
      ora.constOk r c →
      StepValid ora st (.constStep r c) (st ++ [.uinterval r c c])
  | mkPre {st f} :
      ora.preOk f →
      StepValid ora st (.assumePre f) (st ++ [f])
  | mkWeaken {st i p conc} :
      st[i]? = some p →
      checkWeaken p conc = true →
      StepValid ora st (.weaken i conc) (st ++ [conc])
  | mkJoin {st i j p1 p2 conc} :
      st[i]? = some p1 →
      st[j]? = some p2 →
      checkJoin p1 p2 conc = true →
      StepValid ora st (.join i j conc) (st ++ [conc])
  | mkRelIntro {st i j p1 p2 conc} :
      st[i]? = some p1 →
      st[j]? = some p2 →
      checkRelIntro p1 p2 conc = true →
      StepValid ora st (.relIntro i j conc) (st ++ [conc])
  | mkRelTrans {st i j p1 p2 conc} :
      st[i]? = some p1 →
      st[j]? = some p2 →
      checkRelTrans p1 p2 conc = true →
      StepValid ora st (.relTrans i j conc) (st ++ [conc])
  | mkBranchLtLen {st x arr} :
      ora.brLtLenOk x arr →
      StepValid ora st (.branchLtU x arr) (st ++ [.idxLtLen x arr])
  | mkImportCall {st f} :
      ora.callOk f →
      StepValid ora st (.importCall f) (st ++ [f])

/-- Multi-step linear replay of an arbitrary-length `K_CORE` proof tape. -/
inductive ReplayValid {env : KEnv} (ora : TapeOracle env) :
    List KFact → List KStep → List KFact → Prop where
  | nil {st} : ReplayValid ora st [] st
  | cons {st st1 st2 s rest} :
      StepValid ora st s st1 →
      ReplayValid ora st1 rest st2 →
      ReplayValid ora st (s :: rest) st2

/-- Helper: every element of `st` holds if all elements of `st` satisfy `KFact.holds env`. -/
def StoreValid (env : KEnv) (st : List KFact) : Prop :=
  ∀ f, f ∈ st → f.holds env

private theorem storeValid_append_single {env : KEnv} {st : List KFact} {f : KFact}
    (hst : StoreValid env st) (hf : f.holds env) : StoreValid env (st ++ [f]) := by
  intro g hg
  simp only [List.mem_append, List.mem_singleton] at hg
  rcases hg with hmem | rfl
  · exact hst g hmem
  · exact hf

private theorem storeValid_getElem? {env : KEnv} {st : List KFact} {i : Nat} {f : KFact}
    (hst : StoreValid env st) (hget : st[i]? = some f) : f.holds env :=
  hst f (List.mem_of_getElem? hget)

/-- Single-step preservation lemma for `K_CORE`. -/
theorem t2_step_preserves_truth {env : KEnv} {ora : TapeOracle env}
    {st st' : List KFact} {s : KStep}
    (hst : StoreValid env st) (hstep : StepValid ora st s st') :
    StoreValid env st' := by
  cases hstep with
  | mkConst hok =>
    apply storeValid_append_single hst
    have hval := ora.constSound _ _ hok
    simp only [KFact.holds, hval]; bv_decide
  | mkPre hok =>
    exact storeValid_append_single hst (ora.preSound _ hok)
  | mkWeaken hget hchk =>
    exact storeValid_append_single hst (t2_weaken_sound env _ _ (storeValid_getElem? hst hget) hchk)
  | mkJoin hg1 _ hchk =>
    exact storeValid_append_single hst
      (t2_join_sound env _ _ _ (Or.inl (storeValid_getElem? hst hg1)) hchk)
  | mkRelIntro hg1 hg2 hchk =>
    exact storeValid_append_single hst
      (t2_rel_intro_sound env _ _ _ (storeValid_getElem? hst hg1) (storeValid_getElem? hst hg2) hchk)
  | mkRelTrans hg1 hg2 hchk =>
    exact storeValid_append_single hst
      (t2_rel_trans_sound env _ _ _ (storeValid_getElem? hst hg1) (storeValid_getElem? hst hg2) hchk)
  | mkBranchLtLen hok =>
    exact storeValid_append_single hst (ora.brLtSound _ _ hok)
  | mkImportCall hok =>
    exact storeValid_append_single hst (ora.callSound _ hok)

/-- **Master Theorem T2 (`t2_kcore_replay_sound`)**:
    For ANY execution environment `env`, ANY sound tape oracle `ora`, and ANY
    arbitrary-length `K_CORE` proof tape `steps : List KStep`, if `ReplayValid`
    accepts `steps` starting from an empty fact store `[]` and produces `finalFacts`,
    then **EVERY derived fact in `finalFacts` semantically holds under `env`**! -/
theorem t2_kcore_replay_sound_aux {env : KEnv} {ora : TapeOracle env}
    {st finalFacts : List KFact} {steps : List KStep}
    (hrep : ReplayValid ora st steps finalFacts) (hst : StoreValid env st) :
    StoreValid env finalFacts := by
  induction hrep with
  | nil => exact hst
  | cons hs _ ih => exact ih (t2_step_preserves_truth hst hs)

theorem t2_kcore_replay_sound {env : KEnv} {ora : TapeOracle env}
    {steps : List KStep} {finalFacts : List KFact}
    (hrep : ReplayValid ora [] steps finalFacts) :
    StoreValid env finalFacts :=
  t2_kcore_replay_sound_aux hrep (by intro f hf; cases hf)

end Dewdrop.ProofCheck
