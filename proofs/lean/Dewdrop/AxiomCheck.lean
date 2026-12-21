import Dewdrop.EvalSemantics
import Dewdrop.ProofCheck
import Dewdrop.LoweringRefinement

/-!
# Dewdrop Lean 4 Automated Axiom Audit

Prints the exact axiom dependencies of every top-level theorem across
`EvalSemantics`, `ProofCheck`, and `LoweringRefinement`.
Verified by `scripts/check_lean_proofs.py` to guarantee ZERO `sorryAx`
and ZERO user-declared axioms.
-/

-- T1: Universal Bit-Vector Semantics & Memory-Safety Soundness
#print axioms Dewdrop.EvalSemantics.t1_outcome_partition_universal
#print axioms Dewdrop.EvalSemantics.t1_maskInt_canonical
#print axioms Dewdrop.EvalSemantics.t1_evalBinOp_never_stuck
#print axioms Dewdrop.EvalSemantics.t1_evalBinOp_preserves_canonical
#print axioms Dewdrop.EvalSemantics.t1_div_exact_trap_law
#print axioms Dewdrop.EvalSemantics.t1_signed_rem_min_neg1_ok
#print axioms Dewdrop.EvalSemantics.t1_evalNeg_preserves_canonical
#print axioms Dewdrop.EvalSemantics.t1_evalCast_preserves_canonical
#print axioms Dewdrop.EvalSemantics.t1_cast_i8_to_i32_bounds
#print axioms Dewdrop.EvalSemantics.t1_cast_i16_to_i32_bounds
#print axioms Dewdrop.EvalSemantics.t1_f64_to_i32_checked_sound
#print axioms Dewdrop.EvalSemantics.t1_f64_to_i32_sat_sound
#print axioms Dewdrop.EvalSemantics.t1_m1_nextGen_distinct_and_nonzero
#print axioms Dewdrop.EvalSemantics.t1_m1_alloc_deref_ok
#print axioms Dewdrop.EvalSemantics.t1_m1_reclaim_sound
#print axioms Dewdrop.EvalSemantics.t1_m1_aba_non_aliasing
#print axioms Dewdrop.EvalSemantics.t1_m2_arr_get_exact_bounds
#print axioms Dewdrop.EvalSemantics.t1_m2_arr_truncate_sound
#print axioms Dewdrop.EvalSemantics.t1_m3_enum_match_sound
#print axioms Dewdrop.EvalSemantics.t1_m4_recursion_depth_guard
#print axioms Dewdrop.EvalSemantics.t1_m6_arena_immutability
#print axioms Dewdrop.EvalSemantics.t1_m8_spawn_disjoint_ranges

-- T2: Independent External Proof of `proof_check.dew` (`K_CORE`) Soundness
#print axioms Dewdrop.ProofCheck.t2_bitmaskCover32_ge
#print axioms Dewdrop.ProofCheck.t2_arith_uadd32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_usub32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_umul32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_udiv32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_urem32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_uand32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_uor32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_uxor32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_ushr32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_ushl32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_sadd32_sound
#print axioms Dewdrop.ProofCheck.t2_arith_ssub32_sound
#print axioms Dewdrop.ProofCheck.t2_rel_arith32_sound
#print axioms Dewdrop.ProofCheck.t2_rel_arith64_sound
#print axioms Dewdrop.ProofCheck.t2_weaken_sound
#print axioms Dewdrop.ProofCheck.t2_join_sound
#print axioms Dewdrop.ProofCheck.t2_rel_intro_sound
#print axioms Dewdrop.ProofCheck.t2_rel_trans_sound
#print axioms Dewdrop.ProofCheck.t2_branch_refine_uconst_sound
#print axioms Dewdrop.ProofCheck.t2_loop_induct_sound
#print axioms Dewdrop.ProofCheck.t2_measure_dec_terminates
#print axioms Dewdrop.ProofCheck.t2_kcore_replay_sound

-- T3 + A4: Universal Lowering Refinement, Pass D, Unbounded Loop/Divergence Bisimulation, 4-ISA & SIMD
#print axioms Dewdrop.LoweringRefinement.t3_alg_identities_64
#print axioms Dewdrop.LoweringRefinement.t3_rep_rel_binop_universal
#print axioms Dewdrop.LoweringRefinement.t3_unary_neg_refines_sub_zero
#print axioms Dewdrop.LoweringRefinement.t3_passD_guard_zero_elision_sound
#print axioms Dewdrop.LoweringRefinement.t3_passD_guard_div_ovf_elision_sound
#print axioms Dewdrop.LoweringRefinement.t3_passD_guard_bounds_elision_sound
#print axioms Dewdrop.LoweringRefinement.t3_pow_sq_loop_refines_spec
#print axioms Dewdrop.LoweringRefinement.a4_unbounded_loop_lockstep
#print axioms Dewdrop.LoweringRefinement.a4_terminating_loop_exact_equivalence
#print axioms Dewdrop.LoweringRefinement.a4_diverging_loop_exact_equivalence
#print axioms Dewdrop.LoweringRefinement.t3_4isa_scalar_refinement_universal
#print axioms Dewdrop.LoweringRefinement.t3_vec_plan_4lane_universal
