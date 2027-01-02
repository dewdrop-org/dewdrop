#!/usr/bin/env python3
"""End-to-end verification suite for Dewdrop's native Lean 4 frontend & prover."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent

BUNDLED_STDLIB_LEAN = [
    "stdlib/lean/Init/Prelude.lean",
    "stdlib/lean/Init/Core.lean",
    "stdlib/lean/Init/Logic.lean",
    "stdlib/lean/Init/Classical.lean",
    "stdlib/lean/Init/Coe.lean",
    "stdlib/lean/Init/Notation.lean",
    "stdlib/lean/Init/SimpLemmas.lean",
    "stdlib/lean/Init/WF.lean",
    "stdlib/lean/Init/ByCases.lean",
    "stdlib/lean/Init/PropLemmas.lean",
    "stdlib/lean/Init/Data/Bool.lean",
    "stdlib/lean/Init/Data/Nat.lean",
    "stdlib/lean/Init/Data/Nat/Lemmas.lean",
    "stdlib/lean/Init/Data/Int.lean",
    "stdlib/lean/Init/Data/UInt.lean",
    "stdlib/lean/Init/Data/BitVec.lean",
    "stdlib/lean/Init/Data/Char.lean",
    "stdlib/lean/Init/Data/Float.lean",
    "stdlib/lean/Init/Data/ByteArray.lean",
    "stdlib/lean/Init/Data/Fin.lean",
    "stdlib/lean/Init/Data/Subtype.lean",
    "stdlib/lean/Init/Data/Range.lean",
    "stdlib/lean/Init/Data/Ord.lean",
    "stdlib/lean/Init/Data/Hashable.lean",
    "stdlib/lean/Init/Data/List.lean",
    "stdlib/lean/Init/Data/List/Lemmas.lean",
    "stdlib/lean/Init/Data/Array.lean",
    "stdlib/lean/Init/Data/Option.lean",
    "stdlib/lean/Init/Data/Prod.lean",
    "stdlib/lean/Init/Data/Sum.lean",
    "stdlib/lean/Init/Data/String.lean",
    "stdlib/lean/Init/Control/Monad.lean",
    "stdlib/lean/Init/Control/Except.lean",
    "stdlib/lean/Init/Control/State.lean",
    "stdlib/lean/Init/Control/Reader.lean",
    "stdlib/lean/Init/Control/Id.lean",
    "stdlib/lean/Std/Data/HashMap.lean",
    "stdlib/lean/Std/Data/RBMap.lean",
    "stdlib/lean/Std/Data/DHashMap.lean",
    "stdlib/lean/Std/Data/TreeMap.lean",
    "stdlib/lean/Std/Data/HashSet.lean",
    "stdlib/lean/Lean/Environment.lean",
    "stdlib/lean/Lean/Meta.lean",
    "stdlib/lean/Lean/Expr.lean",
    "stdlib/lean/Lean/Elab/Tactic.lean",
    "stdlib/lean/Lean.lean",
    "stdlib/lean/Init.lean",
]

REQUIRED_POSITIVE_FIXTURES = [
    ("fixtures/lean/cp3_expr_types.lean", None),
    ("fixtures/lean/cp4_decls_match.lean", None),
    ("fixtures/lean/cp5_prelude_imports.lean", 42),
    ("fixtures/lean/cp6_subtypes_do.lean", 0),
    ("fixtures/lean/cp7_tactic_engine.lean", None),
    ("fixtures/lean/cp8_automation.lean", None),
    ("fixtures/lean/cp9_bv_decide_sat.lean", None),
    ("fixtures/lean/cp10_kcore_certs.lean", None),
    ("fixtures/lean/cp15_cic_dependent_elab.lean", None),
    ("fixtures/lean/cp16_phase2_cic_tc.lean", 0),
    ("fixtures/lean/cp17_phase3_exec.lean", 0),
    ("fixtures/lean/cp18_phase4_tactics.lean", None),
    ("fixtures/lean/cp19_phase5_macros_meta.lean", 0),
    ("fixtures/lean/cp20_phase6_lake_mathlib.lean", 0),
    ("fixtures/lean/cp21_wave7_elab_unify.lean", 0),
    ("fixtures/lean/cp22_wave8_kernel_complete.lean", 0),
    ("fixtures/lean/cp23_wave9_typeclasses.lean", 0),
    ("fixtures/lean/cp24_wave10_exec_runtime.lean", 0),
    ("fixtures/lean/cp25_wave11_meta_tactics.lean", 0),
    ("fixtures/lean/cp26_wave13_metam_expr_multiidx.lean", None),
    ("fixtures/lean/cp27_module_public.lean", None),
    ("fixtures/lean/issue254_type_ctor_terms.lean", None),
    ("fixtures/lean/issue255_pipe_left.lean", 0),
    ("fixtures/lean/issue256_hkt.lean", None),
    ("fixtures/lean/issue258_list_literals.lean", 0),
    ("fixtures/lean/issue259_namespaces.lean", 0),
    ("fixtures/lean/issue260_string_return_type.lean", 0),
    ("fixtures/lean/wave_a_scoping_pos.lean", 0),
    ("fixtures/lean/wave_a_struct_where_pos.lean", 0),
    ("fixtures/lean/wave_a_decls_modifiers_pos.lean", 0),
    ("fixtures/lean/wave_b_arrows_universes.lean", 0),
    ("fixtures/lean/wave_b_type_forms.lean", 0),
    ("fixtures/lean/wave_b_typeclasses.lean", 0),
    ("fixtures/lean/wave_d_pattern_completeness.lean", 0),
    ("fixtures/lean/wave_e_layer10_parity.lean", None),
    ("fixtures/lean/wave_e_cic_parity.lean", None),
    ("fixtures/lean/lake_demo/src/Main.lean", 0),
    ("fixtures/lean/wave_c_lists_lambdas_ops.lean", 0),
    ("fixtures/lean/wave_c_ctors_do_destr.lean", 0),
    ("fixtures/lean/wave_c_stdlib_strings_proofs.lean", 0),
    ("fixtures/lean/wave_integration_traps.lean", 0),
    ("fixtures/lean/wave_proof_reclaim_notations.lean", None),
    ("fixtures/lean/wave6_realworld_cic_proofs.lean", None),
    ("fixtures/lean/wave7_realworld_mathlib_proofs.lean", None),
    ("fixtures/lean/wave8_mathlib_relator_nat_pat_proofs.lean", None),
    ("fixtures/lean/wave9_store_refinement_list_decidable.lean", None),
    ("fixtures/lean/wave10_ite_subst_list_mem_derive_deceq.lean", None),
    ("fixtures/lean/wave11_nat_cmp_kstep_refine_destruct.lean", None),
    ("fixtures/lean/wave12_nat_fin_dec_change_caseson_rw.lean", None),
    ("fixtures/lean/b02_trailing_tactics_pos.lean", None),
    ("fixtures/lean/b03_bool_num_pos.lean", 0),
    ("fixtures/lean/b03_ofnat_pos.lean", None),
    ("fixtures/lean/b03_abbrev_chain_250_pos.lean", None),
]

OPTIONAL_POSITIVE_FIXTURES = [
    ("fixtures/lean/cp11_typeclasses.lean", None),
    ("fixtures/lean/cp12_dependent_cic.lean", None),
    ("fixtures/lean/cp13_unify_notations.lean", None),
    ("fixtures/lean/cp14_doppio_soundness.lean", None),
]

REQUIRED_NEGATIVE_FIXTURES = [
    ("fixtures/lean/cp7_neg_unsolved.lean", 4),
    ("fixtures/lean/cp8_neg_false.lean", 4),
    ("fixtures/lean/cp9_neg_bv_false.lean", 4),
    ("fixtures/lean/cp14_neg_sorry.lean", 4),
    ("fixtures/lean/cp14_neg_forged_axiom.lean", 4),
    ("fixtures/lean/cp14_neg_forged_arith.lean", 4),
    ("fixtures/lean/cp14_neg_bmc_cex.lean", 4),
    ("fixtures/lean/cp14_neg_nonterm_gcd.lean", 4),
    ("fixtures/lean/cp14_neg_bad_have.lean", 4),
    ("fixtures/lean/cp14_neg_oob_array.lean", 4),
    ("fixtures/lean/cp14_neg_bad_subtype.lean", 4),
    ("fixtures/lean/cp14_neg_forged_ring.lean", 4),
    ("fixtures/lean/cp14_neg_forged_bv.lean", 4),
    ("fixtures/lean/cp14_neg_forged_decide.lean", 4),
    ("fixtures/lean/cp15_neg_indirect_nonpos.lean", 4),
    ("fixtures/lean/cp15_neg_type_in_type.lean", 4),
    ("fixtures/lean/cp15_neg_ctor_universe.lean", 4),
    ("fixtures/lean/cp15_neg_ill_typed_proof.lean", 4),
    ("fixtures/lean/cp15_neg_bad_rfl.lean", 4),
    ("fixtures/lean/cp15_neg_bad_even.lean", 4),
    ("fixtures/lean/cp15_neg_prop_large_elim.lean", 4),
    ("fixtures/lean/cp16_neg_bad_quot.lean", 4),
    ("fixtures/lean/cp16_neg_3uparam_arity.lean", 4),
    ("fixtures/lean/cp18_neg_bad_rw.lean", 4),
    ("fixtures/lean/cp18_neg_bad_exact.lean", 4),
    ("fixtures/lean/cp19_neg_forged_elab.lean", 4),
    ("fixtures/lean/cp19_neg_throw_elab.lean", 4),
    ("fixtures/lean/cp19_neg_bad_check.lean", 4),
    ("fixtures/lean/cp19_neg_bad_guard.lean", 4),
    ("fixtures/lean/cp21_neg_bad_eq_arms.lean", 4),
    ("fixtures/lean/cp22_neg_nested_contra.lean", 4),
    ("fixtures/lean/cp22_neg_mutual_nonpos.lean", 4),
    ("fixtures/lean/cp22_neg_opaque_unfold.lean", 4),
    ("fixtures/lean/cp23_neg_tc_cycle.lean", 4),
    ("fixtures/lean/cp25_neg_check_failure_ok.lean", 4),
    ("fixtures/lean/cp25_neg_bad_nomatch.lean", 4),
    ("fixtures/lean/cp26_neg_meta_check_bad.lean", 4),
    ("fixtures/lean/cp27_neg_bad_exacts.lean", 4),
    ("fixtures/lean/cp27_neg_bad_multiidx_ctor.lean", 4),
    ("fixtures/lean/issue254_neg_bad_type_term.lean", 4),
    ("fixtures/lean/issue254_neg_int_for_type.lean", 4),
    ("fixtures/lean/issue255_neg_pipe_left.lean", 4),
    ("fixtures/lean/issue256_neg_hkt.lean", 4),
    ("fixtures/lean/issue256_neg_hkt_arity.lean", 4),
    ("fixtures/lean/issue258_neg_bad_type.lean", 4),
    ("fixtures/lean/issue258_neg_mixed_elems.lean", 4),
    ("fixtures/lean/issue259_neg_dup_same_ns.lean", 1),
    ("fixtures/lean/issue259_neg_dup_reopen.lean", 1),
    ("fixtures/lean/issue259_neg_dup_dotted.lean", 1),
    ("fixtures/lean/issue260_neg_string_return_mismatch.lean", 4),
    ("fixtures/lean/wave_a_neg_def_sorry.lean", 4),
    ("fixtures/lean/wave_a_neg_val_axiom.lean", 4),
    ("fixtures/lean/wave_a_neg_attr_irreducible.lean", 4),
    ("fixtures/lean/wave_a_neg_struct_where_bad_field.lean", 4),
    ("fixtures/lean/wave_a_neg_scoped_open_leak.lean", 4),
    ("fixtures/lean/wave_a_neg_scoped_var_leak.lean", 4),
    ("fixtures/lean/wave_b_neg_bad_arrow.lean", 4),
    ("fixtures/lean/wave_b_neg_bad_sigma.lean", 4),
    ("fixtures/lean/wave_b_neg_bad_proj.lean", 4),
    ("fixtures/lean/wave_c_neg_false_suffices.lean", 4),
    ("fixtures/lean/wave_c_neg_reachable_nomatch.lean", 4),
    ("fixtures/lean/wave_c_neg_false_bounded_quant.lean", 4),
    ("fixtures/lean/wave_c_neg_unknown_at.lean", 4),
    ("fixtures/lean/wave_d_neg_nonexhaustive_or.lean", 4),
    ("fixtures/lean/wave_d_neg_nonexhaustive_list.lean", 4),
    ("fixtures/lean/wave_d_neg_nonexhaustive_string.lean", 4),
    ("fixtures/lean/wave_d_neg_unknown_struct_field.lean", 4),
    ("fixtures/lean/wave_e_neg_rwa.lean", 4),
    ("fixtures/lean/wave_e_neg_simpa.lean", 4),
    ("fixtures/lean/wave_e_neg_done.lean", 4),
    ("fixtures/lean/wave_e_neg_done_l10.lean", 4),
    ("fixtures/lean/wave_e_neg_subst.lean", 4),
    ("fixtures/lean/wave_e_neg_contrapose.lean", 4),
    ("fixtures/lean/wave_e_neg_congr.lean", 4),
    ("fixtures/lean/wave_e_neg_fin_cases.lean", 4),
    ("fixtures/lean/wave_e_neg_native_decide.lean", 4),
    ("fixtures/lean/wave_e_neg_generalize.lean", 4),
    ("fixtures/lean/wave_e_neg_interval_unbounded.lean", 4),
    ("fixtures/lean/wave_neg_bad_ind_univ.lean", 4),
    ("fixtures/lean/wave9_neg_false_decide.lean", 4),
    ("fixtures/lean/wave9_neg_standalone_decide.lean", 4),
    ("fixtures/lean/wave10_neg_false_bex_ball.lean", 4),
    ("fixtures/lean/wave10_neg_false_bex.lean", 4),
    ("fixtures/lean/wave10_neg_false_ball.lean", 4),
    ("fixtures/lean/wave11_neg_false_inline_decide.lean", 4),
    ("fixtures/lean/wave12_neg_ho_prop_theorem.lean", 4),
    ("fixtures/lean/wave12_neg_change_wildcard.lean", 4),
    ("fixtures/lean/wave12_neg_seq_branch_no_trap.lean", 4),
    ("fixtures/lean/b02_neg_trailing_rfl.lean", 4),
    ("fixtures/lean/b02_neg_trailing_sorry.lean", 4),
    ("fixtures/lean/b02_neg_trailing_bogus.lean", 4),
    ("fixtures/lean/b02_neg_trailing_multiline.lean", 4),
    ("fixtures/lean/b02_neg_trailing_parens.lean", 4),
    ("fixtures/lean/b02_neg_trailing_brace.lean", 4),
    ("fixtures/lean/b02_neg_trailing_omega.lean", 4),
    ("fixtures/lean/b02_neg_simp_trailing_rfl.lean", 4),
    ("fixtures/lean/b02_neg_simp_trailing_simp.lean", 4),
    ("fixtures/lean/b02_neg_simp_trailing_omega.lean", 4),
    ("fixtures/lean/b02_neg_trailing_any_goals.lean", 4),
    ("fixtures/lean/b02_neg_trailing_first.lean", 4),
    ("fixtures/lean/b02_neg_trailing_after_64_done.lean", 4),
    ("fixtures/lean/b02_neg_trailing_bullet_done.lean", 4),
    ("fixtures/lean/b02_neg_trailing_bullet_skip.lean", 4),
    ("fixtures/lean/b02_neg_trailing_bullet_try.lean", 4),
    ("fixtures/lean/b02_neg_trailing_bare_bullet.lean", 4),
    ("fixtures/lean/b02_neg_trailing_1024_cap_try_rfl.lean", 4),
    ("fixtures/lean/b03_neg_bool_from_int_lit.lean", 4),
    ("fixtures/lean/b03_neg_bool_from_zero.lean", 4),
    ("fixtures/lean/b03_neg_int_from_bool.lean", 4),
    ("fixtures/lean/b03_neg_nat_from_bool.lean", 4),
    ("fixtures/lean/b03_neg_bool_from_int_asc.lean", 4),
    ("fixtures/lean/b03_neg_int_from_bool_asc.lean", 4),
    ("fixtures/lean/b03_neg_bool_add_int.lean", 4),
    ("fixtures/lean/b03_neg_int_and_int.lean", 4),
    ("fixtures/lean/b03_neg_if_int_cond.lean", 4),
    ("fixtures/lean/b03_neg_bool_param_to_int.lean", 4),
    ("fixtures/lean/b03_neg_int_param_to_bool.lean", 4),
    ("fixtures/lean/b03_neg_eq_bool_int.lean", 4),
    ("fixtures/lean/b03_neg_uint_from_bool.lean", 4),
    ("fixtures/lean/b03_neg_not_int.lean", 4),
    ("fixtures/lean/b03_neg_beq_bool_int.lean", 4),
    ("fixtures/lean/b03_neg_call_arg_mismatch.lean", 4),
    ("fixtures/lean/b03_neg_abbrev_bool.lean", 4),
    ("fixtures/lean/b03_neg_abbrev_int.lean", 4),
    ("fixtures/lean/b03_neg_shadow_true_to_bool.lean", 4),
    ("fixtures/lean/b03_neg_match_inline_mixed.lean", 4),
    ("fixtures/lean/b03_neg_match_unannotated_mixed.lean", 4),
    ("fixtures/lean/b03_neg_curried_call_mismatch.lean", 4),
    ("fixtures/lean/b03_neg_implicit_param_mismatch.lean", 4),
    ("fixtures/lean/b03_neg_inferred_def_bool_to_nat.lean", 4),
    ("fixtures/lean/b03_neg_do_return_io_bool.lean", 4),
    ("fixtures/lean/b03_neg_do_unless_body.lean", 4),
    ("fixtures/lean/b03_neg_deep_abbrev_chain.lean", 4),
    ("fixtures/lean/b03_neg_ofnat_bool_wrong_lit.lean", 4),
    ("fixtures/lean/b03_neg_ofnat_bool_before_decl.lean", 4),
    ("fixtures/lean/b03_neg_abbrev_chain_16.lean", 4),
    ("fixtures/lean/b03_neg_abbrev_chain_65.lean", 4),
    ("fixtures/lean/b03_neg_abbrev_chain_256.lean", 4),
    ("fixtures/lean/b03_neg_ofnat_paren_wrong_lit.lean", 4),
    ("fixtures/lean/b03_neg_local_instance_after_end.lean", 4),
]

OPTIONAL_NEGATIVE_FIXTURES = [
    ("fixtures/lean/cp12_neg_unsound_cic.lean", None),
    ("fixtures/lean/cp13_neg_elab.lean", None),
    ("fixtures/lean/cp14_neg_neg_positivity.lean", None),
]

FORMAL_BENCH_LEAN_POSITIVE = [
    "benchmarks/formal/lean/01_clamp_bounds.lean",
    "benchmarks/formal/lean/02_checked_div_safety.lean",
    "benchmarks/formal/lean/03_minmax_relational.lean",
    "benchmarks/formal/lean/04_array_sum_loop.lean",
    "benchmarks/formal/lean/05_find_first_loop.lean",
    "benchmarks/formal/lean/06_gcd_termination.lean",
    "benchmarks/formal/lean/07_bmc_ascii_disjoint.lean",
    "benchmarks/formal/lean/08_bmc_bitmask_cover.lean",
    "benchmarks/formal/lean/09_concrete_fib_proof.lean",
    "benchmarks/formal/lean/11_abs_diff_bounds.lean",
    "benchmarks/formal/lean/12_ring_poly_identity.lean",
    "benchmarks/formal/lean/13_bv_xor_swap.lean",
    "benchmarks/formal/lean/14_binary_search_bounds.lean",
    "benchmarks/formal/lean/15_bmc_popcount_bound.lean",
    "benchmarks/formal/lean/16_concrete_gcd_lcm.lean",
]

FORMAL_BENCH_LEAN_NEGATIVE = [
    "benchmarks/formal/lean/10_neg_bad_postcondition.lean",
    "benchmarks/formal/lean/17_neg_overflow_midpoint.lean",
    "benchmarks/formal/lean/18_neg_oob_index.lean",
]

CORPUS_PROOFS = [
    ("fixtures/lean/corpus/01_nat_induction_add_comm.lean", None),
    ("fixtures/lean/corpus/02_nat_induction_mul_distrib.lean", None),
    ("fixtures/lean/corpus/03_even_odd_inductive_family.lean", None),
    ("fixtures/lean/corpus/04_indexed_vec_append.lean", None),
    ("fixtures/lean/corpus/05_quotient_setoid_funext.lean", None),
    ("fixtures/lean/corpus/06_universe_polymorphic_category.lean", None),
    ("fixtures/lean/corpus/07_intuitionistic_logic_tautologies.lean", None),
    ("fixtures/lean/corpus/08_church_numerals_dependent.lean", None),
    ("fixtures/lean/corpus/09_leibniz_equality_transport.lean", None),
    ("fixtures/lean/corpus/10_gauss_sum_binomial_rings.lean", None),
    ("fixtures/lean/corpus/11_cauchy_schwarz_amgm_inequalities.lean", None),
    ("fixtures/lean/corpus/12_bitvec_crypto_identities.lean", None),
    ("fixtures/lean/corpus/13_binary_search_invariants.lean", None),
    ("fixtures/lean/corpus/14_euclid_gcd_termination.lean", None),
    ("fixtures/lean/corpus/15_sorting_partition_invariants.lean", None),
    ("fixtures/lean/corpus/16_hashmap_spec_algebra.lean", None),
    ("fixtures/lean/corpus/17_subtype_fin_refinements.lean", None),
    ("fixtures/lean/corpus/18_typeclass_monoid_semiring.lean", 0),
    ("fixtures/lean/corpus/19_metaprogramming_custom_prover.lean", None),
    ("fixtures/lean/corpus/20_conv_rewrite_chains.lean", None),
    ("fixtures/lean/corpus/21_boolean_sat_decidability.lean", None),
    ("fixtures/lean/corpus/22_list_map_append_algebra.lean", None),
    ("fixtures/lean/corpus/23_state_machine_safety.lean", None),
    ("fixtures/lean/corpus/24_fixed_point_combinators_exec.lean", 0),
    ("fixtures/lean/corpus/25_peano_axioms_pa3_pa4.lean", None),
    ("fixtures/lean/corpus/26_classical_logic_peirce_drinker.lean", None),
    ("fixtures/lean/corpus/27_existential_skolem_witnesses.lean", None),
    ("fixtures/lean/corpus/28_nested_rosetree_induction.lean", None),
    ("fixtures/lean/corpus/29_mutual_even_odd_parity.lean", None),
    ("fixtures/lean/corpus/30_slg_typeclass_hierarchy.lean", 0),
    ("fixtures/lean/corpus/31_opaque_abstraction_barriers.lean", None),
    ("fixtures/lean/corpus/32_list_option_injectivity_algebra.lean", None),
    ("fixtures/lean/corpus/33_monad_do_effects_and_let_rec.lean", 0),
    ("fixtures/lean/corpus/34_dependent_higher_order_polymorphism.lean", None),
    ("fixtures/lean/corpus/35_metam_tacticm_custom_automation.lean", None),
    ("fixtures/lean/corpus/36_calc_and_rwa_algebraic_chains.lean", None),
    ("fixtures/lean/corpus/37_number_theory_divisibility_modular.lean", None),
    ("fixtures/lean/corpus/38_graph_reachability_order_theory.lean", None),
    ("fixtures/lean/corpus/39_bitvec_aes_crc_invariants.lean", None),
    ("fixtures/lean/corpus/40_conformance_mega_capstone.lean", 0),
    ("fixtures/lean/corpus/41_multi_index_rtc_confluence.lean", None),
    ("fixtures/lean/corpus/42_multi_index_bigstep_semantics.lean", None),
    ("fixtures/lean/corpus/43_metam_expr_equality_suite.lean", None),
    ("fixtures/lean/corpus/44_qq_typed_quotations_macros.lean", None),
    ("fixtures/lean/corpus/45_mathlib_push_neg_contrapose.lean", None),
    ("fixtures/lean/corpus/46_classical_drinker_and_choice.lean", None),
    ("fixtures/lean/corpus/47_monad_transformers_laws.lean", None),
    ("fixtures/lean/corpus/48_dependent_vec_head_tail.lean", None),
    ("fixtures/lean/corpus/49_acc_well_founded_order.lean", None),
    ("fixtures/lean/corpus/50_algebra_lagrange_quadruple.lean", None),
    ("fixtures/lean/corpus/51_quotient_funext_setoid.lean", None),
    ("fixtures/lean/corpus/52_universe_poly_bifunctor.lean", None),
    ("fixtures/lean/corpus/53_nested_mutual_trees_exec.lean", 0),
    ("fixtures/lean/corpus/54_slg_infer_instance_diamond.lean", None),
    ("fixtures/lean/corpus/55_bitvec_overflow_safe_arith.lean", None),
    ("fixtures/lean/corpus/56_refinement_fin_ringbuffer.lean", None),
    ("fixtures/lean/corpus/57_induction_generalizing_list.lean", None),
    ("fixtures/lean/corpus/58_custom_syntax_pratt_macros.lean", None),
    ("fixtures/lean/corpus/59_full_do_try_catch_loops_exec.lean", 0),
    ("fixtures/lean/corpus/60_full_lean4_grand_finale.lean", 0),
]

INTEROP_PAIRS = [
    (
        "lean->dew (forward)",
        ["fixtures/lean/interop_lean_defs.lean", "fixtures/lean/interop_dew_consumer.dew"],
    ),
    (
        "lean->dew (reversed)",
        ["fixtures/lean/interop_dew_consumer.dew", "fixtures/lean/interop_lean_defs.lean"],
    ),
    (
        "dew->lean (forward)",
        ["fixtures/lean/interop_dew_defs.dew", "fixtures/lean/interop_lean_consumer.lean"],
    ),
    (
        "dew->lean (reversed)",
        ["fixtures/lean/interop_lean_consumer.lean", "fixtures/lean/interop_dew_defs.dew"],
    ),
]


def _build_synthetic_v4_olean(base_addr: int, *, include_custom_axiom: bool = False) -> bytes:
    """Build a minimal valid Lean 4.37+ v4 compacted-region .olean (104-byte header)."""
    import struct

    buf = bytearray(104)
    buf[0:5] = b"olean"
    buf[5] = 4  # format version 4
    buf[6] = 1  # uses_gmp
    ver_bytes = b"4.37.1"
    buf[7 : 7 + len(ver_bytes)] = ver_bytes
    githash = b"0" * 40
    buf[40:80] = githash
    struct.pack_into("<Q", buf, 80, base_addr)

    def align8() -> int:
        while len(buf) % 8 != 0:
            buf.append(0)
        return base_addr + len(buf)

    def mk_obj(tag: int, fields: list[int]) -> int:
        ptr = align8()
        sz = 8 + 8 * len(fields)
        buf.extend(struct.pack("<IHBB", 0, sz, len(fields), tag))
        for f in fields:
            buf.extend(struct.pack("<Q", f))
        return ptr

    def mk_str(s: str) -> int:
        ptr = align8()
        raw = s.encode("utf-8") + b"\0"
        buf.extend(struct.pack("<IHBB", 0, 0, 0, 249))  # tag=249 STRING
        buf.extend(struct.pack("<QQQ", len(raw), len(raw), len(s)))
        buf.extend(raw)
        align8()
        return ptr

    def mk_array(elems: list[int]) -> int:
        ptr = align8()
        buf.extend(struct.pack("<IHBB", 0, 0, 0, 246))  # tag=246 ARRAY
        buf.extend(struct.pack("<QQ", len(elems), len(elems)))
        for e in elems:
            buf.extend(struct.pack("<Q", e))
        return ptr

    def mk_name(dotted: str) -> int:
        cur = 1  # Name.anonymous scalar
        for part in dotted.split("."):
            cur = mk_obj(1, [cur, mk_str(part)])
        return cur

    # Expr helpers: sort(1)=Type, sort(0)=Prop, bvar(0), const(name, nil), app(f, a), forallE/lam
    lvl_zero = 1  # scalar 0
    lvl_one = mk_obj(1, [lvl_zero])  # Level.succ Level.zero
    expr_type = mk_obj(3, [lvl_one])
    expr_prop = mk_obj(3, [lvl_zero])
    expr_bvar0 = mk_obj(0, [1])  # scalar 0
    name_a = mk_name("a")
    name_list = mk_name("List")
    expr_list = mk_obj(4, [name_list, 1])
    expr_list_a = mk_obj(5, [expr_list, expr_bvar0])

    # def OleanBox (a : Type) : Type := List a
    name_box = mk_name("OleanBox")
    ty_box = mk_obj(7, [name_a, expr_type, expr_type])
    val_box = mk_obj(6, [name_a, expr_type, expr_list_a])
    cval_box = mk_obj(0, [name_box, 1, ty_box])
    dval_box = mk_obj(0, [cval_box, val_box])
    ci_box = mk_obj(1, [dval_box])  # ConstantInfo.defnInfo

    cnames = [name_box]
    consts = [ci_box]

    if include_custom_axiom:
        name_bad = mk_name("OleanCustomAxiom")
        expr_false = mk_obj(4, [mk_name("False"), 1])
        cval_bad = mk_obj(0, [name_bad, 1, expr_false])
        aval_bad = mk_obj(0, [cval_bad])
        ci_bad = mk_obj(0, [aval_bad])  # ConstantInfo.axiomInfo
        cnames.append(name_bad)
        consts.append(ci_bad)

    imp_arr = mk_array([])
    cn_arr = mk_array(cnames)
    ci_arr = mk_array(consts)
    empty_arr = mk_array([])
    root_ptr = mk_obj(0, [imp_arr, cn_arr, ci_arr, empty_arr, empty_arr])

    payload_sz = len(buf) - 104
    struct.pack_into("<Q", buf, 88, payload_sz)
    struct.pack_into("<Q", buf, 96, root_ptr)
    return bytes(buf)


def _run_case(
    label: str,
    cmd: list[str],
    *,
    expect_rc: int | None = 0,
    expect_nonzero: bool = False,
    timeout: int = 60,
    env: dict[str, str] | None = None,
) -> tuple[bool, float, str]:
    t0 = time.monotonic()
    res = subprocess.run(
        cmd,
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
    )
    elapsed_ms = (time.monotonic() - t0) * 1000.0
    if expect_nonzero:
        ok = res.returncode != 0
        expected_desc = "non-zero"
    else:
        ok = res.returncode == expect_rc
        expected_desc = str(expect_rc)
    if ok:
        return True, elapsed_ms, ""
    detail = (
        f"FAIL [{label}]: expected exit {expected_desc}, got {res.returncode}\n"
        f"  cmd: {' '.join(cmd)}\n"
    )
    if res.stdout.strip():
        detail += f"  stdout:\n{res.stdout.strip()}\n"
    if res.stderr.strip():
        detail += f"  stderr:\n{res.stderr.strip()}\n"
    return False, elapsed_ms, detail


def _check_file_exists(rel: str) -> Path:
    path = ROOT / rel
    if not path.is_file():
        raise FileNotFoundError(f"missing required Lean fixture/module: {rel}")
    return path


def _check_issue261_recovery(compiler: Path) -> tuple[bool, str]:
    rel = "fixtures/lean/issue261_recovery_diagnostics.lean"
    _check_file_exists(rel)
    cmd = [str(compiler), "--prove-only", "--prove-strict", rel]
    res = subprocess.run(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=60,
    )
    err = res.stderr
    required_substrings = [
        "lean(expr): unsupported expression",
        "lean(type): unknown type constructor",
        "lean(tactic): unsupported tactic",
        "lean verdict: `t1`: proved",
        "lean verdict: `bad_expr`: unsupported",
        "lean verdict: `bad_type`: unsupported",
        "lean verdict: `bad_tactic`: unsupported",
        "lean verdict: `bad_refuted`: refuted",
        "lean verdict: `t2`: proved",
        "lean summary: 2 proved, 1 refuted, 3 unsupported",
    ]
    missing = [s for s in required_substrings if s not in err]
    if res.returncode != 4 or "unsupported or invalid source" in err or missing:
        return False, (
            f"FAIL [issue261 recovery]: rc={res.returncode} (want 4), "
            f"generic={'unsupported or invalid source' in err}, missing={missing}\n"
            f"  stderr:\n{err.strip()}\n"
        )
    # Also verify non-prove-only mode emits a specific layer diagnostic (never generic) and fails closed.
    res_build = subprocess.run(
        [str(compiler), rel],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=60,
    )
    if (
        res_build.returncode == 0
        or "unsupported or invalid source" in res_build.stderr
        or "lean(expr): unsupported expression" not in res_build.stderr
    ):
        return False, (
            f"FAIL [issue261 build-mode diag]: rc={res_build.returncode} (want non-zero)\n"
            f"  stderr:\n{res_build.stderr.strip()}\n"
        )
    return True, ""


def run_suite(compiler: Path, dew: Path, *, smoke: bool, corpus_only: bool = False) -> int:
    t_start = time.monotonic()
    passed = 0
    failed = 0
    failures: list[str] = []

    def check(
        label: str,
        cmd: list[str],
        *,
        expect_rc: int | None = 0,
        expect_nonzero: bool = False,
        env: dict[str, str] | None = None,
    ) -> None:
        nonlocal passed, failed
        ok, ms, detail = _run_case(
            label,
            cmd,
            expect_rc=expect_rc,
            expect_nonzero=expect_nonzero,
            env=env,
        )
        if ok:
            passed += 1
        else:
            failed += 1
            failures.append(detail)
            sys.stderr.write(detail)

    dew_str = str(dew)
    comp_args = ["--compiler", str(compiler)]

    if corpus_only:
        for rel, run_rc in CORPUS_PROOFS:
            _check_file_exists(rel)
            check(f"corpus {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)
            if run_rc is not None:
                check(f"corpus-run {rel}", [dew_str, "run", *comp_args, rel], expect_rc=run_rc)
    elif smoke:
        smoke_pos = [
            ("fixtures/lean/cp3_expr_types.lean", None),
            ("fixtures/lean/cp4_decls_match.lean", None),
            ("fixtures/lean/cp5_prelude_imports.lean", 42),
        ]
        for rel, run_rc in smoke_pos:
            _check_file_exists(rel)
            check(f"prove {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)
            if run_rc is not None:
                check(f"run {rel}", [dew_str, "run", *comp_args, rel], expect_rc=run_rc)

        for rel, run_rc in CORPUS_PROOFS:
            _check_file_exists(rel)
            check(f"corpus {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)
            if run_rc is not None:
                check(f"corpus-run {rel}", [dew_str, "run", *comp_args, rel], expect_rc=run_rc)

        _check_file_exists("fixtures/lean/entry_main.lean")
        check(
            "prove fixtures/lean/entry_main.lean",
            [dew_str, "prove", *comp_args, "--prove-strict", "fixtures/lean/entry_main.lean"],
            expect_rc=0,
        )
        check(
            "run fixtures/lean/entry_main.lean",
            [dew_str, "run", *comp_args, "fixtures/lean/entry_main.lean"],
            expect_rc=42,
        )

        for label, files in INTEROP_PAIRS:
            for rel in files:
                _check_file_exists(rel)
            check(
                f"interop prove {label}",
                [dew_str, "prove", *comp_args, "--prove-strict", *files],
                expect_rc=0,
            )
            check(
                f"interop run {label}",
                [dew_str, "run", *comp_args, *files],
                expect_rc=42,
            )

        _check_file_exists("fixtures/lean/cp7_neg_unsolved.lean")
        check(
            "neg fixtures/lean/cp7_neg_unsolved.lean",
            [dew_str, "lean", *comp_args, "--prove-strict", "fixtures/lean/cp7_neg_unsolved.lean"],
            expect_rc=4,
        )

        ok_261, detail_261 = _check_issue261_recovery(compiler)
        if ok_261:
            passed += 1
        else:
            failed += 1
            failures.append(detail_261)
            sys.stderr.write(detail_261)
    else:
        # 1. Bundled stdlib/lean/ modules
        for rel in BUNDLED_STDLIB_LEAN:
            _check_file_exists(rel)
            check(f"stdlib {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)

        # 2. Required + optional positive checkpoint fixtures
        for rel, run_rc in REQUIRED_POSITIVE_FIXTURES:
            _check_file_exists(rel)
            check(f"prove {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)
            if run_rc is not None:
                check(f"run {rel}", [dew_str, "run", *comp_args, rel], expect_rc=run_rc)

        for rel, run_rc in OPTIONAL_POSITIVE_FIXTURES:
            if (ROOT / rel).is_file():
                check(f"prove {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)
                if run_rc is not None:
                    check(f"run {rel}", [dew_str, "run", *comp_args, rel], expect_rc=run_rc)

        # 3. Required + optional negative fail-closed fixtures
        for rel, expected_rc in REQUIRED_NEGATIVE_FIXTURES:
            _check_file_exists(rel)
            check(
                f"neg {rel}",
                [dew_str, "lean", *comp_args, "--prove-strict", rel],
                expect_rc=expected_rc,
            )

        for rel, expected_rc in OPTIONAL_NEGATIVE_FIXTURES:
            if (ROOT / rel).is_file():
                check(
                    f"neg {rel}",
                    [dew_str, "lean", *comp_args, "--prove-strict", rel],
                    expect_rc=expected_rc,
                    expect_nonzero=(expected_rc is None),
                )

        # 4. Standalone .lean entry point
        _check_file_exists("fixtures/lean/entry_main.lean")
        check(
            "prove fixtures/lean/entry_main.lean",
            [dew_str, "prove", *comp_args, "--prove-strict", "fixtures/lean/entry_main.lean"],
            expect_rc=0,
        )
        check(
            "run fixtures/lean/entry_main.lean",
            [dew_str, "run", *comp_args, "fixtures/lean/entry_main.lean"],
            expect_rc=42,
        )

        # 5. Bidirectional Lean <-> Dew interop in both directions and CLI orders
        for label, files in INTEROP_PAIRS:
            for rel in files:
                _check_file_exists(rel)
            check(
                f"interop prove {label}",
                [dew_str, "prove", *comp_args, "--prove-strict", *files],
                expect_rc=0,
            )
            check(
                f"interop run {label}",
                [dew_str, "run", *comp_args, *files],
                expect_rc=42,
            )

        # 6. Dewdrop stdlib/lean_*.dew exposure
        _check_file_exists("fixtures/stdlib/lean_stdlib.dew")
        check(
            "run fixtures/stdlib/lean_stdlib.dew",
            [dew_str, "run", *comp_args, "fixtures/stdlib/lean_stdlib.dew"],
            expect_rc=42,
        )

        # 7. All 18 formal verification benchmark `.lean` files (15 positive + 3 negative refutations)
        for rel in FORMAL_BENCH_LEAN_POSITIVE:
            _check_file_exists(rel)
            check(f"bench {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)
        for rel in FORMAL_BENCH_LEAN_NEGATIVE:
            _check_file_exists(rel)
            check(f"bench-neg {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=4)

        # 8. `.dewolean` v3 proof-stripped binary cache (miss -> write -> hit -> payload check)
        with tempfile.TemporaryDirectory(prefix="dewolean_cache_") as cdir:
            cenv = dict(os.environ)
            cenv["DEW_LEAN_CACHE_DIR"] = cdir
            cmd_c = [dew_str, "lean", *comp_args, "--prove-strict", "fixtures/lean/lake_demo/src/Main.lean"]
            r1 = subprocess.run(cmd_c, cwd=ROOT, env=cenv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            dewolean_files = list(Path(cdir).glob("*.dewolean"))
            olean_files = list(Path(cdir).glob("*.olean"))
            r2 = subprocess.run(cmd_c, cwd=ROOT, env=cenv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            dewolean_ok = False
            if r1.returncode == 0 and r2.returncode == 0 and len(dewolean_files) == 1 and len(olean_files) == 1:
                raw = dewolean_files[0].read_bytes()
                oraw = olean_files[0].read_bytes()
                if len(raw) >= 64 and raw[:4] == b"DWLN" and len(oraw) == 72 and oraw[:5] == b"olean" and oraw[5] == 2:
                    ver = int.from_bytes(raw[4:8], "little")
                    flags = int.from_bytes(raw[8:12], "little")
                    fcnt = int.from_bytes(raw[12:16], "little")
                    dcnt = int.from_bytes(raw[32:36], "little")
                    rec_sz = int.from_bytes(raw[44:48], "little")
                    plen = int.from_bytes(raw[48:52], "little")
                    dewolean_ok = (ver == 3 and (flags & 1) == 1 and fcnt >= 1 and dcnt >= 1 and rec_sz == len(raw) and len(raw) == 64 + plen)
            if dewolean_ok:
                passed += 1
            else:
                failed += 1
                msg = f"FAIL [.dewolean v3 + .olean cache]: r1={r1.returncode} r2={r2.returncode} files={dewolean_files} olean={olean_files}\n"
                failures.append(msg)
                sys.stderr.write(msg)

        # 8b. `dew lake build` end-to-end Lake workspace driver test
        check(
            "dew lake build fixtures/lean/lake_demo",
            [dew_str, "lake", "build", *comp_args, "fixtures/lean/lake_demo"],
            expect_rc=0,
        )
        lake_cache = ROOT / "fixtures" / "lean" / "lake_demo" / ".lake"
        if lake_cache.exists():
            import shutil
            shutil.rmtree(lake_cache, ignore_errors=True)

        # 8d. Wave 3: Multi-package Lake workspace (`[[require]]` + `lake-manifest.json` + `.lake/packages/*`),
        #     per-module `.dewolean` v3 proof-stripping, incremental rebuild, tamper detection, and anti-forgery!
        with tempfile.TemporaryDirectory(prefix="wave3_lake_mathlib_") as w3dir:
            w3p = Path(w3dir)
            pkg_root = w3p / ".lake" / "packages" / "mathlib_mini" / "MathlibMini"
            pkg_root.mkdir(parents=True, exist_ok=True)
            (w3p / ".lake" / "packages" / "mathlib_mini" / "lakefile.toml").write_text(
                'name = "mathlib_mini"\n', encoding="utf-8"
            )
            (pkg_root / "Basic.lean").write_text(
                "namespace MathlibMini\n"
                "def add2 (x : Nat) : Nat := x + 2\n"
                "theorem add2_eq (x : Nat) : add2 x = x + 2 := by\n"
                "  rfl\n"
                "theorem add2_zero : add2 0 = 2 := by\n"
                "  rfl\n"
                "end MathlibMini\n",
                encoding="utf-8",
            )
            (w3p / "lakefile.toml").write_text(
                'name = "w3app"\n'
                'srcDir = "src"\n'
                'defaultTargets = ["App"]\n\n'
                '[[require]]\n'
                'name = "mathlib_mini"\n',
                encoding="utf-8",
            )
            (w3p / "lake-manifest.json").write_text(
                '{"version": "1.1.0", "packagesDir": ".lake/packages", '
                '"packages": [{"name": "mathlib_mini", "type": "path"}]}\n',
                encoding="utf-8",
            )
            (w3p / "src").mkdir(parents=True, exist_ok=True)
            # Also add proof-stripper edge cases to MathlibMini/Basic.lean:
            # `/- doc -/ def afterDoc`, mid-line block comment containing `theorem`, and char literal `'('`
            mb = w3p / ".lake" / "packages" / "mathlib_mini" / "MathlibMini" / "Basic.lean"
            mb.write_text(
                mb.read_text(encoding="utf-8") +
                "/- doc comment -/ def afterDoc (n : Nat) : Nat := n + 1\n"
                "def edgeNote : Nat := 1 /- mid-line:\n"
                "theorem not_a_real_thm : Nat := 2 -/\n"
                "theorem keep_after_edge (n : Nat) : afterDoc n = n + 1 := rfl\n",
                encoding="utf-8",
            )
            app_lean = w3p / "src" / "App.lean"
            app_lean.write_text(
                "import MathlibMini.Basic\n"
                "open MathlibMini\n"
                "theorem app_uses_dep (n : Nat) : add2 n = n + 2 := add2_eq n\n"
                "theorem app_uses_after_doc (n : Nat) : afterDoc n = n + 1 := keep_after_edge n\n"
                "#print axioms app_uses_dep\n",
                encoding="utf-8",
            )
            check(
                "wave3 dew lake build multi-package + .dewolean v3",
                [dew_str, "lake", "build", *comp_args, str(w3p)],
                expect_rc=0,
            )
            lib_dir = w3p / ".lake" / "build" / "lib" / "lean"
            v3_files = sorted(lib_dir.glob("*.dewolean"))
            found_stripped = False
            for vf in v3_files:
                raw = vf.read_bytes()
                if len(raw) > 64 and raw[:4] == b"DWLN":
                    ver = int.from_bytes(raw[4:8], "little")
                    flags = int.from_bytes(raw[8:12], "little")
                    stripped_n = int.from_bytes(raw[56:60], "little")
                    payload = raw[64:].decode("utf-8", errors="replace")
                    if ver == 3 and (flags & 8) == 8 and stripped_n >= 1 and ":= sorry" in payload and "def add2" in payload and "def afterDoc" in payload and "theorem not_a_real_thm : Nat := 2 -/" in payload:
                        found_stripped = True
                        dep_hex = vf.stem
                        # Anti-forgery 1: standalone `dew lean` without `-F` MUST fail closed (exit 4)
                        forged = w3p / "Forged.lean"
                        forged.write_text(f"-- dewolean_v3_iface_{dep_hex}\n" + payload, encoding="utf-8")
                        check(
                            "wave3 anti-forgery standalone dewolean_v3_iface fails closed",
                            [dew_str, "lean", *comp_args, "--prove-strict", str(forged)],
                            expect_rc=4,
                        )
                        # Anti-forgery 2: `dew lean` MUST reject reserved `-F dewolean_v3_iface_*` (exit 2)
                        check(
                            "wave3 anti-forgery dew lean rejects reserved -F dewolean_v3_iface_",
                            [dew_str, "lean", *comp_args, "--prove-strict", f"-Fdewolean_v3_iface_{dep_hex}=1", str(forged)],
                            expect_rc=2,
                        )
                        # Anti-forgery 3: direct `dewdrop-dew` with exact matching 63-bit content hash
                        # on a single (target/last) file MUST STILL fail closed (exit 4)!
                        h64 = 14695981039346656037
                        for b in payload.encode("utf-8"):
                            h64 = ((h64 ^ b) * 1099511628211) & 0xFFFF_FFFF_FFFF_FFFF
                        h63 = (h64 & 0x7FFF_FFFF_FFFF_FFFF) or 1
                        check(
                            "wave3 anti-forgery direct compiler target-file hash match fails closed",
                            [str(compiler), "--prove-only", "--prove-strict", "-F", f"dewolean_v3_iface_{dep_hex}={h63}", str(forged)],
                            expect_rc=4,
                        )
                        # Anti-forgery 4: target module `App.lean` reusing upstream `dep_hex` tag inside `dew lake build` MUST fail closed!
                        app_lean.write_text(
                            f"-- dewolean_v3_iface_{dep_hex}\n"
                            "import MathlibMini.Basic\n"
                            "open MathlibMini\n"
                            "theorem forged_target : False := sorry\n",
                            encoding="utf-8",
                        )
                        check(
                            "wave3 anti-forgery target module reusing upstream tag fails closed",
                            [dew_str, "lake", "build", *comp_args, str(w3p)],
                            expect_rc=4,
                        )
                        forged.unlink()
                        break
            if found_stripped:
                passed += 1
            else:
                failed += 1
                msg = f"FAIL [wave3 .dewolean v3 proof-stripped payload]: v3_files={[f.name for f in v3_files]}\n"
                failures.append(msg)
                sys.stderr.write(msg)
            # Incremental rebuild after editing ONLY App.lean (hits MathlibMini.Basic .dewolean v3 cache!)
            app_lean.write_text(
                "import MathlibMini.Basic\n"
                "open MathlibMini\n"
                "theorem app_uses_dep2 (n : Nat) : add2 n = n + 2 := add2_eq n\n"
                "theorem app_zero : add2 0 = 2 := add2_zero\n",
                encoding="utf-8",
            )
            check(
                "wave3 dew lake incremental rebuild (dep cache hit)",
                [dew_str, "lake", "build", *comp_args, str(w3p)],
                expect_rc=0,
            )
            # Negative: putting `sorry` in App.lean MUST fail closed under `dew lake build`!
            app_lean.write_text(
                "import MathlibMini.Basic\n"
                "open MathlibMini\n"
                "theorem app_bad : 1 = 2 := sorry\n",
                encoding="utf-8",
            )
            check(
                "wave3 dew lake build sorry fails closed",
                [dew_str, "lake", "build", *comp_args, str(w3p)],
                expect_rc=4,
            )

        # 8e. Wave 4 Mathlib compatibility slice (outParam, diamond multi-parent extends, Mathlib attrs, propext, subDir, .dewolean v3)
        _check_file_exists("fixtures/lean/mathlib_slice/src/Main.lean")
        _check_file_exists("fixtures/lean/wave4_neg_bad_outparam.lean")
        with tempfile.TemporaryDirectory(prefix="wave4_mathlib_slice_") as mdir:
            msrc = ROOT / "fixtures" / "lean" / "mathlib_slice"
            mdst = Path(mdir) / "mathlib_slice"
            shutil.copytree(msrc, mdst)
            check(
                "wave4 mathlib_slice cold dew lake build",
                [dew_str, "lake", "build", *comp_args, str(mdst)],
                expect_rc=0,
            )
            check(
                "wave4 mathlib_slice warm cache dew lake build",
                [dew_str, "lake", "build", *comp_args, str(mdst)],
                expect_rc=0,
            )
        check(
            "wave4 neg bad outParam fails closed",
            [dew_str, "lean", *comp_args, "--prove-strict", "fixtures/lean/wave4_neg_bad_outparam.lean"],
            expect_nonzero=True,
        )
        _check_file_exists("fixtures/lean/wave4_neg_bad_inst_law.lean")
        check(
            "wave4 neg bad instance law fails closed",
            [dew_str, "lean", *comp_args, "--prove-strict", "fixtures/lean/wave4_neg_bad_inst_law.lean"],
            expect_nonzero=True,
        )

        # 8c. Issue #257 regression: multi-module imports, stdlib/lean env types, direct dewdrop-dew LEAN_PATH, and v4 .olean decoding/importing
        _check_file_exists("fixtures/lean/issue257_imports/Lib/Math.lean")
        _check_file_exists("fixtures/lean/issue257_imports/App/Main.lean")
        _check_file_exists("fixtures/lean/issue257_imports/neg_unknown_name.lean")
        check(
            "issue257 dew lean --lean-path App/Main.lean",
            [dew_str, "lean", *comp_args, "--prove-strict", "--lean-path", "fixtures/lean/issue257_imports", "fixtures/lean/issue257_imports/App/Main.lean"],
            expect_rc=0,
        )
        check(
            "issue257 dew run --lean-path App/Main.lean",
            [dew_str, "run", *comp_args, "--lean-path", "fixtures/lean/issue257_imports", "fixtures/lean/issue257_imports/App/Main.lean"],
            expect_rc=0,
        )
        env_257 = dict(os.environ)
        env_257["LEAN_PATH"] = str(ROOT / "fixtures" / "lean" / "issue257_imports")
        check(
            "issue257 direct dewdrop-dew LEAN_PATH App/Main.lean",
            [str(compiler), "--prove-only", "--prove-strict", "fixtures/lean/issue257_imports/App/Main.lean"],
            expect_rc=0,
            env=env_257,
        )
        check(
            "issue257 direct dewdrop-dew cp5_prelude_imports.lean",
            [str(compiler), "--prove-only", "--prove-strict", "fixtures/lean/cp5_prelude_imports.lean"],
            expect_rc=0,
        )
        check(
            "issue257 fail-closed neg_unknown_name (dew lean)",
            [dew_str, "lean", *comp_args, "--prove-strict", "fixtures/lean/issue257_imports/neg_unknown_name.lean"],
            expect_nonzero=True,
        )
        check(
            "issue257 fail-closed neg_unknown_name (direct dewdrop-dew)",
            [str(compiler), "--prove-only", "--prove-strict", "fixtures/lean/issue257_imports/neg_unknown_name.lean"],
            expect_nonzero=True,
        )
        with tempfile.TemporaryDirectory(prefix="issue257_v4_olean_") as odir:
            olib = Path(odir) / ".lake" / "build" / "lib" / "lean"
            olib.mkdir(parents=True, exist_ok=True)
            (olib / "OleanMod.olean").write_bytes(_build_synthetic_v4_olean(0x2000_0000_0000))
            (Path(odir) / "BadAx.olean").write_bytes(_build_synthetic_v4_olean(0x2000_1000_0000, include_custom_axiom=True))
            consumer = Path(odir) / "UseOlean.lean"
            consumer.write_text(
                "import OleanMod\n"
                "import Lean.Environment\n"
                "theorem check_olean_box (b : OleanBox Nat) : b = b := rfl\n"
                "def check_info (i : Lean.ConstantInfo) : Lean.Name := Lean.ConstantInfo.name i\n"
                "theorem check_monad (m : ReaderT Nat (StateT Nat (Except String)) Nat) : m = m := rfl\n",
                encoding="utf-8",
            )
            check(
                "issue257 dew lake olean v4 decode",
                [dew_str, "lake", "olean", odir],
                expect_rc=0,
            )
            check(
                "issue257 dew lean --prove-strict bad custom-axiom v4 .olean fails closed",
                [dew_str, "lean", *comp_args, "--prove-strict", str(Path(odir) / "BadAx.olean")],
                expect_rc=4,
            )
            check(
                "issue257 dew lean --prove-strict imports v4 .olean via --lean-path",
                [dew_str, "lean", *comp_args, "--prove-strict", "--lean-path", str(olib), str(consumer)],
                expect_rc=0,
            )
            env_ol = dict(os.environ)
            env_ol["LEAN_PATH"] = str(olib)
            check(
                "issue257 direct dewdrop-dew imports v4 .olean via LEAN_PATH",
                [str(compiler), "--prove-only", "--prove-strict", str(consumer)],
                expect_rc=0,
                env=env_ol,
            )

        # 9. 40-proof complex Lean 4 conformance corpus suite
        for rel, run_rc in CORPUS_PROOFS:
            _check_file_exists(rel)
            check(f"corpus {rel}", [dew_str, "lean", *comp_args, "--prove-strict", rel], expect_rc=0)
            if run_rc is not None:
                check(f"corpus-run {rel}", [dew_str, "run", *comp_args, rel], expect_rc=run_rc)

        # 10. Issue #261: per-declaration recovery & specific layer diagnostics
        ok_261, detail_261 = _check_issue261_recovery(compiler)
        if ok_261:
            passed += 1
        else:
            failed += 1
            failures.append(detail_261)
            sys.stderr.write(detail_261)

    elapsed = time.monotonic() - t_start
    mode = "corpus" if corpus_only else ("smoke" if smoke else "full")
    if failed:
        print(
            f"check_lean ({mode}): FAILED ({failed} failed, {passed} passed in {elapsed:.2f}s)",
            file=sys.stderr,
        )
        return 1
    print(f"check_lean ({mode}): PASSED ({passed} checks in {elapsed:.2f}s)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="scripts/check_lean.py",
        description="Verify Dewdrop's native Lean 4 frontend, stdlib/lean modules, proofs, and Dew interop.",
    )
    parser.add_argument(
        "--compiler",
        type=Path,
        default=ROOT / "build" / "dewdrop-dew",
        help="Path to the self-hosted dewdrop compiler binary (default: build/dewdrop-dew).",
    )
    parser.add_argument(
        "--dew",
        type=Path,
        default=ROOT / "build" / "dew",
        help="Path to the dew CLI wrapper binary (default: build/dew).",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run the fast Tier 0 Lean smoke subset + 24-proof corpus (< 5s).",
    )
    parser.add_argument(
        "--corpus",
        action="store_true",
        help="Run the 24-proof complex Lean 4 corpus smoke test.",
    )
    args = parser.parse_args(argv)

    compiler = args.compiler.resolve()
    dew = args.dew.resolve()
    if not compiler.is_file():
        print(f"error: compiler binary not found: {compiler}", file=sys.stderr)
        return 2
    if not dew.is_file():
        print(f"error: dew CLI binary not found: {dew}", file=sys.stderr)
        return 2

    return run_suite(compiler, dew, smoke=args.smoke, corpus_only=args.corpus)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
