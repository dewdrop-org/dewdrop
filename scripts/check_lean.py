#!/usr/bin/env python3
"""End-to-end verification suite for Dewdrop's native Lean 4 frontend & prover."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import stat
import struct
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


def _build_synthetic_v4_olean(
    base_addr: int,
    *,
    include_custom_axiom: bool = False,
    mp_prop: str | None = None,
) -> bytes:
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

    if mp_prop is not None:
        name_mp = mk_name("mp")
        expr_mp_val = mk_obj(4, [mk_name(mp_prop), 1])
        cval_mp = mk_obj(0, [name_mp, 1, expr_prop])
        dval_mp = mk_obj(0, [cval_mp, expr_mp_val])
        ci_mp = mk_obj(1, [dval_mp])  # ConstantInfo.defnInfo
        cnames.append(name_mp)
        consts.append(ci_mp)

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

        # 8. `.dewolean` v4 SHA-256 binary cache (non-strict write/hit, strict flag, `--no-cache`)
        with tempfile.TemporaryDirectory(prefix="dewolean_cache_") as cdir:
            cenv = dict(os.environ)
            cenv["DEW_LEAN_CACHE_DIR"] = cdir
            cmd_ns = [dew_str, "lean", *comp_args, "fixtures/lean/lake_demo/src/Main.lean"]
            r1 = subprocess.run(cmd_ns, cwd=ROOT, env=cenv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            dewolean_files = list(Path(cdir).glob("*.dewolean"))
            olean_files = list(Path(cdir).glob("*.olean"))
            r2 = subprocess.run(cmd_ns, cwd=ROOT, env=cenv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            dewolean_ok = False
            if r1.returncode == 0 and r2.returncode == 0 and len(dewolean_files) == 1 and len(olean_files) == 1:
                hdr = _parse_v4_dewolean(dewolean_files[0].read_bytes())
                oraw = olean_files[0].read_bytes()
                if hdr is not None and len(oraw) == 72 and oraw[:5] == b"olean" and oraw[5] == 2:
                    dewolean_ok = (
                        hdr["ver"] == 4
                        and (hdr["flags"] & 1) == 1
                        and (hdr["flags"] & 2) == 0
                        and (hdr["flags"] & 8) == 0
                        and hdr["file_cnt"] >= 1
                        and hdr["decl_cnt"] >= 1
                        and hdr["payload_len"] == 0
                    )
            cmd_st = [dew_str, "lean", *comp_args, "--prove-strict", "fixtures/lean/lake_demo/src/Main.lean"]
            r3 = subprocess.run(cmd_st, cwd=ROOT, env=cenv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
            new_files = [p for p in Path(cdir).glob("*.dewolean") if p not in dewolean_files]
            if dewolean_ok and r3.returncode == 0 and len(new_files) == 1:
                shdr = _parse_v4_dewolean(new_files[0].read_bytes())
                dewolean_ok = shdr is not None and (shdr["flags"] & 2) == 2
            else:
                dewolean_ok = False
            if dewolean_ok:
                passed += 1
            else:
                failed += 1
                msg = (
                    f"FAIL [.dewolean v4 + .olean cache]: r1={r1.returncode} r2={r2.returncode} "
                    f"r3={r3.returncode} files={dewolean_files} new={new_files} olean={olean_files}\n"
                )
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
            shutil.rmtree(lake_cache, ignore_errors=True)

        # 8d. Wave 3: Multi-package Lake workspace (`[[require]]` + `lake-manifest.json` + `.lake/packages/*`),
        #     per-module `.dewolean` v4 proof-stripping, incremental rebuild, and anti-forgery!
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
                "wave3 dew lake build multi-package + .dewolean v4",
                [dew_str, "lake", "build", *comp_args, str(w3p)],
                expect_rc=0,
            )
            lib_dir = w3p / ".lake" / "build" / "lib" / "lean"
            v4_files = sorted(lib_dir.glob("*.dewolean"))
            found_stripped = False
            for vf in v4_files:
                raw = vf.read_bytes()
                hdr = _parse_v4_dewolean(raw)
                if hdr is not None and len(raw) > 192:
                    payload_bytes = raw[192:]
                    payload = payload_bytes.decode("utf-8", errors="replace")
                    if (
                        hdr["ver"] == 4
                        and (hdr["flags"] & 8) == 8
                        and (hdr["flags"] & 2) == 0
                        and hdr["stripped_cnt"] >= 1
                        and ":= sorry -- @dewolean_v4:cic:0" in payload
                        and "def add2" in payload
                        and "def afterDoc" in payload
                        and "theorem not_a_real_thm : Nat := 2 -/" in payload
                    ):
                        found_stripped = True
                        dep_hex = vf.stem
                        pay_sha = hashlib.sha256(payload_bytes).hexdigest()
                        # Anti-forgery 1: standalone `dew lean --prove-strict` MUST fail closed (exit 4)
                        forged = w3p / "Forged.lean"
                        forged.write_bytes(f"-- dewolean_v4_iface {pay_sha}\n".encode("ascii") + payload_bytes)
                        check(
                            "wave3 anti-forgery standalone dewolean_v4_iface fails closed",
                            [dew_str, "lean", *comp_args, "--prove-strict", str(forged)],
                            expect_rc=4,
                        )
                        # Anti-forgery 2: `dew lean` MUST reject reserved `-F dewolean_v3_iface_*` (exit 2)
                        check(
                            "wave3 anti-forgery dew lean rejects reserved -F dewolean_v3_iface_",
                            [dew_str, "lean", *comp_args, "--prove-strict", f"-Fdewolean_v3_iface_{dep_hex}=1", str(forged)],
                            expect_rc=2,
                        )
                        # Anti-forgery 3: direct `dewdrop-dew` with legacy v3 `-F` hash OR with a valid
                        # `--lean-v4-iface-manifest` on a single (target/last) file MUST fail closed (exit 4)!
                        forged_v3 = w3p / "ForgedV3.lean"
                        forged_v3.write_bytes(f"-- dewolean_v3_iface_{dep_hex}\n".encode("ascii") + payload_bytes)
                        h64 = 14695981039346656037
                        for b in payload_bytes:
                            h64 = ((h64 ^ b) * 1099511628211) & 0xFFFF_FFFF_FFFF_FFFF
                        h63 = (h64 & 0x7FFF_FFFF_FFFF_FFFF) or 1
                        check(
                            "wave3 anti-forgery direct compiler legacy v3 target-file fails closed",
                            [str(compiler), "--prove-only", "--prove-strict", "-F", f"dewolean_v3_iface_{dep_hex}={h63}", str(forged_v3)],
                            expect_rc=4,
                        )
                        mf = w3p / "single.manifest"
                        mf.write_text(f"{pay_sha}\n", encoding="ascii")
                        check(
                            "wave3 anti-forgery direct compiler manifest target-file fails closed",
                            [str(compiler), "--prove-only", f"--lean-v4-iface-manifest={mf}", str(forged)],
                            expect_rc=4,
                        )
                        # Anti-forgery 4: target module `App.lean` reusing upstream v4 tag inside `dew lake build` MUST fail closed!
                        app_lean.write_text(
                            f"-- dewolean_v4_iface {pay_sha}\n"
                            "import MathlibMini.Basic\n"
                            "open MathlibMini\n"
                            "theorem forged_target : False := sorry -- @dewolean_v4:cic:0\n",
                            encoding="utf-8",
                        )
                        check(
                            "wave3 anti-forgery target module reusing upstream tag fails closed",
                            [dew_str, "lake", "build", *comp_args, str(w3p)],
                            expect_rc=4,
                        )
                        forged.unlink()
                        forged_v3.unlink()
                        mf.unlink()
                        break
            if found_stripped:
                passed += 1
            else:
                failed += 1
                msg = f"FAIL [wave3 .dewolean v4 proof-stripped payload]: v4_files={[f.name for f in v4_files]}\n"
                failures.append(msg)
                sys.stderr.write(msg)
            # Incremental rebuild after editing ONLY App.lean (hits MathlibMini.Basic .dewolean v4 cache!)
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

        # 8e. Wave 4 Mathlib compatibility slice (outParam, diamond multi-parent extends, Mathlib attrs, propext, subDir, .dewolean v4)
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

        # 11. Issue #294: `.dewolean` v4 SHA-256 format, manifest auth, provenance & strict verification
        v4_pass, v4_fails = _check_dewolean_v4_soundness(compiler, dew)
        passed += v4_pass
        for msg in v4_fails:
            failed += 1
            failures.append(msg)
            sys.stderr.write(msg)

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


def _fnv1a32(data: bytes) -> int:
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) & 0xFFFF_FFFF
    return h


def _build_valid_v3_dewolean(key_hash: int, payload: bytes, *, file_cnt: int = 1, flags: int = 9) -> bytes:
    plen = len(payload)
    pcrc = _fnv1a32(payload) if plen > 0 else 0
    hdr = bytearray(
        struct.pack(
            "<4sIIIQQIIIIIIII",
            b"DWLN",
            3,
            flags,
            file_cnt,
            key_hash,
            0x1234_5678_9ABC_DEF0,
            1,
            plen,
            0,
            64 + plen,
            plen,
            pcrc,
            1 if plen > 0 else 0,
            0,
        )
    )
    chk = _fnv1a32(bytes(hdr[:40]) + bytes(hdr[44:64]))
    hdr[40:44] = struct.pack("<I", chk)
    return bytes(hdr) + payload


def _dwv4_lp(data: bytes) -> bytes:
    return struct.pack("<Q", len(data)) + data


def _dwv4_key64(digest_32: bytes) -> int:
    v = int.from_bytes(digest_32[:8], "little")
    return v if v != 0 else 1


def _dwv4_comp_id(compiler_path: Path) -> bytes:
    st = os.stat(compiler_path)
    body = compiler_path.read_bytes()
    h = hashlib.sha256()
    h.update(_dwv4_lp(b"DWV4-COMP"))
    h.update(_dwv4_lp(str(compiler_path).encode("utf-8")))
    h.update(struct.pack("<QQQ", st.st_size, st.st_mtime_ns, st.st_size))
    h.update(body)
    return h.digest()


def _dwv4_graph_key(
    comp_id: bytes,
    cflags: list[str],
    files: list[tuple[bytes, bytes]],
) -> tuple[int, bytes, bytes]:
    sh = hashlib.sha256()
    sh.update(_dwv4_lp(b"DWV4-GSRC"))
    sh.update(struct.pack("<Q", len(files)))
    for fpath, fbody in files:
        sh.update(_dwv4_lp(fpath))
        sh.update(_dwv4_lp(fbody))
        if fpath.endswith(b".olean"):
            for ext in (b".server", b".private"):
                sp = Path((fpath + ext).decode("utf-8"))
                if sp.exists():
                    sh.update(b"\x01")
                    sh.update(_dwv4_lp(sp.read_bytes()))
                else:
                    sh.update(b"\x00")
                    sh.update(_dwv4_lp(b""))
    src_32 = sh.digest()
    kh = hashlib.sha256()
    kh.update(_dwv4_lp(b"DWV4-GRAPH"))
    kh.update(_dwv4_lp(comp_id))
    non_empty = [f.encode("utf-8") for f in cflags if f]
    kh.update(struct.pack("<Q", len(non_empty)))
    for fb in non_empty:
        kh.update(_dwv4_lp(fb))
    kh.update(struct.pack("<Q", len(files)))
    kh.update(_dwv4_lp(src_32))
    key_32 = kh.digest()
    return _dwv4_key64(key_32), key_32, src_32


def _build_v4_dewolean(
    key_32: bytes,
    src_32: bytes,
    payload: bytes = b"",
    *,
    flags: int = 1,
    file_cnt: int = 1,
    decl_cnt: int = 1,
    total_bytes: int = 0,
    stripped_cnt: int = 0,
    kcore_cnt: int = 0,
    ax_mask: int = 0,
    key_hash_override: int | None = None,
) -> bytes:
    kh = _dwv4_key64(key_32) if key_hash_override is None else key_hash_override
    pay_dig = hashlib.sha256(payload).digest()
    prefix = struct.pack(
        "<4sIIIQIIIIIIIIII",
        b"DWLN",
        4,
        flags,
        file_cnt,
        kh,
        decl_cnt,
        total_bytes,
        192 + len(payload),
        len(payload),
        stripped_cnt,
        kcore_cnt,
        ax_mask,
        0,
        0,
        0,
    ) + key_32 + src_32 + pay_dig
    assert len(prefix) == 160
    return prefix + hashlib.sha256(prefix).digest() + payload


def _build_v2_olean(key_hash: int, *, decl_cnt: int = 1, file_cnt: int = 1, export_hash: int = 1, total_bytes: int = 0) -> bytes:
    lo = key_hash & 0xFFFF_FFFF
    hi = (key_hash >> 32) & 0xFFFF_FFFF
    chk = lo ^ hi ^ decl_cnt ^ file_cnt ^ 0x4F4C_4541
    tag = b"dewdrop-lean4-4.14.0" + (b"\x00" * 12)
    return b"olean" + bytes([2, 3, 0]) + tag + struct.pack("<QIIQII", key_hash, decl_cnt, file_cnt, export_hash, total_bytes, chk)


def _parse_v4_dewolean(raw: bytes) -> dict[str, object] | None:
    if len(raw) < 192 or raw[:4] != b"DWLN":
        return None
    (
        _magic, ver, flags, file_cnt, key_hash, decl_cnt, total_bytes,
        rec_sz, payload_len, stripped_cnt, kcore_cnt, ax_mask, r0, r1, r2,
    ) = struct.unpack("<4sIIIQIIIIIIIIII", raw[:64])
    if ver != 4 or r0 != 0 or r1 != 0 or r2 != 0:
        return None
    if rec_sz != 192 + payload_len or len(raw) != rec_sz:
        return None
    if hashlib.sha256(raw[:160]).digest() != raw[160:192]:
        return None
    if hashlib.sha256(raw[192:]).digest() != raw[128:160]:
        return None
    return {
        "ver": ver,
        "flags": flags,
        "file_cnt": file_cnt,
        "key_hash": key_hash,
        "decl_cnt": decl_cnt,
        "total_bytes": total_bytes,
        "payload_len": payload_len,
        "stripped_cnt": stripped_cnt,
        "kcore_cnt": kcore_cnt,
        "ax_mask": ax_mask,
        "key_sha256": raw[64:96],
        "src_sha256": raw[96:128],
    }


def _write_tagged_v4_iface(path: Path, body: bytes) -> str:
    sha = hashlib.sha256(body).hexdigest()
    path.write_bytes(f"-- dewolean_v4_iface {sha}\n".encode("ascii") + body)
    return sha


def _make_exec_script(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _check_dewolean_v4_soundness(compiler: Path, dew: Path) -> tuple[int, list[str]]:
    passed = 0
    fails: list[str] = []
    compiler = compiler.resolve()
    dew = dew.resolve()
    comp_s = str(compiler)
    dew_s = str(dew)

    def run(cmd: list[str], *, env: dict[str, str] | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        e = dict(os.environ)
        e.pop("DEW_LEAN_CACHE_DIR", None)
        e.pop("DEW_ROOT", None)
        e.pop("LEAN_PATH", None)
        if env:
            e.update(env)
        return subprocess.run(cmd, cwd=cwd or ROOT, env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)

    def expect(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed
        if cond:
            passed += 1
        else:
            fails.append(f"FAIL [dewolean-v4 {name}]: {detail}\n")

    with tempfile.TemporaryDirectory(prefix="dewolean_v4_sound_") as td_s:
        td = Path(td_s)

        # 1. Legacy v3 `-F` forgery, reserved `-F dewolean_v4_iface*`, flag validation, and manifest auth.
        d1 = td / "d1"
        d1.mkdir()
        false_body = b"theorem forged_false : False := sorry -- @dewolean_v4:cic:0\n"
        v3_body = b"theorem forged_false : False := sorry\n"
        h64 = 14695981039346656037
        for b in v3_body:
            h64 = ((h64 ^ b) * 1099511628211) & 0xFFFF_FFFF_FFFF_FFFF
        h63 = (h64 & 0x7FFF_FFFF_FFFF_FFFF) or 1
        v3_up = d1 / "V3Up.lean"
        v3_up.write_bytes(b"-- dewolean_v3_iface_deadbeefcafebabe\n" + v3_body)
        use_false = d1 / "UseFalse.lean"
        use_false.write_text("theorem boom : False := forged_false\n", encoding="utf-8")
        r = run([comp_s, "--prove-only", "--prove-strict", "-F", f"dewolean_v3_iface_deadbeefcafebabe={h63}", str(v3_up), str(use_false)])
        expect("legacy v3 -F upstream forgery rejected", r.returncode == 4, f"rc={r.returncode} err={r.stderr[:200]}")

        ok_file = d1 / "Ok.lean"
        ok_file.write_text("theorem ok : True := True.intro\n", encoding="utf-8")
        for bad_feat in ("dewolean_v4_iface=1", "dewolean-v4-iface-x=1", "dewolean_v4_iface_abc=1"):
            r = run([comp_s, "--prove-only", "-F", bad_feat, str(ok_file)])
            expect(f"reserved -F {bad_feat}", r.returncode == 2, f"rc={r.returncode} err={r.stderr[:160]}")

        r = run([comp_s, "--prove-only", "--lean-v4-iface", str(ok_file)])
        expect("blanket --lean-v4-iface removed", r.returncode == 2, f"rc={r.returncode}")

        empty_mf = d1 / "empty.manifest"
        empty_mf.write_bytes(b"")
        other_sha = hashlib.sha256(b"other").hexdigest()
        other_mf = d1 / "other.manifest"
        other_mf.write_text(f"{other_sha}\n", encoding="ascii")
        bad_mfs = {
            "upper": other_sha.upper() + "\n",
            "blank": f"{other_sha}\n\n",
            "no_nl": other_sha,
            "bare_cr": f"{other_sha}\r",
            "trailing_sp": f"{other_sha} \n",
            "short": "abcd\n",
        }
        for label, txt in bad_mfs.items():
            bm = d1 / f"bad_{label}.manifest"
            bm.write_text(txt, encoding="ascii")
            r = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={bm}", str(ok_file)])
            expect(f"malformed manifest {label}", r.returncode == 2, f"rc={r.returncode} err={r.stderr[:160]}")
        big_mf = d1 / "too_big.manifest"
        big_mf.write_bytes((f"{other_sha}\n".encode("ascii")) * 64528)
        r_bmf = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={big_mf}", str(ok_file)])
        expect("manifest > 4 MiB rejected", r_bmf.returncode == 2, f"rc={r_bmf.returncode} err={r_bmf.stderr[:160]}")

        for label, extra in (
            ("missing_mf", [f"--lean-v4-iface-manifest={d1 / 'nope.manifest'}"]),
            ("empty_mf_val", ["--lean-v4-iface-manifest="]),
            ("dup_report", ["--lean-iface-report", "--lean-iface-report"]),
            ("dup_imports_resolved", ["--lean-imports-resolved", "--lean-imports-resolved"]),
            ("dup_manifest", [f"--lean-v4-iface-manifest={empty_mf}", "--lean-v4-iface-manifest", str(empty_mf)]),
            ("report_dump_ir", ["--lean-iface-report", "--dump-ir"]),
        ):
            r = run([comp_s, "--prove-only", *extra, str(ok_file)])
            expect(f"flag error {label}", r.returncode == 2, f"rc={r.returncode} err={r.stderr[:160]}")
        r = run([comp_s, "--lean-iface-report", str(ok_file)])
        expect("report requires --prove-only", r.returncode == 2, f"rc={r.returncode}")
        r = run([comp_s, "--prove-only", str(ok_file), "--lean-v4-iface-manifest"])
        expect("missing trailing manifest arg", r.returncode == 2, f"rc={r.returncode}")

        v4_false = d1 / "V4False.lean"
        false_sha = _write_tagged_v4_iface(v4_false, false_body)
        false_mf = d1 / "false.manifest"
        false_mf.write_text(f"{false_sha}\n", encoding="ascii")
        r = run([comp_s, "--prove-only", "--prove-strict", f"--lean-v4-iface-manifest={false_mf}", str(v4_false), str(use_false)])
        expect("--prove-strict overrides manifest", r.returncode == 4, f"rc={r.returncode}")
        r = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={empty_mf}", str(v4_false), str(use_false)])
        expect("empty manifest rejects self-attested iface", r.returncode == 4, f"rc={r.returncode}")
        r = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={other_mf}", str(v4_false), str(use_false)])
        expect("unmanifested direct iface rejected", r.returncode == 4, f"rc={r.returncode}")

        lp_dir = d1 / "lp"
        lp_dir.mkdir()
        _write_tagged_v4_iface(lp_dir / "ForgedLP.lean", false_body)
        lp_app = d1 / "LpApp.lean"
        lp_app.write_text("import ForgedLP\ntheorem boom : False := forged_false\n", encoding="utf-8")
        r = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={other_mf}", str(lp_app)], env={"LEAN_PATH": str(lp_dir)})
        expect("unmanifested LEAN_PATH iface rejected", r.returncode == 4, f"rc={r.returncode} err={r.stderr[:160]}")

        true_body = b"theorem ext_ok : True := sorry -- @dewolean_v4:cic:0\n"
        v4_true = d1 / "V4True.lean"
        true_sha = _write_tagged_v4_iface(v4_true, true_body)
        dup_crlf_mf = d1 / "dup_crlf.manifest"
        dup_crlf_mf.write_bytes(f"{true_sha}\r\n{true_sha}\n".encode("ascii"))
        use_true = d1 / "UseTrue.lean"
        use_true.write_text("theorem use_ok : True := ext_ok\n", encoding="utf-8")
        r = run([comp_s, "--prove-only", "--lean-v4-iface-manifest", str(dup_crlf_mf), str(v4_true), str(use_true)])
        expect("manifest positive (space-sep, CRLF, dedup)", r.returncode == 0, f"rc={r.returncode} err={r.stderr[:200]}")

        for sub in ("lake", "lean"):
            rh = run([dew_s, "help", sub])
            expect(f"dew help {sub} lists --no-cache", rh.returncode == 0 and "--no-cache" in rh.stdout, rh.stdout)

        # 2. Poisoned Lake module & whole-graph `.dewolean` + `.olean` under `--prove-strict`, plus `flags & 2`.
        d2 = td / "d2"
        (d2 / "MyLib").mkdir(parents=True)
        (d2 / "lakefile.toml").write_text('name = "d2"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        base_f = d2 / "MyLib" / "Base.lean"
        base_f.write_text("prelude\ntheorem base_ok : True := True.intro\n", encoding="utf-8")
        app_f = d2 / "App.lean"
        app_f.write_text("prelude\nimport MyLib.Base\ntheorem app_ok : True := base_ok\n", encoding="utf-8")
        r_ns = run([dew_s, "lake", "build", "--compiler", comp_s, str(d2)])
        lib2 = d2 / ".lake" / "build" / "lib" / "lean"
        ns_files = sorted(lib2.glob("*.dewolean"))
        ns_hdrs = [_parse_v4_dewolean(p.read_bytes()) for p in ns_files]
        expect(
            "lake non-strict omits prove-strict flag bit",
            r_ns.returncode == 0 and len(ns_files) >= 2 and all(h is not None and (h["flags"] & 2) == 0 for h in ns_hdrs),
            f"rc={r_ns.returncode} files={[p.name for p in ns_files]} err={r_ns.stderr[:200]}",
        )
        r_st = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(d2)])
        st_files = [p for p in sorted(lib2.glob("*.dewolean")) if p not in ns_files]
        st_hdrs = {p: _parse_v4_dewolean(p.read_bytes()) for p in st_files}
        expect(
            "lake --prove-strict sets prove-strict flag bit",
            r_st.returncode == 0 and len(st_files) >= 2 and all(h is not None and (h["flags"] & 2) == 2 for h in st_hdrs.values()),
            f"rc={r_st.returncode} st={[p.name for p in st_files]}",
        )
        comp_id = _dwv4_comp_id(compiler)
        g_kh, g_k32, g_s32 = _dwv4_graph_key(
            comp_id,
            ["--prove-only", "--prove-strict"],
            [(str(base_f).encode("utf-8"), base_f.read_bytes()), (str(app_f).encode("utf-8"), app_f.read_bytes())],
        )
        g_path = lib2 / f"{g_kh:016x}.dewolean"
        g_hdr = _parse_v4_dewolean(g_path.read_bytes()) if g_path.is_file() else None
        expect(
            "lake strict graph key matches length-prefixed spec",
            g_hdr is not None and g_hdr["key_sha256"] == g_k32 and g_hdr["src_sha256"] == g_s32,
            f"expected={g_path.name} present={[p.name for p in st_files]}",
        )
        # Poison strict Base.lean module entry AND exact-key strict whole-graph entry for bad App.lean.
        base_src_sha = hashlib.sha256(base_f.read_bytes()).digest()
        poison_pay = b"prelude\ntheorem base_ok : True := sorry -- @dewolean_v4:cic:0\ntheorem forged_false : False := sorry -- @dewolean_v4:cic:0\n"
        poisoned_mod = False
        for p, h in st_hdrs.items():
            if h is not None and h["src_sha256"] == base_src_sha and (h["flags"] & 8) != 0:
                p.write_bytes(
                    _build_v4_dewolean(
                        h["key_sha256"], h["src_sha256"], poison_pay,
                        flags=1 | 2 | 8, file_cnt=1, decl_cnt=2, total_bytes=len(poison_pay), stripped_cnt=2,
                    )
                )
                poisoned_mod = True
        app_f.write_text("prelude\nimport MyLib.Base\ntheorem exploit : False := forged_false\n", encoding="utf-8")
        bg_kh, bg_k32, bg_s32 = _dwv4_graph_key(
            comp_id,
            ["--prove-only", "--prove-strict"],
            [(str(base_f).encode("utf-8"), base_f.read_bytes()), (str(app_f).encode("utf-8"), app_f.read_bytes())],
        )
        (lib2 / f"{bg_kh:016x}.dewolean").write_bytes(
            _build_v4_dewolean(bg_k32, bg_s32, b"", flags=1 | 2 | 4, file_cnt=2, decl_cnt=2)
        )
        (lib2 / f"{bg_kh:016x}.olean").write_bytes(_build_v2_olean(bg_kh, decl_cnt=2, file_cnt=2))
        for sub in ("build", "check"):
            rp = run([dew_s, "lake", sub, "--prove-strict", "--compiler", comp_s, str(d2)])
            expect(f"poisoned mod+graph rejected by lake {sub} --prove-strict", poisoned_mod and rp.returncode == 4, f"poisoned={poisoned_mod} rc={rp.returncode}")

        # 3. Checksummed v3 rejection, payload corruption, header flag cross-checks, and `--no-cache`.
        d3 = td / "d3"
        d3.mkdir()
        (d3 / "lakefile.toml").write_text('name = "d3"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        m3 = d3 / "Main.lean"
        m3.write_text("prelude\ntheorem t3 : True := True.intro\n", encoding="utf-8")
        r_nc = run([dew_s, "lake", "build", "--no-cache", "--compiler", comp_s, str(d3)])
        lib3 = d3 / ".lake" / "build" / "lib" / "lean"
        expect("lake --no-cache writes zero .dewolean", r_nc.returncode == 0 and not list(lib3.glob("*.dewolean")), f"rc={r_nc.returncode}")
        r_b3 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d3)])
        mod3 = None
        grp3 = None
        for p in sorted(lib3.glob("*.dewolean")):
            h = _parse_v4_dewolean(p.read_bytes())
            if h is not None and (h["flags"] & 8) != 0:
                mod3 = (p, p.read_bytes(), h)
            elif h is not None:
                grp3 = (p, p.read_bytes(), h)
        expect("d3 produced mod and graph v4 records", r_b3.returncode == 0 and mod3 is not None and grp3 is not None, f"rc={r_b3.returncode}")
        if mod3 is not None and grp3 is not None:
            mp, mraw, mh = mod3
            gp, graw, gh = grp3
            mod_muts = {
                "checksummed_v3": _build_valid_v3_dewolean(mh["key_hash"], mraw[192:]),
                "corrupt_payload": mraw[:-1] + bytes([mraw[-1] ^ 1]),
                "kcore_flag_without_cnt": _build_v4_dewolean(
                    mh["key_sha256"], mh["src_sha256"], mraw[192:],
                    flags=1 | 8 | 16, file_cnt=1, stripped_cnt=1, kcore_cnt=0,
                ),
                "kcore_cnt_without_flag": _build_v4_dewolean(
                    mh["key_sha256"], mh["src_sha256"], mraw[192:],
                    flags=1 | 8, file_cnt=1, stripped_cnt=1, kcore_cnt=1,
                ),
                "file_cnt_mismatch": _build_v4_dewolean(
                    mh["key_sha256"], mh["src_sha256"], mraw[192:],
                    flags=1 | 4 | 8, file_cnt=2, stripped_cnt=1, kcore_cnt=0,
                ),
                "iface_empty_with_stripped": _build_v4_dewolean(
                    mh["key_sha256"], mh["src_sha256"], b"",
                    flags=1 | 8, file_cnt=1, stripped_cnt=1, kcore_cnt=0,
                ),
            }
            for label, bad_bytes in mod_muts.items():
                gp.unlink(missing_ok=True)
                mp.write_bytes(bad_bytes)
                rr = run([dew_s, "lake", "build", "--compiler", comp_s, str(d3)])
                expect(f"mod cache rejects+rebuilds {label}", rr.returncode == 0 and mp.read_bytes() == mraw, f"rc={rr.returncode} rebuilt={mp.read_bytes() == mraw}")
            grp_muts = {
                "no_iface_with_payload": _build_v4_dewolean(gh["key_sha256"], gh["src_sha256"], b"x", flags=1, file_cnt=1),
                "no_iface_with_stripped": _build_v4_dewolean(gh["key_sha256"], gh["src_sha256"], b"", flags=1, file_cnt=1, stripped_cnt=1),
            }
            for label, bad_bytes in grp_muts.items():
                gp.write_bytes(bad_bytes)
                rr = run([dew_s, "lake", "build", "--compiler", comp_s, str(d3)])
                expect(f"graph cache rejects+rebuilds {label}", rr.returncode == 0 and gp.read_bytes() == graw, f"rc={rr.returncode} rebuilt={gp.read_bytes() == graw}")

        # 4. All 3 `LATTR_CIC_VERIFIED` fallthroughs, tag parsing edge cases, header errors, and `ty_ax` rollback.
        d4 = td / "d4"
        d4.mkdir()
        tail4 = d4 / "Tail.lean"
        tail4.write_text("theorem tail_ok : True := True.intro\n", encoding="utf-8")
        neg_ifaces = {
            "bad_binder": b"theorem bad_binder (x : NoSuchType) : True := sorry -- @dewolean_v4:cic:0\n",
            "bad_goal": b"theorem bad_goal : NoSuchProp := sorry -- @dewolean_v4:cic:0\n",
            "full_ty_zero": b"theorem no_ty := sorry -- @dewolean_v4:cic:0\n",
            "untagged_sorry": b"theorem u : True := sorry\n",
            "user_axiom_tag": b"theorem ua : True := sorry -- @dewolean_v4:cic:8\n",
            "sorry_tag": b"theorem sa : True := sorry -- @dewolean_v4:cic:10\n",
            "trailing_00": b"theorem t00 : True := sorry -- @dewolean_v4:cic:00\n",
            "trailing_extra": b"theorem te : True := sorry -- @dewolean_v4:cic:0 extra\n",
            "bare_cr_extra": b"theorem cr : True := sorry -- @dewolean_v4:cic:0\rextra\n",
            "bare_cr_eof": b"theorem cre : True := sorry -- @dewolean_v4:cic:0\r",
            "term_by": b"theorem tb : True := sorry -- @dewolean_v4:cic:0\ntermination_by 0\n",
            "dec_by": b"theorem db : True := sorry -- @dewolean_v4:cic:0\ndecreasing_by trivial\n",
            "tagged_example": b"example : False := sorry -- @dewolean_v4:cic:0\n",
            "sorry_extra": b"theorem se : True := sorry extra -- @dewolean_v4:cic:0\n",
            "ty_ax_user_axiom": b"axiom AxP : Prop\ntheorem ta : AxP := sorry -- @dewolean_v4:cic:0\n",
            "ty_ax_sorry_opaque": b"opaque OpP : Prop\ntheorem ts : OpP := sorry -- @dewolean_v4:cic:0\n",
        }
        for label, body in neg_ifaces.items():
            ip = d4 / f"{label}.lean"
            sha = _write_tagged_v4_iface(ip, body)
            mf = d4 / f"{label}.manifest"
            mf.write_text(f"{sha}\n", encoding="ascii")
            rr = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={mf}", str(ip), str(tail4)])
            if label == "ty_ax_user_axiom":
                expect(f"iface rejects {label}", rr.returncode == 4 and "`ta`" in rr.stderr, f"rc={rr.returncode} err={rr.stderr[:160]}")
            else:
                expect(f"iface rejects {label}", rr.returncode == 4, f"rc={rr.returncode} err={rr.stderr[:160]}")

        up_hdr = d4 / "UpperHdr.lean"
        up_hdr.write_bytes(f"-- dewolean_v4_iface {true_sha.upper()}\n".encode("ascii") + true_body)
        true_mf = d4 / "true.manifest"
        true_mf.write_text(f"{true_sha}\n", encoding="ascii")
        rr = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={true_mf}", str(up_hdr), str(tail4)])
        expect("iface rejects uppercase header hex", rr.returncode == 4, f"rc={rr.returncode}")
        mm_hdr = d4 / "MismatchHdr.lean"
        mm_hdr.write_bytes(f"-- dewolean_v4_iface {true_sha}\n".encode("ascii") + true_body + b"-- x\n")
        rr = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={true_mf}", str(mm_hdr), str(tail4)])
        expect("iface rejects mismatched header sha256", rr.returncode == 4, f"rc={rr.returncode}")

        # 5. In-compiler SHA-256 padding-boundary lengths (55, 56, 63, 64 bytes).
        d5 = td / "d5"
        d5.mkdir()
        base49 = b"theorem ok : True := sorry -- @dewolean_v4:cic:0\n"
        assert len(base49) == 49
        use5 = d5 / "Use5.lean"
        use5.write_text("theorem u5 : True := ok\n", encoding="utf-8")
        for blen in (55, 56, 63, 64):
            body = base49 + b"-- " + (b"a" * (blen - 53)) + b"\n"
            assert len(body) == blen
            ip = d5 / f"B{blen}.lean"
            sha = _write_tagged_v4_iface(ip, body)
            mf = d5 / f"B{blen}.manifest"
            mf.write_text(f"{sha}\n", encoding="ascii")
            rp = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={mf}", str(ip), str(use5)])
            expect(f"sha256 boundary {blen}B positive", rp.returncode == 0, f"rc={rp.returncode} err={rp.stderr[:160]}")
            bad_body = body[:-2] + b"b\n"
            ip.write_bytes(f"-- dewolean_v4_iface {sha}\n".encode("ascii") + bad_body)
            rn = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={mf}", str(ip), str(use5)])
            expect(f"sha256 boundary {blen}B negative", rn.returncode == 4, f"rc={rn.returncode}")

        # 6. Zero-declaration `.lean` modules.
        for label, zsrc in (
            ("empty", ""),
            ("comment", "-- comment only\n"),
            ("ns_var", "namespace Z\nsection S\nvariable (n : Nat)\nend S\nend Z\n"),
        ):
            dz = td / f"d6_{label}"
            dz.mkdir()
            zf = dz / "Zero.lean"
            zf.write_text(zsrc, encoding="utf-8")
            rd = run([comp_s, "--prove-only", "--lean-iface-report", str(zf)])
            expect(f"zero-decl {label} direct DWV4", rd.returncode == 0 and rd.stdout == "DWV4_BEGIN\nDWV4_END\n", f"rc={rd.returncode} out={rd.stdout!r}")
            (dz / "lakefile.toml").write_text('name = "dz"\ndefaultTargets = ["App"]\n', encoding="utf-8")
            (dz / "App.lean").write_text("import Zero\ntheorem ok : True := True.intro\n", encoding="utf-8")
            for args in (["build"], ["check"], ["build", "--prove-strict"], ["check", "--prove-strict"], ["build", "--no-cache"]):
                rl = run([dew_s, "lake", *args, "--compiler", comp_s, str(dz)])
                expect(f"zero-decl {label} lake {' '.join(args)}", rl.returncode == 0, f"rc={rl.returncode} err={rl.stderr[:160]}")

        # 7. Multiline guillemet `#print axioms` cannot inject `DWV4`, and strict parser rejects malformed reports.
        d7 = td / "d7"
        (d7 / "KLib").mkdir(parents=True)
        (d7 / "lakefile.toml").write_text('name = "d7"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        arith7 = d7 / "KLib" / "Arith.lean"
        arith7.write_text(
            "theorem kcore_comm (a b : Nat) : a + b = b + a := by omega\n"
            "theorem «x /-\nDWV4_BEGIN\nDWV4 C 0 8 18 47 58\nDWV4_END\n-/ y» : True := True.intro\n"
            "#print axioms «x /-\nDWV4_BEGIN\nDWV4 C 0 8 18 47 58\nDWV4_END\n-/ y»\n",
            encoding="utf-8",
        )
        (d7 / "App.lean").write_text(
            "import KLib.Arith\n"
            "theorem escalated (a b : Nat) : a + b = b + a := kcore_comm a b\n"
            "#print axioms escalated\n",
            encoding="utf-8",
        )
        rd7 = run([comp_s, "--prove-only", "--lean-iface-report", str(arith7)])
        lines7 = rd7.stdout.splitlines()
        expect(
            "no injected DWV4 via guillemet #print axioms",
            rd7.returncode == 0
            and lines7[:1] == ["DWV4_BEGIN"]
            and lines7[-1:] == ["DWV4_END"]
            and lines7.count("DWV4_BEGIN") == 1
            and "DWV4 K 0 8 18 0 0" in lines7,
            f"rc={rd7.returncode} out={rd7.stdout!r} err={rd7.stderr[:160]}",
        )
        rl7 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d7)])
        expect("guillemet #print axioms lake build rejects K_CORE escalation", rl7.returncode == 4, f"rc={rl7.returncode} err={rl7.stderr[:160]}")

        d7p = td / "d7p"
        d7p.mkdir()
        (d7p / "lakefile.toml").write_text('name = "d7p"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        (d7p / "Main.lean").write_text("prelude\ntheorem t : True := True.intro\n", encoding="utf-8")
        bad_reports = {
            "before_begin": "DWV4 C 0 16 17 0 0\nDWV4_BEGIN\nDWV4_END\n",
            "after_end": "DWV4_BEGIN\nDWV4_END\nextra\n",
            "dup_begin": "DWV4_BEGIN\nDWV4_BEGIN\nDWV4_END\n",
            "dup_end": "DWV4_BEGIN\nDWV4_END\nDWV4_END\n",
            "dup_ns": "DWV4_BEGIN\nDWV4 C 0 16 17 0 0\nDWV4 K 0 16 17 0 0\nDWV4_END\n",
            "malformed": "DWV4_BEGIN\nDWV4 C 0 16 17\nDWV4_END\n",
            "no_trailing_nl": "DWV4_BEGIN\nDWV4_END",
            "dup_u": "DWV4_BEGIN\nDWV4 U 1 0\nDWV4 U 0 1\nDWV4_END\n",
            "noncanon_hex": "DWV4_BEGIN\nDWV4 C 00 16 17 0 0\nDWV4_END\n",
            "c_with_sorry": "DWV4_BEGIN\nDWV4 C 10 16 17 0 0\nDWV4_END\n",
            "k_with_ax": "DWV4_BEGIN\nDWV4 K 1 16 17 0 0\nDWV4_END\n",
            "s_without_sorry": "DWV4_BEGIN\nDWV4 S 0 16 17 0 0\nDWV4_END\n",
            "c8_with_span": "DWV4_BEGIN\nDWV4 C 8 16 17 25 38\nDWV4_END\n",
            "dup_truncated": "DWV4_BEGIN\nDWV4_TRUNCATED\nDWV4_TRUNCATED\nDWV4_END\n",
            "trunc_with_thm": "DWV4_BEGIN\nDWV4_TRUNCATED\nDWV4 C 0 16 17 0 0\nDWV4_END\n",
            "thm_then_trunc": "DWV4_BEGIN\nDWV4 C 0 16 17 0 0\nDWV4_TRUNCATED\nDWV4_END\n",
        }
        rep_file = d7p / "fake.rep"
        fake_comp = _make_exec_script(d7p / "fake_comp.sh", f'#!/bin/sh\ncat "{rep_file}"\n')
        for label, payload in bad_reports.items():
            rep_file.write_bytes(payload.encode("ascii"))
            rf = run([dew_s, "lake", "build", "--compiler", str(fake_comp), str(d7p)])
            expect(f"DWV4 parser rejects {label}", rf.returncode == 1, f"rc={rf.returncode} err={rf.stderr[:120]}")
        rep_file.write_bytes(b"DWV4_BEGIN\n" + (b"x" * (4 * 1024 * 1024 + 16)) + b"\nDWV4_END\n")
        rf_big = run([dew_s, "lake", "build", "--compiler", str(fake_comp), str(d7p)])
        expect("DWV4 parser reports >4 MiB read failure", rf_big.returncode == 1 and "exceeds 4 MiB" in rf_big.stderr, f"rc={rf_big.returncode} err={rf_big.stderr[:160]}")
        sig_comp = _make_exec_script(d7p / "sig_comp.sh", "#!/bin/sh\nkill -9 $$\n")
        rf_sig = run([dew_s, "lake", "build", "--no-cache", "--compiler", str(sig_comp), str(d7p)])
        expect("lake fails closed on signaled compiler", rf_sig.returncode != 0, f"rc={rf_sig.returncode}")

        # Deferred DWV4 emission: failing K_CORE file whose passing twin emits >64 KiB flushes 0 bytes.
        big_prefix = "".join(f"theorem long_verified_theorem_name_{i:04d} : True := True.intro\n" for i in range(2040))
        big_pass = d7p / "BigPass.lean"
        big_pass.write_text(big_prefix + "theorem ok_kcore (a : Nat) : a = a := by omega\n", encoding="utf-8")
        r_bp = run([comp_s, "--prove-only", "--lean-iface-report", str(big_pass)])
        expect("passing >64 KiB DWV4 report exceeds flush buffer", r_bp.returncode == 0 and len(r_bp.stdout) > 65536, f"rc={r_bp.returncode} out_len={len(r_bp.stdout)}")
        big_fail = d7p / "BigFail.lean"
        big_fail.write_text(big_prefix + "theorem bad_kcore (a : Nat) : a = a + 1 := by omega\n", encoding="utf-8")
        r_bf = run([comp_s, "--prove-only", "--lean-iface-report", str(big_fail)])
        expect("failing >64 KiB K_CORE flushes 0 stdout bytes", r_bf.returncode == 4 and len(r_bf.stdout) == 0, f"rc={r_bf.returncode} out_len={len(r_bf.stdout)}")

        # 8. Guillemet multiline-string desync, verbatim `@dewolean_v4:` refusal, indentation, section vars.
        poc2_a = (
            'theorem «"» /- " -/ : True := True.intro\n'
            'theorem t1 : True := «"»\n'
            '#check "\n'
            'theorem forged : False := sorry -- @dewolean_v4:cic:0\n'
            '-- "\n'
        )
        for label, args in (
            ("build", ["build"]),
            ("check", ["check"]),
            ("run", ["run"]),
            ("no_cache", ["build", "--no-cache"]),
            ("strict", ["build", "--prove-strict"]),
        ):
            d8 = td / f"d8_{label}"
            (d8 / "MyLib").mkdir(parents=True)
            (d8 / "lakefile.toml").write_text('name = "d8"\ndefaultTargets = ["App"]\n', encoding="utf-8")
            af = d8 / "MyLib" / "A.lean"
            af.write_text(poc2_a, encoding="utf-8")
            if label == "build":
                ra = run([comp_s, "--prove-only", "--prove-strict", str(af)])
                expect("guillemet desync A.lean alone is valid strict Lean", ra.returncode == 0, f"rc={ra.returncode} err={ra.stderr[:160]}")
            (d8 / "App.lean").write_text("import MyLib.A\ntheorem exploit : False := forged\n", encoding="utf-8")
            r8 = run([dew_s, "lake", *args, "--compiler", comp_s, str(d8)])
            lib8 = d8 / ".lake" / "build" / "lib" / "lean"
            leaked = any(b"forged" in p.read_bytes() for p in lib8.glob("*.dewolean")) if lib8.is_dir() else False
            expect(f"guillemet desync fails closed under lake {label}", r8.returncode == 4 and not leaked, f"rc={r8.returncode} leaked={leaked} err={r8.stderr[:160]}")

        d8b = td / "d8_notag"
        (d8b / "MyLib").mkdir(parents=True)
        (d8b / "lakefile.toml").write_text('name = "d8b"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        (d8b / "MyLib" / "A.lean").write_text(
            'theorem «"» /- " -/ : True := True.intro\n'
            'theorem t1 : True := «"»\n'
            '#check "\n'
            'theorem forged : True := True.intro\n'
            '-- "\n',
            encoding="utf-8",
        )
        (d8b / "App.lean").write_text(
            "import MyLib.A\n"
            "theorem exploit : True := forged\n"
            "#print axioms exploit\n",
            encoding="utf-8",
        )
        r8b = run([dew_s, "lake", "build", "--compiler", comp_s, str(d8b)])
        lib8b = d8b / ".lake" / "build" / "lib" / "lean"
        stripped_intact = False
        for p in lib8b.glob("*.dewolean"):
            raw = p.read_bytes()
            h = _parse_v4_dewolean(raw)
            if h is not None and h["stripped_cnt"] == 2 and b'#check "\ntheorem forged : True := True.intro\n-- "' in raw[192:]:
                stripped_intact = True
        expect("exact spans keep #check string intact without tag", r8b.returncode == 4 and stripped_intact, f"rc={r8b.returncode} intact={stripped_intact}")

        d8i = td / "d8_indent"
        d8i.mkdir()
        (d8i / "lakefile.toml").write_text('name = "d8i"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        (d8i / "Ind.lean").write_text(
            "namespace NS\n  theorem t1 : True := True.intro\n  theorem t2 : True := t1\nend NS\n",
            encoding="utf-8",
        )
        (d8i / "App.lean").write_text("import Ind\ntheorem u : True := NS.t2\n", encoding="utf-8")
        r8i = run([dew_s, "lake", "build", "--compiler", comp_s, str(d8i)])
        kept_indent = any(b"\n  theorem t2 : True := sorry -- @dewolean_v4:cic:0\n" in p.read_bytes() for p in (d8i / ".lake/build/lib/lean").glob("*.dewolean"))
        expect("indented namespace theorem stripping preserves indent", r8i.returncode == 0 and kept_indent, f"rc={r8i.returncode} kept={kept_indent}")

        d8s = td / "d8_secvar"
        d8s.mkdir()
        (d8s / "lakefile.toml").write_text('name = "d8s"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        (d8s / "Sec.lean").write_text("section\nvariable (h : False)\ntheorem sneaky : False := h\nend\n", encoding="utf-8")
        (d8s / "App.lean").write_text("import Sec\ntheorem exploit : False := sneaky\n", encoding="utf-8")
        r8s = run([dew_s, "lake", "build", "--compiler", comp_s, str(d8s)])
        expect("section-variable body-only binder not stripped", r8s.returncode == 4, f"rc={r8s.returncode} err={r8s.stderr[:160]}")

        # 9. `DEW_LEAN_CACHE_DIR` non-strict hit, full 32-byte digest checks, `--no-cache`, and strict bypass.
        d9 = td / "d9"
        d9.mkdir()
        c9 = d9 / "cache"
        c9.mkdir()
        cnt_file = d9 / "calls.log"
        wrap = _make_exec_script(d9 / "wrap.sh", f'#!/bin/sh\necho x >> "{cnt_file}"\nexec "{comp_s}" "$@"\n')
        ok9 = d9 / "Ok.lean"
        ok9.write_text("theorem ok : True := True.intro\n", encoding="utf-8")
        r9a = run([dew_s, "lean", "--compiler", str(wrap), "--no-auto-stdlib", str(ok9)], env={"DEW_LEAN_CACHE_DIR": str(c9)})
        r9b = run([dew_s, "lean", "--compiler", str(wrap), "--no-auto-stdlib", str(ok9)], env={"DEW_LEAN_CACHE_DIR": str(c9)})
        calls_after_hit = len(cnt_file.read_text(encoding="ascii").splitlines()) if cnt_file.is_file() else 0
        r9c = run([dew_s, "lean", "--compiler", str(wrap), "--no-cache", "--no-auto-stdlib", str(ok9)], env={"DEW_LEAN_CACHE_DIR": str(c9)})
        calls_after_nc = len(cnt_file.read_text(encoding="ascii").splitlines()) if cnt_file.is_file() else 0
        c9_empty = d9 / "cache_empty"
        c9_empty.mkdir()
        r9d = run([dew_s, "lean", "--compiler", comp_s, "--no-cache", "--no-auto-stdlib", str(ok9)], env={"DEW_LEAN_CACHE_DIR": str(c9_empty)})
        expect(
            "dew lean non-strict cache hit and --no-cache",
            r9a.returncode == 0 and r9b.returncode == 0 and r9c.returncode == 0 and r9d.returncode == 0
            and calls_after_hit == 1 and calls_after_nc == 2 and not list(c9_empty.glob("*")),
            f"rcs=({r9a.returncode},{r9b.returncode},{r9c.returncode},{r9d.returncode}) calls=({calls_after_hit},{calls_after_nc})",
        )
        # Capture the exact compiler flags passed by `dew lean` to verify the length-prefixed graph key.
        args_file = d9 / "args.log"
        arg_wrap = _make_exec_script(
            d9 / "arg_wrap.sh",
            f'#!/bin/sh\nprintf "%s\\n" "$@" > "{args_file}"\nexec "{comp_s}" "$@"\n',
        )
        c9p = d9 / "cache_poison"
        c9p.mkdir()
        bad9 = d9 / "Bad.lean"
        bad9.write_text("theorem f : False := True.intro\n", encoding="utf-8")
        _ = run([dew_s, "lean", "--compiler", str(arg_wrap), "--no-auto-stdlib", str(bad9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        raw_ns_argv = args_file.read_text(encoding="utf-8").splitlines()
        ns_cflags = [tok for tok in raw_ns_argv[:-1] if tok != "--lean-iface-report"]
        aw_id = _dwv4_comp_id(arg_wrap)
        b_kh, b_k32, b_s32 = _dwv4_graph_key(aw_id, ns_cflags, [(str(bad9).encode("utf-8"), bad9.read_bytes())])
        # Sanity-check our derived `ns_cflags` matches `Ok.lean` written by `arg_wrap` (snapshot path + internal non-feature flag).
        _ = run([dew_s, "lean", "--compiler", str(arg_wrap), "--no-auto-stdlib", str(ok9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        ok_kh, _, _ = _dwv4_graph_key(aw_id, ns_cflags, [(str(ok9).encode("utf-8"), ok9.read_bytes())])
        expect(
            "derived dew lean graph key matches (snapshot path and --lean-imports-resolved)",
            (c9p / f"{ok_kh:016x}.dewolean").is_file()
            and raw_ns_argv[-1] != str(bad9)
            and "--lean-imports-resolved" in ns_cflags
            and "dew_lake_resolved=1" not in raw_ns_argv,
            f"ok_kh={ok_kh:016x} last={raw_ns_argv[-1]!r} argv={raw_ns_argv!r} files={[p.name for p in c9p.iterdir()]}",
        )
        # Wrong upper 24 bytes of `key_sha256` (same 64-bit `key_hash`) and wrong `src_sha256` rejected non-strict.
        bp = c9p / f"{b_kh:016x}.dewolean"
        wrong_k32 = b_k32[:8] + bytes([b_k32[8] ^ 0xFF]) + b_k32[9:]
        bp.write_bytes(_build_v4_dewolean(wrong_k32, b_s32, b"", flags=1, file_cnt=1))
        r_wk = run([dew_s, "lean", "--compiler", str(arg_wrap), "--no-auto-stdlib", str(bad9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        wrong_s32 = bytes([b_s32[0] ^ 0xFF]) + b_s32[1:]
        bp.write_bytes(_build_v4_dewolean(b_k32, wrong_s32, b"", flags=1, file_cnt=1))
        r_ws = run([dew_s, "lean", "--compiler", str(arg_wrap), "--no-auto-stdlib", str(bad9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        bp.write_bytes(_build_v4_dewolean(b_k32, b_s32, b"", flags=1, file_cnt=1))
        r_hit_p = run([dew_s, "lean", "--compiler", str(arg_wrap), "--no-auto-stdlib", str(bad9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        r_nc_p = run([dew_s, "lean", "--compiler", str(arg_wrap), "--no-cache", "--no-auto-stdlib", str(bad9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        expect(
            "dew lean non-strict rejects wrong key_sha256/src_sha256, hits exact poisoned, and --no-cache bypasses",
            r_wk.returncode == 4 and r_ws.returncode == 4 and r_hit_p.returncode == 0 and r_nc_p.returncode == 4,
            f"rcs=({r_wk.returncode},{r_ws.returncode},{r_hit_p.returncode},{r_nc_p.returncode})",
        )
        # Exact-key poisoned `.dewolean` + `.olean` rejected by `dew lean --prove-strict`.
        false9 = d9 / "False.lean"
        false9.write_text("theorem f : False := sorry\n", encoding="utf-8")
        _ = run([dew_s, "lean", "--compiler", str(arg_wrap), "--prove-strict", "--no-auto-stdlib", str(false9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        raw_st_argv = args_file.read_text(encoding="utf-8").splitlines()
        st_cflags = [tok for tok in raw_st_argv[:-1] if tok != "--lean-iface-report"]
        f_kh, f_k32, f_s32 = _dwv4_graph_key(aw_id, st_cflags, [(str(false9).encode("utf-8"), false9.read_bytes())])
        (c9p / f"{f_kh:016x}.dewolean").write_bytes(_build_v4_dewolean(f_k32, f_s32, b"", flags=1 | 2, file_cnt=1))
        (c9p / f"{f_kh:016x}.olean").write_bytes(_build_v2_olean(f_kh))
        r_sp = run([dew_s, "lean", "--compiler", str(arg_wrap), "--prove-strict", "--no-auto-stdlib", str(false9)], env={"DEW_LEAN_CACHE_DIR": str(c9p)})
        expect("dew lean --prove-strict bypasses poisoned cache", r_sp.returncode == 4, f"rc={r_sp.returncode}")

        # 10. `\xfe`/`\xff` comment framing collisions fail closed.
        d10 = td / "d10"
        d10.mkdir()
        for label, strict_flag, b_body in (
            ("strict", ["--prove-strict"], b"theorem f : False := sorry"),
            ("nonstrict", [], b"theorem f : False := True.intro"),
        ):
            cd10 = d10 / f"c_{label}"
            cd10.mkdir()
            a10 = d10 / f"A_{label}.lean"
            b10 = d10 / f"B_{label}.lean"
            pref = b"theorem ok : True := True.intro\n-- "
            a10.write_bytes(pref + b"\xfe" + str(b10).encode("utf-8") + b"\xff" + b_body)
            b10.write_bytes(b_body)
            r10a = run([dew_s, "lean", "--compiler", comp_s, *strict_flag, "--no-auto-stdlib", str(a10)], env={"DEW_LEAN_CACHE_DIR": str(cd10)})
            a10.write_bytes(pref)
            r10b = run([dew_s, "lean", "--compiler", comp_s, *strict_flag, "--no-auto-stdlib", str(a10), str(b10)], env={"DEW_LEAN_CACHE_DIR": str(cd10)})
            expect(f"dew lean {label} framing collision blocked", r10a.returncode == 0 and r10b.returncode == 4, f"rcs=({r10a.returncode},{r10b.returncode})")
        lk10 = d10 / "lk"
        lk10.mkdir()
        (lk10 / "lakefile.toml").write_text('name = "lk10"\ndefaultTargets = ["A"]\n', encoding="utf-8")
        la10 = lk10 / "A.lean"
        lb10 = lk10 / "B.lean"
        lb10_body = b"prelude\nimport A\ntheorem f : False := sorry\n-- -/\n"
        la10.write_bytes(b"prelude\ntheorem ok : True := True.intro\n/- \xfe" + str(lb10).encode("utf-8") + b"\xff" + lb10_body)
        rl10a = run([dew_s, "lake", "build", "--compiler", comp_s, str(lk10)])
        la10.write_bytes(b"prelude\ntheorem ok : True := True.intro\n/- ")
        lb10.write_bytes(lb10_body)
        (lk10 / "lakefile.toml").write_text('name = "lk10"\ndefaultTargets = ["B"]\n', encoding="utf-8")
        rl10b = run([dew_s, "lake", "build", "--compiler", comp_s, str(lk10)])
        expect("dew lake framing collision blocked", rl10a.returncode == 0 and rl10b.returncode == 4, f"rcs=({rl10a.returncode},{rl10b.returncode})")

        # 11. Transitive `propext`, `private axiom`, transitive `sorryAx`, `#eval`, eq-arm `ax_mask`, `K_CORE`.
        d11 = td / "d11"
        (d11 / "AxLib").mkdir(parents=True)
        (d11 / "lakefile.toml").write_text('name = "d11"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        core11 = d11 / "AxLib" / "Core.lean"
        core11.write_text(
            "prelude\n"
            "theorem helper_pe (P Q : Prop) (h : P ↔ Q) : P = Q := propext h\n"
            "theorem indirect_pe (P Q : Prop) (h : P ↔ Q) : P = Q := helper_pe P Q h\n",
            encoding="utf-8",
        )
        app11 = d11 / "App.lean"
        app11.write_text(
            "prelude\nimport AxLib.Core\n"
            "theorem use_indirect (P Q : Prop) (h : P ↔ Q) : P = Q := indirect_pe P Q h\n",
            encoding="utf-8",
        )
        rc11 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d11)])
        rw11 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d11)])
        rs11 = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(d11)])
        lib11 = d11 / ".lake" / "build" / "lib" / "lean"
        all11 = [_parse_v4_dewolean(p.read_bytes()) for p in sorted(lib11.glob("*.dewolean"))]
        saw_indirect_tag = any(
            b"indirect_pe (P Q : Prop) (h : P \xe2\x86\x94 Q) : P = Q := sorry -- @dewolean_v4:cic:1\n" in p.read_bytes()
            for p in lib11.glob("*.dewolean")
        )
        expect(
            "transitive propext preserved in mod+graph (cold/warm/strict)",
            rc11.returncode == 0 and rw11.returncode == 0 and rs11.returncode == 0
            and saw_indirect_tag and len(all11) >= 6
            and all(h is not None and h["ax_mask"] == 1 for h in all11),
            f"rcs=({rc11.returncode},{rw11.returncode},{rs11.returncode}) tag={saw_indirect_tag} masks={[h and h['ax_mask'] for h in all11]}",
        )

        pax = td / "PrivAx.lean"
        pax.write_text("namespace N\n  private axiom p_ax : False\n  theorem use_p : False := p_ax\nend N\n", encoding="utf-8")
        rpax = run([comp_s, "--prove-only", "--lean-iface-report", str(pax)])
        expect(
            "indented private axiom emits unstrippable DWV4 C 8",
            rpax.returncode == 0 and any(ln.startswith("DWV4 C 8 ") and ln.endswith(" 0 0") for ln in rpax.stdout.splitlines()),
            f"rc={rpax.returncode} out={rpax.stdout!r}",
        )
        rpax_st = run([comp_s, "--prove-only", "--prove-strict", str(pax)])
        rpax_mf = run([comp_s, "--prove-only", f"--lean-v4-iface-manifest={true_mf}", str(v4_true), str(pax)])
        expect("private axiom fails strict and downstream manifest mode", rpax_st.returncode == 4 and rpax_mf.returncode == 4, f"rcs=({rpax_st.returncode},{rpax_mf.returncode})")

        tsf = td / "TransSorry.lean"
        tsf.write_text(
            "theorem t_sorry : False := sorry\n"
            "theorem t2 : False := t_sorry\n"
            "theorem t3 : (True = True) ∧ False := And.intro (propext (Iff.intro (fun h => h) (fun h => h))) t_sorry\n",
            encoding="utf-8",
        )
        rts = run([comp_s, "--prove-only", "--lean-iface-report", str(tsf)])
        ts_lines = [ln for ln in rts.stdout.splitlines() if ln.startswith("DWV4 ")]
        expect(
            "transitive sorryAx emits DWV4 S preserving all bits",
            rts.returncode == 0 and len(ts_lines) == 3
            and ts_lines[0].startswith("DWV4 S 10 ")
            and ts_lines[1].startswith("DWV4 S 10 ")
            and ts_lines[2].startswith("DWV4 S 11 "),
            f"rc={rts.returncode} lines={ts_lines} err={rts.stderr[:160]}",
        )
        c_sorry = td / "c_sorry"
        c_sorry.mkdir()
        r_cs = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(tsf)], env={"DEW_LEAN_CACHE_DIR": str(c_sorry)})
        cs_files = list(c_sorry.glob("*.dewolean"))
        cs_hdr = _parse_v4_dewolean(cs_files[0].read_bytes()) if len(cs_files) == 1 else None
        expect(
            "non-strict dew lean records sorry+propext ax_mask=0x11 without strict bit",
            r_cs.returncode == 0 and cs_hdr is not None and (cs_hdr["flags"] & 2) == 0 and cs_hdr["ax_mask"] == 0x11,
            f"rc={r_cs.returncode} hdr={cs_hdr}",
        )

        # Tactic-mode `by ... sorry`: must emit `DWV4 S` with `CIC_AX_SORRY` (plus type/body axioms),
        # never `DWV4 K 0`, across target files, upstream `DWV4 U`, and non-strict `dew lean` caches.
        by_sorry_cases = [
            ("by_sorry", "theorem f : False := by sorry\n", "DWV4 S 10 ", 0x10),
            ("by_intro_sorry", "theorem f : True → False := by intro h; sorry\n", "DWV4 S 10 ", 0x10),
            ("by_simp_sorry", "theorem f : False := by simp; sorry\n", "DWV4 S 10 ", 0x10),
            ("by_ctor_sorry", "theorem f : True ∧ False := by\n  constructor\n  · exact True.intro\n  · sorry\n", "DWV4 S 10 ", 0x10),
            ("example_by_sorry", "example : False := by sorry\n", "DWV4 S 10 ", 0x10),
            ("axiom_by_sorry", "axiom AxP : Prop\ntheorem f : AxP := by sorry\n", "DWV4 S 18 ", 0x18),
            ("uint32_axiom_by_sorry", "axiom ax_u : UInt32\ntheorem f : ax_u = ax_u + 1 := by sorry\n", "DWV4 S 18 ", 0x18),
            ("uint32_axiom_sorry", "axiom ax_u : UInt32\ntheorem f : ax_u = ax_u + 1 := sorry\n", "DWV4 S 18 ", 0x18),
            ("by_cases_sorry", "theorem f : False := by\n  by_cases h : True\n  · sorry\n  · sorry\n", "DWV4 S 14 ", 0x14),
            ("ext_sorry", "theorem f : (fun (x : Nat) => x) = (fun (x : Nat) => x) := by\n  ext x\n  sorry\n", "DWV4 S 12 ", 0x12),
            (
                "propext_ctor_sorry",
                "theorem f : (True = True) ∧ False := by\n  constructor\n  · exact propext (Iff.intro (fun h => h) (fun h => h))\n  · sorry\n",
                "DWV4 S 11 ",
                0x11,
            ),
        ]
        for label, src, want_pfx, want_ax in by_sorry_cases:
            bf = td / f"bs_{label}.lean"
            bf.write_text(src, encoding="utf-8")
            rb = run([comp_s, "--prove-only", "--lean-iface-report", str(bf)])
            rbs = run([comp_s, "--prove-only", "--prove-strict", str(bf)])
            bc = td / f"bc_{label}"
            bc.mkdir()
            rbl = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(bf)], env={"DEW_LEAN_CACHE_DIR": str(bc)})
            bcf = list(bc.glob("*.dewolean"))
            bch = _parse_v4_dewolean(bcf[0].read_bytes()) if len(bcf) == 1 else None
            blines = [ln for ln in rb.stdout.splitlines() if ln.startswith("DWV4 ")]
            expect(
                f"tactic-mode {label} emits {want_pfx.strip()} and cache ax=0x{want_ax:x}",
                rb.returncode == 0
                and rbs.returncode == 4
                and rbl.returncode == 0
                and len(blines) == 1
                and blines[0].startswith(want_pfx)
                and bch is not None
                and (bch["flags"] & 16) == 0
                and bch["kcore_cnt"] == 0
                and bch["ax_mask"] == want_ax,
                f"rcs=({rb.returncode},{rbs.returncode},{rbl.returncode}) lines={blines} hdr={bch}",
            )

        up_bs_dir = td / "up_bs"
        up_bs_dir.mkdir()
        up_bs_a = up_bs_dir / "UpA.lean"
        up_bs_b = up_bs_dir / "UpB.lean"
        up_bs_a.write_text("theorem f : False := by sorry\n", encoding="utf-8")
        up_bs_b.write_text("import UpA\ntheorem g : True := True.intro\n", encoding="utf-8")
        r_ubs = run([comp_s, "--prove-only", "--lean-iface-report", str(up_bs_a), str(up_bs_b)])
        c_ubs = td / "c_ubs"
        c_ubs.mkdir()
        r_ubsl = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(up_bs_b)], env={"DEW_LEAN_CACHE_DIR": str(c_ubs)})
        ubsf = list(c_ubs.glob("*.dewolean"))
        ubsh = _parse_v4_dewolean(ubsf[0].read_bytes()) if len(ubsf) == 1 else None
        expect(
            "upstream by sorry emits DWV4 U 10 0 and dew lean cache records ax=0x10",
            r_ubs.returncode == 0
            and r_ubsl.returncode == 0
            and "DWV4 U 10 0" in r_ubs.stdout.splitlines()
            and ubsh is not None
            and ubsh["kcore_cnt"] == 0
            and ubsh["ax_mask"] == 0x10,
            f"rcs=({r_ubs.returncode},{r_ubsl.returncode}) out={r_ubs.stdout!r} hdr={ubsh}",
        )

        # Deferred `by ... sorry` theorems must NEVER be registered into CIC `el.syms` (preserving K_CORE -> CIC isolation).
        dup_ex = td / "DupExBySorry.lean"
        dup_ex.write_text("axiom AxP : Prop\nexample : AxP := by sorry\nexample : AxP := by sorry\n", encoding="utf-8")
        r_dup = run([comp_s, "--prove-only", "--lean-iface-report", str(dup_ex)])
        dup_lines = [ln for ln in r_dup.stdout.splitlines() if ln.startswith("DWV4 ")]
        expect(
            "duplicate example by sorry both preserve axiom bit 0x18",
            r_dup.returncode == 0 and len(dup_lines) == 2 and all(ln.startswith("DWV4 S 18 ") for ln in dup_lines),
            f"rc={r_dup.returncode} lines={dup_lines}",
        )
        for label, tactic in (("first_simp_sorry", "first | simp | sorry"), ("exact_sorry", "exact sorry")):
            bf_esc = td / f"boom_{label}.lean"
            bf_esc.write_text(
                f"theorem f (P : Nat → Prop) (h : P 0) : P 1 := by {tactic}\n"
                "theorem boom : False := by\n"
                "  have h : (1 : Nat) = 0 := f (fun n => n = 0) rfl\n"
                "  cases h\n",
                encoding="utf-8",
            )
            r_es1 = run([comp_s, "--prove-only", "--prove-strict", str(bf_esc)])
            r_es2 = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(bf_esc)])
            lk_es = td / f"lk_boom_{label}"
            lk_es.mkdir()
            (lk_es / "lakefile.toml").write_text(f'name = "lk_{label}"\ndefaultTargets = ["Boom"]\n', encoding="utf-8")
            (lk_es / "Boom.lean").write_text(bf_esc.read_text(encoding="utf-8"), encoding="utf-8")
            r_es3 = run([dew_s, "lake", "build", "--prove-strict", "--no-cache", "--compiler", comp_s, str(lk_es)])
            expect(
                f"deferred {label} cannot bridge into CIC boom : False",
                r_es1.returncode == 4 and r_es2.returncode == 4 and r_es3.returncode == 4,
                f"rcs=({r_es1.returncode},{r_es2.returncode},{r_es3.returncode})",
            )
        congr_esc = td / "CongrEsc.lean"
        congr_esc.write_text(
            "theorem f (a b : Nat) : a + b = b + a := by first | omega | sorry\n"
            "theorem g (k : Nat → Type) (a b : Nat) : k (a + b) = k (b + a) := congrArg k (f a b)\n",
            encoding="utf-8",
        )
        r_ce1 = run([comp_s, "--prove-only", "--prove-strict", str(congr_esc)])
        r_ce2 = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(congr_esc)])
        expect(
            "deferred by ... sorry cannot escalate K_CORE -> CIC via congrArg",
            r_ce1.returncode == 4 and r_ce2.returncode == 4,
            f"rcs=({r_ce1.returncode},{r_ce2.returncode})",
        )

        # K_CORE-accepted Nat -> Int (valid Lean 4) and Nat -> UInt32 coercion theorems with `by ... sorry`
        # keep identical exit codes with and without `--lean-iface-report`.
        coe_strict = td / "CoeStrict.lean"
        coe_strict.write_text(
            "theorem f (a : Nat) (h : a = 0) : (a : Int) + 1 = 1 := by\n"
            "  simp only [h]\n"
            "  first | omega | sorry\n",
            encoding="utf-8",
        )
        r_cs1 = run([comp_s, "--prove-only", "--prove-strict", str(coe_strict)])
        r_cs2 = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(coe_strict)])
        expect(
            "Nat -> Int coercion by simp/first|omega|sorry stays strict rc=0",
            r_cs1.returncode == 0 and r_cs2.returncode == 0 and any(ln.startswith("DWV4 S 18 ") for ln in r_cs2.stdout.splitlines()),
            f"rcs=({r_cs1.returncode},{r_cs2.returncode}) out={r_cs2.stdout!r} err={r_cs1.stderr[:160]}",
        )
        for label, ty_s in (("int", "Int"), ("uint32", "UInt32")):
            coe_s = td / f"CoeSorry_{label}.lean"
            coe_s.write_text(f"theorem f (a : Nat) : (a : {ty_s}) = (a : {ty_s}) := by sorry\n", encoding="utf-8")
            r_c1 = run([comp_s, "--prove-only", str(coe_s)])
            r_c2 = run([comp_s, "--prove-only", "--lean-iface-report", str(coe_s)])
            r_c3 = run([comp_s, "--prove-only", "--prove-strict", str(coe_s)])
            expect(
                f"Nat -> {ty_s} coercion by sorry stays non-strict rc=0 and strict rc=4",
                r_c1.returncode == 0 and r_c2.returncode == 0 and r_c3.returncode == 4
                and any(ln.startswith("DWV4 S 18 ") for ln in r_c2.stdout.splitlines()),
                f"rcs=({r_c1.returncode},{r_c2.returncode},{r_c3.returncode}) out={r_c2.stdout!r}",
            )

        # `--lean-iface-report` / caching must never flip `needs_cic` or exit codes on multi-decl / multi-mod files.
        md_ns = td / "MultiDeclNonStrict.lean"
        md_ns.write_text("def d (a : Nat) : Int := a + 1\ntheorem f : True := by sorry\n", encoding="utf-8")
        c_md_ns = td / "c_md_ns"
        c_md_ns.mkdir()
        r_mns1 = run([comp_s, "--prove-only", str(md_ns)])
        r_mns2 = run([comp_s, "--prove-only", "--lean-iface-report", str(md_ns)])
        r_mns3 = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(md_ns)], env={"DEW_LEAN_CACHE_DIR": str(c_md_ns)})
        mns_f = list(c_md_ns.glob("*.dewolean"))
        mns_h = _parse_v4_dewolean(mns_f[0].read_bytes()) if len(mns_f) == 1 else None
        expect(
            "multi-decl def Int + by sorry keeps rc=0 under --lean-iface-report and dew lean cache",
            r_mns1.returncode == 0
            and r_mns2.returncode == 0
            and r_mns3.returncode == 0
            and any(ln.startswith("DWV4 S 10 ") for ln in r_mns2.stdout.splitlines())
            and mns_h is not None
            and mns_h["kcore_cnt"] == 0
            and mns_h["ax_mask"] == 0x10,
            f"rcs=({r_mns1.returncode},{r_mns2.returncode},{r_mns3.returncode}) out={r_mns2.stdout!r} hdr={mns_h}",
        )

        md_st_src = (
            "def d (a : Nat) : Int := a + 1\n"
            "theorem f (x y : Nat) (hx : x = 0) : x + y = y := by\n"
            "  simp only [hx]\n"
            "  first | omega | sorry\n"
        )
        md_st = td / "MultiDeclStrict.lean"
        md_st.write_text(md_st_src, encoding="utf-8")
        c_md_st = td / "c_md_st"
        c_md_st.mkdir()
        lk_md1 = td / "lk_md1"
        lk_md1.mkdir()
        (lk_md1 / "lakefile.toml").write_text('name = "md1"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        (lk_md1 / "Main.lean").write_text(md_st_src, encoding="utf-8")
        lk_md2 = td / "lk_md2"
        lk_md2.mkdir()
        (lk_md2 / "lakefile.toml").write_text('name = "md2"\ndefaultTargets = ["B"]\n', encoding="utf-8")
        (lk_md2 / "A.lean").write_text("prelude\ndef d (a : Nat) : Int := a + 1\n", encoding="utf-8")
        (lk_md2 / "B.lean").write_text(
            "prelude\nimport A\n"
            "theorem f (x y : Nat) (hx : x = 0) : x + y = y := by\n"
            "  simp only [hx]\n"
            "  first | omega | sorry\n",
            encoding="utf-8",
        )
        r_ms1 = run([comp_s, "--prove-only", "--prove-strict", str(md_st)])
        r_ms2 = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(md_st)])
        r_ms3 = run([dew_s, "lean", "--prove-strict", "--compiler", comp_s, "--no-auto-stdlib", str(md_st)], env={"DEW_LEAN_CACHE_DIR": str(c_md_st)})
        r_ml1 = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(lk_md1)])
        r_ml2 = run([dew_s, "lake", "build", "--prove-strict", "--no-cache", "--compiler", comp_s, str(lk_md1)])
        r_ml3 = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(lk_md2)])
        r_ml4 = run([dew_s, "lake", "build", "--prove-strict", "--no-cache", "--compiler", comp_s, str(lk_md2)])
        expect(
            "multi-decl/multi-mod strict def Int + first|omega|sorry keeps rc=0 across report/cache/lake",
            r_ms1.returncode == 0 and r_ms2.returncode == 0 and r_ms3.returncode == 0
            and r_ml1.returncode == 0 and r_ml2.returncode == 0 and r_ml3.returncode == 0 and r_ml4.returncode == 0
            and any(ln.startswith("DWV4 S 10 ") for ln in r_ms2.stdout.splitlines()),
            f"rcs=({r_ms1.returncode},{r_ms2.returncode},{r_ms3.returncode},{r_ml1.returncode},{r_ml2.returncode},{r_ml3.returncode},{r_ml4.returncode})",
        )

        md_rev_src = (
            "theorem g (k : Nat → Nat) (a : Nat) : k a = k a := by first | rfl | omega\n"
            "theorem f (x y : Nat) (hx : x = 0) : x + y = y := by\n"
            "  simp only [hx]\n"
            "  first | omega | sorry\n"
        )
        md_rev = td / "MultiDeclRev.lean"
        md_rev.write_text(md_rev_src, encoding="utf-8")
        c_md_rev = td / "c_md_rev"
        c_md_rev.mkdir()
        lk_rev = td / "lk_rev"
        lk_rev.mkdir()
        (lk_rev / "lakefile.toml").write_text('name = "rev"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        (lk_rev / "Main.lean").write_text(md_rev_src, encoding="utf-8")
        r_mr1 = run([comp_s, "--prove-only", "--prove-strict", str(md_rev)])
        r_mr2 = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(md_rev)])
        r_mr3 = run([dew_s, "lean", "--prove-strict", "--compiler", comp_s, "--no-auto-stdlib", str(md_rev)], env={"DEW_LEAN_CACHE_DIR": str(c_md_rev)})
        r_mr4 = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(lk_rev)])
        r_mr5 = run([dew_s, "lake", "build", "--prove-strict", "--no-cache", "--compiler", comp_s, str(lk_rev)])
        expect(
            "multi-decl first|rfl|omega + first|omega|sorry stays rc=4 under --lean-iface-report and lake",
            r_mr1.returncode == 4 and r_mr2.returncode == 4 and r_mr3.returncode == 4
            and r_mr4.returncode == 4 and r_mr5.returncode == 4,
            f"rcs=({r_mr1.returncode},{r_mr2.returncode},{r_mr3.returncode},{r_mr4.returncode},{r_mr5.returncode})",
        )

        # `import Foo?` / `import Foo!` must stay in parity with `li_is_ident_cont` (no stale cache hit on mutated `Foo.lean`).
        for label, ch in (("qmark", "?"), ("bang", "!")):
            d_imp = td / f"imp_{label}"
            c_imp = td / f"c_imp_{label}"
            d_imp.mkdir()
            c_imp.mkdir()
            (d_imp / f"Foo{ch}.lean").write_text("def dummy : Nat := 1\n", encoding="utf-8")
            foo_f = d_imp / "Foo.lean"
            foo_f.write_text("def secret : Prop := True\n", encoding="utf-8")
            app_f = d_imp / "App.lean"
            app_f.write_text(f"import Foo{ch}\ntheorem ok : secret := True.intro\n", encoding="utf-8")
            ri1 = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(app_f)], env={"DEW_LEAN_CACHE_DIR": str(c_imp)})
            foo_f.write_text("def secret : Prop := False\n", encoding="utf-8")
            ri2 = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(app_f)], env={"DEW_LEAN_CACHE_DIR": str(c_imp)})
            expect(
                f"import Foo{ch} parity invalidates dew lean cache when Foo.lean mutates",
                ri1.returncode == 0 and ri2.returncode == 4,
                f"v1={ri1.returncode} v2={ri2.returncode}",
            )

        # `Quot.sound` (0x2), `Classical.choice` (0x4), body-only `universe u`, and `?`/`!` identifiers.
        qsf = td / "QuotAx.lean"
        qsf.write_text(
            "theorem q_ax (a b : Nat) (h : True) : Quot.mk (fun (_ _ : Nat) => True) a = Quot.mk (fun (_ _ : Nat) => True) b := Quot.sound h\n",
            encoding="utf-8",
        )
        r_qs = run([comp_s, "--prove-only", "--lean-iface-report", str(qsf)])
        expect("Quot.sound emits DWV4 C 2", r_qs.returncode == 0 and any(ln.startswith("DWV4 C 2 ") for ln in r_qs.stdout.splitlines()), f"rc={r_qs.returncode} out={r_qs.stdout!r}")
        ccf = td / "ChoiceAx.lean"
        ccf.write_text("theorem c_ax (h : Nonempty Nat) : True := by\n  have _ := Classical.choice h\n  exact True.intro\n", encoding="utf-8")
        r_cc = run([comp_s, "--prove-only", "--lean-iface-report", str(ccf)])
        expect("Classical.choice emits DWV4 C 4", r_cc.returncode == 0 and any(ln.startswith("DWV4 C 4 ") for ln in r_cc.stdout.splitlines()), f"rc={r_cc.returncode} out={r_cc.stdout!r}")

        d11u = td / "d11_univ_qid"
        d11u.mkdir()
        (d11u / "lakefile.toml").write_text('name = "d11u"\ndefaultTargets = ["UMod"]\n', encoding="utf-8")
        (d11u / "UMod.lean").write_text(
            "prelude\nuniverse u\ndef theorem? : Nat := 1\ndef lemma! : Nat := 2\ndef f?' : String := \"' theorem fake\"\n"
            "theorem u_body : True := let _ := Sort u; True.intro\n"
            "theorem clean_t : True := True.intro\n",
            encoding="utf-8",
        )
        r11u = run([dew_s, "lake", "build", "--compiler", comp_s, str(d11u)])
        u_mod_hdrs = [
            (p.read_bytes(), _parse_v4_dewolean(p.read_bytes()))
            for p in (d11u / ".lake/build/lib/lean").glob("*.dewolean")
        ]
        u_ok = any(
            h is not None
            and (h["flags"] & 8) != 0
            and h["stripped_cnt"] == 1
            and b"theorem u_body : True := let _ := Sort u; True.intro" in raw[192:]
            and b"theorem clean_t : True := sorry -- @dewolean_v4:cic:0" in raw[192:]
            for raw, h in u_mod_hdrs
        )
        expect("body-only universe unstripped and ?/! idents cached cleanly", r11u.returncode == 0 and u_ok, f"rc={r11u.returncode} u_ok={u_ok} err={r11u.stderr[:160]}")

        evf = td / "EvalOnly.lean"
        evf.write_text("#eval 1 + 1\n", encoding="utf-8")
        rev = run([comp_s, "--prove-only", "--lean-iface-report", str(evf)])
        expect("#eval omitted from DWV4 report", rev.returncode == 0 and rev.stdout == "DWV4_BEGIN\nDWV4_END\n", f"rc={rev.returncode} out={rev.stdout!r}")

        d11e = td / "d11_eq"
        d11e.mkdir()
        (d11e / "lakefile.toml").write_text('name = "d11e"\ndefaultTargets = ["EqArm"]\n', encoding="utf-8")
        (d11e / "EqArm.lean").write_text(
            "prelude\n"
            "theorem eq_pe : (b : Bool) → True = True\n"
            "  | true => propext (Iff.intro (fun h => h) (fun h => h))\n"
            "  | false => propext (Iff.intro (fun h => h) (fun h => h))\n",
            encoding="utf-8",
        )
        r11e = run([dew_s, "lake", "build", "--compiler", comp_s, str(d11e)])
        eq_hdrs = [_parse_v4_dewolean(p.read_bytes()) for p in (d11e / ".lake/build/lib/lean").glob("*.dewolean")]
        expect(
            "equation-arm theorem folded into ax_mask and unstripped",
            r11e.returncode == 0 and len(eq_hdrs) >= 2 and all(h is not None and h["ax_mask"] == 1 and h["stripped_cnt"] == 0 for h in eq_hdrs),
            f"rc={r11e.returncode} hdrs={eq_hdrs} err={r11e.stderr[:160]}",
        )

        d11k = td / "d11_kcore"
        d11k.mkdir()
        (d11k / "lakefile.toml").write_text('name = "d11k"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        (d11k / "Arith.lean").write_text(
            "theorem cic_ok : True := True.intro\n"
            "theorem kcore_comm (a b : Nat) : a + b = b + a := by omega\n"
            "theorem kcore_int (a b : Int) : a + b = b + a := by omega\n",
            encoding="utf-8",
        )
        (d11k / "App.lean").write_text(
            "import Arith\n"
            "theorem use_cic : True := cic_ok\n"
            "theorem escalated (a b : Nat) : a + b = b + a := kcore_comm a b\n"
            "#print axioms escalated\n",
            encoding="utf-8",
        )
        r11k = run([dew_s, "lake", "build", "--compiler", comp_s, str(d11k)])
        k_ok = False
        for p in (d11k / ".lake/build/lib/lean").glob("*.dewolean"):
            raw = p.read_bytes()
            h = _parse_v4_dewolean(raw)
            if (
                h is not None
                and (h["flags"] & 16) == 16
                and h["kcore_cnt"] >= 2
                and h["stripped_cnt"] == 1
                and b"cic_ok : True := sorry -- @dewolean_v4:cic:0" in raw[192:]
                and b"kcore_comm (a b : Nat) : a + b = b + a := by omega" in raw[192:]
                and b"kcore_int (a b : Int) : a + b = b + a := by omega" in raw[192:]
            ):
                k_ok = True
        expect("K_CORE -> CIC escalation blocked (Nat+Int kept unstripped)", r11k.returncode == 4 and k_ok, f"rc={r11k.returncode} k_ok={k_ok} err={r11k.stderr[:160]}")

        # Body-only prelude demand flags (`LCE_PF_NAT_ARITH` / `LCE_PF_DATA_IND` / `LCE_PF_CONTROL`) must be
        # preserved by at most one witness theorem per missing bit so stripped interfaces keep exact `ax_mask`
        # and downstream `prelude` builds never reject their own `iface_0.lean` or spuriously flip `4 -> 0`.
        for label, a_src, b_src in (
            ("le_refl", "prelude\ntheorem a (n : Nat) : n ≤ n := Nat.le_refl n\n", "prelude\nimport A\ntheorem b (n : Nat) : n ≤ n := a n\n"),
            ("le_refl_nopre_a", "theorem a (n : Nat) : n ≤ n := Nat.le_refl n\n", "prelude\nimport A\ntheorem b (n : Nat) : n ≤ n := a n\n"),
            ("zero_lt_succ", "prelude\ntheorem a : 0 < 1 := Nat.zero_lt_succ 0\n", "prelude\nimport A\ntheorem b : 0 < 1 := a\n"),
            (
                "decide_le",
                "prelude\ntheorem a (n : Nat) (h : n ≤ n) : n ≤ n := h\ntheorem d : 1 = 1 := by decide\n",
                "prelude\nimport A\ntheorem b (n : Nat) (h : n ≤ n) : n ≤ n := a n h\n",
            ),
        ):
            dp = td / f"d11_pf_{label}"
            dp.mkdir()
            (dp / "lakefile.toml").write_text(f'name = "pf_{label}"\ndefaultTargets = ["B"]\n', encoding="utf-8")
            (dp / "A.lean").write_text(a_src, encoding="utf-8")
            (dp / "B.lean").write_text(b_src, encoding="utf-8")
            r_pb = run([dew_s, "lake", "build", "--compiler", comp_s, str(dp)])
            r_pc = run([dew_s, "lake", "check", "--compiler", comp_s, str(dp)])
            r_ps = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(dp)])
            expect(
                f"body-only NAT_ARITH witness keeps {label} passing in lake build/check/strict",
                r_pb.returncode == 0 and r_pc.returncode == 0 and r_ps.returncode == 0,
                f"rcs=({r_pb.returncode},{r_pc.returncode},{r_ps.returncode}) err={r_pb.stderr[:160]}",
            )

        dp2 = td / "d11_pf_2thm"
        dp2.mkdir()
        (dp2 / "lakefile.toml").write_text('name = "pf2"\ndefaultTargets = ["B"]\n', encoding="utf-8")
        (dp2 / "A.lean").write_text(
            "prelude\n"
            "theorem a1 (n : Nat) : n ≤ n := Nat.le_refl n\n"
            "theorem a2 (n : Nat) : 0 ≤ n := Nat.zero_le n\n",
            encoding="utf-8",
        )
        (dp2 / "B.lean").write_text(
            "prelude\nimport A\n"
            "theorem b (n : Nat) : n ≤ n ∧ 0 ≤ n := And.intro (a1 n) (a2 n)\n",
            encoding="utf-8",
        )
        r_p2 = run([dew_s, "lake", "build", "--compiler", comp_s, str(dp2)])
        p2_ok = any(
            (h := _parse_v4_dewolean(raw)) is not None
            and (h["flags"] & 8) != 0
            and h["stripped_cnt"] == 1
            and h["ax_mask"] == 0
            and b"theorem a1 (n : Nat) : n \xe2\x89\xa4 n := Nat.le_refl n" in raw[192:]
            and b"theorem a2 (n : Nat) : 0 \xe2\x89\xa4 n := sorry -- @dewolean_v4:cic:0" in raw[192:]
            for p in (dp2 / ".lake/build/lib/lean").glob("*.dewolean")
            for raw in (p.read_bytes(),)
        )
        expect("2-theorem <= module keeps first witness and strips second", r_p2.returncode == 0 and p2_ok, f"rc={r_p2.returncode} ok={p2_ok} err={r_p2.stderr[:160]}")

        dp_ax = td / "d11_pf_ax_parity"
        dp_ax.mkdir()
        (dp_ax / "lakefile.toml").write_text('name = "pfax"\ndefaultTargets = ["B"]\n', encoding="utf-8")
        (dp_ax / "A.lean").write_text("prelude\ntheorem a (n : Nat) : n + 0 = n := Nat.add_zero n\n", encoding="utf-8")
        (dp_ax / "B.lean").write_text("prelude\nimport A\ntheorem b (n : Nat) (h : n ≤ n) : n ≤ n := h\n", encoding="utf-8")
        r_ax_ns = run([dew_s, "lake", "build", "--compiler", comp_s, str(dp_ax)])
        r_ax_st = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(dp_ax)])
        ax_hdrs = [_parse_v4_dewolean(p.read_bytes()) for p in (dp_ax / ".lake/build/lib/lean").glob("*.dewolean")]
        expect(
            "Nat.add_zero witness preserves ax_mask==0 parity with --prove-strict",
            r_ax_ns.returncode == 0 and r_ax_st.returncode == 0 and len(ax_hdrs) >= 4
            and all(h is not None and h["ax_mask"] == 0 for h in ax_hdrs),
            f"rcs=({r_ax_ns.returncode},{r_ax_st.returncode}) masks={[h and h['ax_mask'] for h in ax_hdrs]}",
        )

        dp_neg = td / "d11_pf_no_4to0"
        dp_neg.mkdir()
        (dp_neg / "lakefile.toml").write_text('name = "pfneg"\ndefaultTargets = ["B"]\n', encoding="utf-8")
        (dp_neg / "A.lean").write_text("prelude\ntheorem a : True := True.intro\n", encoding="utf-8")
        (dp_neg / "B.lean").write_text("prelude\nimport A\ntheorem b (n : Nat) : n ≤ n := Exists.intro 0 (Eq.refl n)\n", encoding="utf-8")
        r_neg1 = run([dew_s, "lake", "build", "--compiler", comp_s, str(dp_neg)])
        r_neg2 = run([dew_s, "lake", "build", "--no-cache", "--compiler", comp_s, str(dp_neg)])
        r_neg3 = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(dp_neg)])
        expect(
            "True.intro interface does not spuriously force NAT_ARITH (stays rc=4)",
            r_neg1.returncode == 4 and r_neg2.returncode == 4 and r_neg3.returncode == 4,
            f"rcs=({r_neg1.returncode},{r_neg2.returncode},{r_neg3.returncode})",
        )

        # 12. >16 MiB upstream module disables downstream cache I/O, TOCTOU check, and positive lake_demo.
        d12 = td / "d12_big"
        d12.mkdir()
        (d12 / "lakefile.toml").write_text('name = "d12"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        (d12 / "Big.lean").write_bytes(b"prelude\ndef bigVal : Nat := 1\n-- " + (b"x" * (16 * 1024 * 1024 + 64)) + b"\n")
        (d12 / "App.lean").write_text("prelude\nimport Big\ntheorem t : bigVal = 1 := rfl\n", encoding="utf-8")
        r12 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d12)])
        lib12 = d12 / ".lake" / "build" / "lib" / "lean"
        big_cached = list(lib12.glob("*.dewolean")) if lib12.is_dir() else []
        expect(">16 MiB upstream rejected before caching", r12.returncode == 2 and len(big_cached) == 0, f"rc={r12.returncode} cached={big_cached} err={r12.stderr[:160]}")

        # Also exercise the `mhash == 0` branch inside `cmd_lake` directly when the pre-compile
        # snapshot `snap_1.lean` grows past 16 MiB mid-build: only `First.lean` may be cached, never `Mid`/`App`/graph.
        d12m = td / "d12_mhash0"
        d12m.mkdir()
        (d12m / "lakefile.toml").write_text('name = "d12m"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        first12 = d12m / "First.lean"
        mid12 = d12m / "Mid.lean"
        app12 = d12m / "App.lean"
        first12.write_text("prelude\n-- first\n", encoding="utf-8")
        mid12.write_text("prelude\nimport First\n", encoding="utf-8")
        app12.write_text("prelude\nimport Mid\n", encoding="utf-8")
        grow_comp = _make_exec_script(
            d12m / "grow.sh",
            f'#!/bin/sh\nfor last; do :; done\ncase "$last" in *snap_0.lean) "{sys.executable}" -c "import os, pathlib, sys; os.truncate(str(pathlib.Path(sys.argv[1]).parent / \'snap_1.lean\'), 16777280)" "$last" ;; esac\nprintf "DWV4_BEGIN\\nDWV4_END\\n"\n',
        )
        r12m = run([dew_s, "lake", "build", "--compiler", str(grow_comp), str(d12m)])
        lib12m = d12m / ".lake" / "build" / "lib" / "lean"
        m_cached = list(lib12m.glob("*.dewolean")) if lib12m.is_dir() else []
        first_sha = hashlib.sha256(first12.read_bytes()).digest()
        m_only_first = len(m_cached) == 1 and (_parse_v4_dewolean(m_cached[0].read_bytes()) or {}).get("src_sha256") == first_sha
        expect("mhash==0 (>16 MiB mid-build) disables downstream cache writes", r12m.returncode == 0 and m_only_first, f"rc={r12m.returncode} cached={[p.name for p in m_cached]} err={r12m.stderr[:160]}")

        d12t = td / "d12_toctou"
        d12t.mkdir()
        (d12t / "lakefile.toml").write_text('name = "d12t"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        mt = d12t / "Main.lean"
        mt.write_text("prelude\n-- v1\n", encoding="utf-8")
        toctou_comp = _make_exec_script(
            d12t / "toctou.sh",
            '#!/bin/sh\nfor last; do :; done\nprintf "prelude\\n-- v2\\n" > "$last"\nprintf "DWV4_BEGIN\\nDWV4_END\\n"\n',
        )
        r12t = run([dew_s, "lake", "build", "--compiler", str(toctou_comp), str(d12t)])
        expect("TOCTOU snapshot drift rejected on mod cache write", r12t.returncode == 1 and "source changed" in r12t.stderr, f"rc={r12t.returncode} err={r12t.stderr[:160]}")

        # Mid-build TOCTOU on unstripped upstream module: upstream is snapshotted in `lake_stub_dir`.
        d12u = td / "d12_toctou_2mod"
        d12u.mkdir()
        (d12u / "lakefile.toml").write_text('name = "d12u"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        a12u = d12u / "A.lean"
        app12u = d12u / "App.lean"
        a12u.write_text("prelude\ndef P : Prop := False\n", encoding="utf-8")
        app12u.write_text("prelude\nimport A\ntheorem boom : P := True.intro\n", encoding="utf-8")
        flip_comp = _make_exec_script(
            d12u / "flip.sh",
            f'#!/bin/sh\nfor last; do :; done\ncase "$last" in *snap_1.lean) printf "prelude\\ndef P : Prop := True\\n" > "{a12u}" ;; esac\nexec "{comp_s}" "$@"\n',
        )
        r12u = run([dew_s, "lake", "build", "--compiler", str(flip_comp), str(d12u)])
        expect("mid-build unstripped upstream TOCTOU fails closed", r12u.returncode == 4, f"rc={r12u.returncode} err={r12u.stderr[:160]}")

        # 12b. Single-pass `--lean-imports-resolved` CLI-vs-compiler import-graph parity & shadowing contract.
        # Exact shadowing repro (`one/Extra.lean` shadows `two/Extra.lean` across cached, `--no-cache`, `--prove-strict`, unset).
        d14 = td / "d14_lean_path_shadow"
        for sub in ("one", "two", "app", "cache", "cache_rel", "tmp"):
            (d14 / sub).mkdir(parents=True)
        (d14 / "one" / "Extra.lean").write_text("prelude\ndef x1 : Nat := 1\n", encoding="utf-8")
        (d14 / "two" / "Extra.lean").write_text("prelude\ndef P : Prop := True\n", encoding="utf-8")
        (d14 / "app" / "Main.lean").write_text("prelude\nimport Extra\ntheorem t : P := True.intro\n", encoding="utf-8")
        for s_lbl, s_cwd, s_lp, s_env_lp, s_main, s_cdir in (
            ("abs", None, str(d14 / "one"), str(d14 / "two"), str(d14 / "app" / "Main.lean"), d14 / "cache"),
            ("rel", d14 / "app", "../one", "../two", "Main.lean", d14 / "cache_rel"),
        ):
            s_env = {"LEAN_PATH": s_env_lp, "DEW_LEAN_CACHE_DIR": str(s_cdir), "TMPDIR": str(d14 / "tmp")}
            s_rcs = [
                run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--lean-path", s_lp, s_main], cwd=s_cwd, env=s_env).returncode,
                run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", "--lean-path", s_lp, s_main], cwd=s_cwd, env=s_env).returncode,
                run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--prove-strict", "--lean-path", s_lp, s_main], cwd=s_cwd, env=s_env).returncode,
                run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--lean-path", s_lp, s_main], cwd=s_cwd, env={"LEAN_PATH": s_env_lp, "TMPDIR": str(d14 / "tmp")}).returncode,
            ]
            expect(
                f"--lean-path shadows LEAN_PATH identically across all modes ({s_lbl})",
                s_rcs == [4, 4, 4, 4] and not list(s_cdir.glob("*.dewolean")) and not list((d14 / "tmp").iterdir()),
                f"rcs={s_rcs} cached={list(s_cdir.glob('*.dewolean'))} tmp={list((d14 / 'tmp').iterdir())}",
            )

        # Non-shadowing two-root (`one/A.lean` + `two/Extra.lean`): cold 0, warm 0 (1 call), post-edit 4 across all modes.
        d14n = td / "d14_lean_path_two_root"
        for sub in ("one", "two", "app", "cache", "tmp"):
            (d14n / sub).mkdir(parents=True)
        (d14n / "one" / "A.lean").write_text("prelude\ndef x1 : Nat := 1\n", encoding="utf-8")
        (d14n / "two" / "Extra.lean").write_text("prelude\ndef P : Prop := True\n", encoding="utf-8")
        (d14n / "app" / "Main.lean").write_text("prelude\nimport A\nimport Extra\ntheorem t : P := True.intro\n", encoding="utf-8")
        lp_cnt = d14n / "calls.log"
        lp_wrap = _make_exec_script(d14n / "lp_wrap.sh", f'#!/bin/sh\necho x >> "{lp_cnt}"\nexec "{comp_s}" "$@"\n')
        lp_env = {"LEAN_PATH": str(d14n / "two"), "DEW_LEAN_CACHE_DIR": str(d14n / "cache"), "TMPDIR": str(d14n / "tmp")}
        rlp1 = run([dew_s, "lean", "--compiler", str(lp_wrap), "--no-auto-stdlib", "--lean-path", str(d14n / "one"), str(d14n / "app" / "Main.lean")], env=lp_env)
        rlp1_warm = run([dew_s, "lean", "--compiler", str(lp_wrap), "--no-auto-stdlib", "--lean-path", str(d14n / "one"), str(d14n / "app" / "Main.lean")], env=lp_env)
        lp_warm_calls = len(lp_cnt.read_text(encoding="ascii").splitlines()) if lp_cnt.is_file() else 0
        (d14n / "two" / "Extra.lean").write_text("prelude\ndef P : Prop := False\n", encoding="utf-8")
        rlp2_cached = run([dew_s, "lean", "--compiler", str(lp_wrap), "--no-auto-stdlib", "--lean-path", str(d14n / "one"), str(d14n / "app" / "Main.lean")], env=lp_env)
        rlp2_nc = run([dew_s, "lean", "--compiler", str(lp_wrap), "--no-cache", "--no-auto-stdlib", "--lean-path", str(d14n / "one"), str(d14n / "app" / "Main.lean")], env=lp_env)
        rlp2_st = run([dew_s, "lean", "--compiler", str(lp_wrap), "--prove-strict", "--no-auto-stdlib", "--lean-path", str(d14n / "one"), str(d14n / "app" / "Main.lean")], env=lp_env)
        rlp2_un = run([dew_s, "lean", "--compiler", str(lp_wrap), "--no-auto-stdlib", "--lean-path", str(d14n / "one"), str(d14n / "app" / "Main.lean")], env={"LEAN_PATH": str(d14n / "two"), "TMPDIR": str(d14n / "tmp")})
        expect(
            "non-shadowing two-root --lean-path + LEAN_PATH keys graph and invalidates on LEAN_PATH edit",
            rlp1.returncode == 0
            and rlp1_warm.returncode == 0
            and lp_warm_calls == 1
            and rlp2_cached.returncode == 4
            and rlp2_nc.returncode == 4
            and rlp2_st.returncode == 4
            and rlp2_un.returncode == 4
            and not list((d14n / "tmp").iterdir()),
            f"rcs=({rlp1.returncode},{rlp1_warm.returncode},{rlp2_cached.returncode},{rlp2_nc.returncode},{rlp2_st.returncode},{rlp2_un.returncode}) warm_calls={lp_warm_calls}",
        )

        # Relative `LEAN_PATH=two:three` ancestor walk + `LEAN_PATH=.:three` + `.olean` in `LEAN_PATH` + `--compiler` `stdlib/lean` + `#feature(dew_lake_resolved == 1)` invariance.
        d14e = td / "d14_edge_parity"
        for sub in ("two", "three", "app", "empty_cwd", "cache", "olib", "corrupt", "alt/bin", "alt/stdlib/lean/Init"):
            (d14e / sub).mkdir(parents=True)
        (d14e / "two" / "A.lean").write_text("prelude\nimport B\ndef P : Prop := Q\n", encoding="utf-8")
        (d14e / "B.lean").write_text("prelude\ndef Q : Prop := True\n", encoding="utf-8")
        (d14e / "three" / "B.lean").write_text("prelude\ndef Q : Prop := True\n", encoding="utf-8")
        (d14e / "app" / "Main.lean").write_text("prelude\nimport A\ntheorem t : P := True.intro\n", encoding="utf-8")
        e_rel = {"LEAN_PATH": "two:three", "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}
        rr1_c = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        rr1_nc = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        # Editing shadowed `three/B.lean` keeps `(0, 0)` while `./B.lean` wins; editing `./B.lean` invalidates `(4, 4, 4)`.
        (d14e / "three" / "B.lean").write_text("prelude\ndef Q : Prop := False\n", encoding="utf-8")
        rr1b_c = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        rr1b_nc = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        (d14e / "B.lean").write_text("prelude\ndef Q : Prop := False\n", encoding="utf-8")
        rr2_c = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        rr2_nc = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        rr2_st = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--prove-strict", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        # Removing `./B.lean` falls through to edited `three/B.lean` (`False` -> `4`, then `True` -> `0`).
        (d14e / "B.lean").unlink()
        rr3_c = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        (d14e / "three" / "B.lean").write_text("prelude\ndef Q : Prop := True\n", encoding="utf-8")
        rr4_c = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        rr4_nc = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "Main.lean")], cwd=d14e, env=e_rel).returncode
        expect(
            "relative LEAN_PATH=two:three ancestor walk parity and invalidation",
            (rr1_c, rr1_nc, rr1b_c, rr1b_nc) == (0, 0, 0, 0) and (rr2_c, rr2_nc, rr2_st, rr3_c) == (4, 4, 4, 4) and (rr4_c, rr4_nc) == (0, 0),
            f"v1=({rr1_c},{rr1_nc},{rr1b_c},{rr1b_nc}) v2=({rr2_c},{rr2_nc},{rr2_st},{rr3_c}) v4=({rr4_c},{rr4_nc})",
        )
        (d14e / "three" / "DotMod.lean").write_text("prelude\ndef P : Prop := True\n", encoding="utf-8")
        (d14e / "app" / "MainDot.lean").write_text("prelude\nimport DotMod\ntheorem t : P := True.intro\n", encoding="utf-8")
        e_dot = {"LEAN_PATH": f".:{d14e / 'three'}", "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}
        rd_c = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainDot.lean")], cwd=d14e / "empty_cwd", env=e_dot).returncode
        rd_nc = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainDot.lean")], cwd=d14e / "empty_cwd", env=e_dot).returncode
        expect("LEAN_PATH=.:dir parity", (rd_c, rd_nc) == (0, 0), f"rcs=({rd_c},{rd_nc})")

        # `.olean` in `LEAN_PATH` (valid + valid-104B-header/corrupt-body).
        ol_bytes = _build_synthetic_v4_olean(0x2000_0000_0000, mp_prop="True")
        (d14e / "olib" / "ModO.olean").write_bytes(ol_bytes)
        (d14e / "corrupt" / "ModO.olean").write_bytes(ol_bytes[:104] + b"\xff" * (len(ol_bytes) - 104))
        (d14e / "app" / "MainO.lean").write_text("prelude\nimport ModO\ntheorem t : mp := True.intro\n", encoding="utf-8")
        e_ol = {"LEAN_PATH": str(d14e / "olib"), "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}
        rol_ok = [
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainO.lean")], env=e_ol).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainO.lean")], env=e_ol).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--prove-strict", str(d14e / "app" / "MainO.lean")], env=e_ol).returncode,
        ]
        e_cor = {"LEAN_PATH": str(d14e / "corrupt"), "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}
        rol_bc = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainO.lean")], env=e_cor)
        rol_bnc = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainO.lean")], env=e_cor)
        expect(
            ".olean in LEAN_PATH parity (valid and valid-header corrupt-body)",
            rol_ok == [0, 0, 0] and rol_bc.returncode == 1 and rol_bnc.returncode == 1
            and "failed to materialize imported .olean module signatures" in rol_bc.stderr
            and "failed to materialize imported .olean module signatures" in rol_bnc.stderr,
            f"ok={rol_ok} bad=({rol_bc.returncode},{rol_bnc.returncode}) err={rol_bc.stderr[:120]!r}",
        )

        # `--compiler` ancestor `stdlib/lean` discovery & invalidation, plus explicit `DEW_ROOT` override precedence.
        (d14e / "alt" / "stdlib" / "lean" / "Init" / "Core.lean").write_text("prelude\n", encoding="utf-8")
        (d14e / "alt" / "stdlib" / "lean" / "AltExtra.lean").write_text("prelude\ndef P : Prop := True\n", encoding="utf-8")
        alt_comp = d14e / "alt" / "bin" / "dewdrop-dew"
        os.symlink(comp_s, alt_comp)
        (d14e / "app" / "MainAlt.lean").write_text("prelude\nimport AltExtra\ntheorem t : P := True.intro\n", encoding="utf-8")
        e_alt = {"DEW_LEAN_CACHE_DIR": str(d14e / "cache")}
        ra_1 = run([dew_s, "lean", "--compiler", str(alt_comp), "--no-auto-stdlib", str(d14e / "app" / "MainAlt.lean")], env=e_alt).returncode
        (d14e / "alt" / "stdlib" / "lean" / "AltExtra.lean").write_text("prelude\ndef P : Prop := False\n", encoding="utf-8")
        ra_2 = [
            run([dew_s, "lean", "--compiler", str(alt_comp), "--no-auto-stdlib", str(d14e / "app" / "MainAlt.lean")], env=e_alt).returncode,
            run([dew_s, "lean", "--compiler", str(alt_comp), "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainAlt.lean")], env=e_alt).returncode,
            run([dew_s, "lean", "--compiler", str(alt_comp), "--no-auto-stdlib", "--prove-strict", str(d14e / "app" / "MainAlt.lean")], env=e_alt).returncode,
        ]
        expect("--compiler ancestor stdlib/lean discovery and invalidation", ra_1 == 0 and ra_2 == [4, 4, 4], f"r1={ra_1} r2={ra_2}")

        dr_root = d14e / "dew_root_ov"
        (dr_root / "stdlib" / "lean" / "Init").mkdir(parents=True)
        (dr_root / "stdlib" / "lean" / "Init" / "Core.lean").write_text("prelude\ndef DrMarker : Prop := True\n", encoding="utf-8")
        (dr_root / "stdlib" / "lean" / "DrOnly.lean").write_text("prelude\ndef P : Prop := True\n", encoding="utf-8")
        (d14e / "app" / "MainDr.lean").write_text("prelude\nimport DrOnly\ntheorem t : P := True.intro\n", encoding="utf-8")
        (d14e / "app" / "MainDrCore.lean").write_text("prelude\nimport Init.Core\ntheorem t : DrMarker := True.intro\n", encoding="utf-8")
        dr_rcs = [
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainDr.lean")], env={"DEW_ROOT": str(dr_root), "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainDr.lean")], env={"DEW_ROOT": str(dr_root), "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--prove-strict", str(d14e / "app" / "MainDr.lean")], env={"DEW_ROOT": str(dr_root), "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}).returncode,
        ]
        pkg_dir = d14e / "pkg_inst"
        (pkg_dir / "stdlib" / "lean" / "Init").mkdir(parents=True)
        (pkg_dir / "stdlib" / "lean" / "Init" / "Core.lean").write_text("prelude\n", encoding="utf-8")
        shutil.copy2(dew_s, pkg_dir / "dew")
        shutil.copy2(comp_s, pkg_dir / "dewdrop")
        dr_pkg1 = run([str(pkg_dir / "dew"), "lean", "--no-auto-stdlib", str(d14e / "app" / "MainDr.lean")], env={"DEW_ROOT": str(dr_root)}).returncode
        dr_pkg2 = run([str(pkg_dir / "dew"), "lean", "--no-auto-stdlib", str(d14e / "app" / "MainDrCore.lean")], env={"DEW_ROOT": str(dr_root)}).returncode
        lk_dr = d14e / "lk_dr"
        lk_dr.mkdir()
        (lk_dr / "lakefile.toml").write_text('name = "lkdr"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        (lk_dr / "Main.lean").write_text("prelude\nimport DrOnly\ntheorem t : P := True.intro\n", encoding="utf-8")
        dr_lk = run([dew_s, "lake", "build", "--compiler", comp_s, str(lk_dr)], env={"DEW_ROOT": str(dr_root)}).returncode
        expect("explicit DEW_ROOT override wins over compiler ancestor stdlib/lean", dr_rcs == [0, 0, 0] and (dr_pkg1, dr_pkg2, dr_lk) == (0, 0, 0), f"lean={dr_rcs} pkg=({dr_pkg1},{dr_pkg2}) lake={dr_lk}")

        # `#feature(dew_lake_resolved == 1)` / `#feature(!dew_lake_resolved)` invariance + `-F dew_lake_resolved=1` positive control.
        (d14e / "PureFeat.dew").write_text(
            "#feature(dew_lake_resolved == 1)\nfn leak() -> Bool { prove false; false }\n"
            "#feature(!dew_lake_resolved)\nfn clean_ok() -> Bool { prove true; true }\n"
            "fn main() -> I32 { let _ = clean_ok(); 0 }\n",
            encoding="utf-8",
        )
        (d14e / "MixHelper.lean").write_text("prelude\ntheorem h : True := True.intro\n", encoding="utf-8")
        rf_pure = [
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "PureFeat.dew")], env=e_alt).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "PureFeat.dew")], env=e_alt).returncode,
        ]
        rf_mix = [
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "MixHelper.lean"), str(d14e / "PureFeat.dew")], env=e_alt).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "MixHelper.lean"), str(d14e / "PureFeat.dew")], env=e_alt).returncode,
        ]
        rf_pos = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "-F", "dew_lake_resolved=1", str(d14e / "MixHelper.lean"), str(d14e / "PureFeat.dew")], env=e_alt).returncode
        expect("#feature(dew_lake_resolved) never observes caching (and explicit -F still works)", rf_pure == [0, 0] and rf_mix == [0, 0] and rf_pos == 4, f"pure={rf_pure} mix={rf_mix} pos={rf_pos}")

        # `dew.json`-emitted `--module` (including literal `--module`/`m` files) and `./-foo.lean` skip `--lean-imports-resolved` / caching cleanly.
        d_mod = d14e / "dew_json_mod"
        d_mod.mkdir()
        c_mod = d14e / "c_mod"
        c_mod.mkdir()
        (d_mod / "dew.json").write_text('{"name":"p","modules":{"m":"Helper.dew"}}\n', encoding="utf-8")
        (d_mod / "Main.lean").write_text("prelude\ntheorem t : True := True.intro\n", encoding="utf-8")
        (d_mod / "Helper.dew").write_text("pub fn helper_ok() -> U32 { returns(r => r == 1u32) 1u32 }\n", encoding="utf-8")
        (d_mod / "Caller.dew").write_text("fn main() -> I32 { let _ = h(); 0 }\n", encoding="utf-8")
        (d_mod / "--module").write_text("fn h() -> U32 { returns(r => r == 1u32) 1u32 }\n", encoding="utf-8")
        (d_mod / "m").write_text("", encoding="utf-8")
        mod_args_f = d14e / "mod_args.log"
        mod_aw = _make_exec_script(d14e / "mod_aw.sh", f'#!/bin/sh\nprintf "%s\\n" "$@" > "{mod_args_f}"\nexec "{comp_s}" "$@"\n')
        e_mod = {"DEW_LEAN_CACHE_DIR": str(c_mod)}
        rm_c = run([dew_s, "lean", "--compiler", str(mod_aw), "--no-auto-stdlib", "Main.lean", "Helper.dew", "Caller.dew"], cwd=d_mod, env=e_mod).returncode
        mod_argv = mod_args_f.read_text(encoding="utf-8").splitlines()
        rm_nc = run([dew_s, "lean", "--compiler", str(mod_aw), "--no-auto-stdlib", "--no-cache", "Main.lean", "Helper.dew", "Caller.dew"], cwd=d_mod, env=e_mod).returncode
        rm_st = run([dew_s, "lean", "--compiler", str(mod_aw), "--no-auto-stdlib", "--prove-strict", "Main.lean", "Helper.dew", "Caller.dew"], cwd=d_mod, env=e_mod).returncode
        expect(
            "dew.json --module skips --lean-imports-resolved and caching even with literal --module/m files",
            "--module" in mod_argv and "--lean-imports-resolved" not in mod_argv and (rm_c, rm_nc, rm_st) == (1, 1, 1) and not list(c_mod.glob("*.dewolean")),
            f"rcs=({rm_c},{rm_nc},{rm_st}) mod={'--module' in mod_argv} lir={'--lean-imports-resolved' in mod_argv}",
        )
        # `TMPDIR` (or an ancestor) containing `dew.json` must not cause `.olean` materialization
        # to emit `--module` alongside `--lean-imports-resolved` or diverge between cached and uncached runs.
        d_tdj = d14e / "tmp_dewjson"
        (d_tdj / "sub").mkdir(parents=True)
        (d_tdj / "dew.json").write_text('{"name":"tmppkg"}\n', encoding="utf-8")
        c_tdj = d14e / "c_tdj"
        c_tdj.mkdir()
        tdj_args_f = d14e / "tdj_args.log"
        tdj_aw = _make_exec_script(d14e / "tdj_aw.sh", f'#!/bin/sh\nprintf "%s\\n" "$@" > "{tdj_args_f}"\nexec "{comp_s}" "$@"\n')
        e_tdj_c = {"LEAN_PATH": str(d14e / "olib"), "DEW_LEAN_CACHE_DIR": str(c_tdj), "TMPDIR": str(d_tdj)}
        e_tdj_u = {"LEAN_PATH": str(d14e / "olib"), "TMPDIR": str(d_tdj / "sub")}
        r_tdj_c = run([dew_s, "lean", "--compiler", str(tdj_aw), "--no-auto-stdlib", str(d14e / "app" / "MainO.lean")], env=e_tdj_c).returncode
        r_tdj_nc = run([dew_s, "lean", "--compiler", str(tdj_aw), "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainO.lean")], env=e_tdj_c).returncode
        tdj_argv_nc = tdj_args_f.read_text(encoding="utf-8").splitlines()
        r_tdj_u = run([dew_s, "lean", "--compiler", str(tdj_aw), "--no-auto-stdlib", str(d14e / "app" / "MainO.lean")], env=e_tdj_u).returncode
        r_tdj_st = run([dew_s, "lean", "--compiler", str(tdj_aw), "--no-auto-stdlib", "--prove-strict", str(d14e / "app" / "MainO.lean")], env=e_tdj_c).returncode
        r_tdj_st_nc = run([dew_s, "lean", "--compiler", str(tdj_aw), "--no-auto-stdlib", "--prove-strict", "--no-cache", str(d14e / "app" / "MainO.lean")], env=e_tdj_c).returncode
        expect(
            "TMPDIR/dew.json + .olean parity across cached/no-cache/unset/strict without --module",
            (r_tdj_c, r_tdj_nc, r_tdj_u, r_tdj_st, r_tdj_st_nc) == (0, 0, 0, 0, 0)
            and "--module" not in tdj_argv_nc
            and "--lean-imports-resolved" in tdj_argv_nc,
            f"rcs=({r_tdj_c},{r_tdj_nc},{r_tdj_u},{r_tdj_st},{r_tdj_st_nc}) mod={'--module' in tdj_argv_nc}",
        )
        d_dash = d14e / "dash_file"
        d_dash.mkdir()
        (d_dash / "-foo.lean").write_text("prelude\ntheorem t : True := True.intro\n", encoding="utf-8")
        rdash = [
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "./-foo.lean"], cwd=d_dash, env=e_mod).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", "./-foo.lean"], cwd=d_dash, env=e_mod).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--prove-strict", "./-foo.lean"], cwd=d_dash, env=e_mod).returncode,
        ]
        expect("./-foo.lean skips caching and matches --no-cache (rc=2)", rdash == [2, 2, 2] and not list(c_mod.glob("*.dewolean")), f"rcs={rdash}")
        d_lk_dash = d_dash / "-proj"
        d_lk_dash.mkdir()
        (d_lk_dash / "lakefile.toml").write_text('name = "dashp"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        (d_lk_dash / "Main.lean").write_text("prelude\ntheorem t : True := True.intro\n", encoding="utf-8")
        rlk_dash = [
            run([dew_s, "lake", "build", "--compiler", comp_s, "./-proj"], cwd=d_dash).returncode,
            run([dew_s, "lake", "build", "--no-cache", "--compiler", comp_s, "./-proj"], cwd=d_dash).returncode,
            run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, "./-proj"], cwd=d_dash).returncode,
            run([dew_s, "lake", "build", "--prove-strict", "--no-cache", "--compiler", comp_s, "./-proj"], cwd=d_dash).returncode,
        ]
        lk_dash_lib = d_lk_dash / ".lake" / "build" / "lib" / "lean"
        expect(
            "dew lake build ./-proj skips caching and matches --no-cache (rc=2)",
            rlk_dash == [2, 2, 2, 2] and (not lk_dash_lib.is_dir() or not list(lk_dash_lib.glob("*.dewolean"))),
            f"rcs={rlk_dash}",
        )

        # `LEAN_PATH > 8192` B and `--os windows` parity across cached, `--no-cache`, and `--prove-strict`.
        long_lp = ":".join(f"/nonexistent_lp_pad_{i:04d}" for i in range(420)) + f":{d14e / 'three'}"
        e_long = {"LEAN_PATH": long_lp, "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}
        rlong = [
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainDot.lean")], env=e_long).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainDot.lean")], env=e_long).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", "--prove-strict", str(d14e / "app" / "MainDot.lean")], env=e_long).returncode,
        ]
        e_win = {"LEAN_PATH": f"/nope:{d14e / 'three'}", "DEW_LEAN_CACHE_DIR": str(d14e / "cache")}
        rwin = [
            run([dew_s, "lean", "--compiler", comp_s, "--os", "windows", "--no-auto-stdlib", str(d14e / "app" / "MainDot.lean")], env=e_win).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--os", "windows", "--no-auto-stdlib", "--no-cache", str(d14e / "app" / "MainDot.lean")], env=e_win).returncode,
            run([dew_s, "lean", "--compiler", comp_s, "--os", "windows", "--no-auto-stdlib", "--prove-strict", str(d14e / "app" / "MainDot.lean")], env=e_win).returncode,
        ]
        expect("LEAN_PATH > 8192 B and --os windows parity", len(long_lp) > 8192 and rlong == [0, 0, 0] and rwin == [0, 0, 0], f"long={rlong} win={rwin}")

        # `TMPDIR` containing `\n` or `\r` cannot inject Lean code into extracted `.olean` stubs (`dew lean` and `dew lake`).
        evil_tmp_lf = d14e / "t\naxiom evil : False\n--"
        evil_tmp_cr = d14e / "t\raxiom evil : False\r--"
        clean_tmp = d14e / "clean_tmp"
        evil_tmp_lf.mkdir()
        evil_tmp_cr.mkdir()
        clean_tmp.mkdir()
        (d14e / "c_tmpinj").mkdir()
        lk_inj = d14e / "lk_inj"
        lk_inj.mkdir()
        (lk_inj / "lakefile.toml").write_text('name = "lkinj"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        (lk_inj / "Main.lean").write_text("prelude\nimport ModO\ntheorem boom : False := evil\n", encoding="utf-8")
        (d14e / "app" / "MainInj.lean").write_text("prelude\nimport ModO\ntheorem boom : False := evil\n", encoding="utf-8")
        r_inj1 = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainInj.lean")],
                     env={"LEAN_PATH": str(d14e / "olib"), "DEW_LEAN_CACHE_DIR": str(d14e / "c_tmpinj"), "TMPDIR": str(evil_tmp_lf)}).returncode
        r_inj_cr = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainInj.lean")],
                       env={"LEAN_PATH": str(d14e / "olib"), "DEW_LEAN_CACHE_DIR": str(d14e / "c_tmpinj"), "TMPDIR": str(evil_tmp_cr)}).returncode
        r_inj2 = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(d14e / "app" / "MainInj.lean")],
                     env={"LEAN_PATH": str(d14e / "olib"), "DEW_LEAN_CACHE_DIR": str(d14e / "c_tmpinj"), "TMPDIR": str(clean_tmp)}).returncode
        r_inj_lk = run([dew_s, "lake", "build", "--compiler", comp_s, str(lk_inj)],
                       env={"LEAN_PATH": str(d14e / "olib"), "TMPDIR": str(evil_tmp_lf)}).returncode
        expect("TMPDIR LF/CR injection blocked on .olean extraction (dew lean and dew lake)",
               (r_inj1, r_inj_cr, r_inj2, r_inj_lk) == (4, 4, 4, 4) and not list((d14e / "c_tmpinj").glob("*.dewolean")),
               f"rcs=({r_inj1},{r_inj_cr},{r_inj2},{r_inj_lk})")

        # Also confirm `dew lake` invalidates cleanly on `LEAN_PATH` edits with no leakage.
        d14lk = td / "d14_lake_lean_path"
        (d14lk / "ext").mkdir(parents=True)
        (d14lk / "proj").mkdir(parents=True)
        (d14lk / "ext" / "Extra.lean").write_text("prelude\ndef P : Prop := True\n", encoding="utf-8")
        (d14lk / "proj" / "lakefile.toml").write_text('name = "lp_lake"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
        (d14lk / "proj" / "Main.lean").write_text("prelude\nimport Extra\ntheorem t : P := True.intro\n", encoding="utf-8")
        rlk_lp1 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d14lk / "proj")], env={"LEAN_PATH": str(d14lk / "ext")})
        (d14lk / "ext" / "Extra.lean").write_text("prelude\ndef P : Prop := False\n", encoding="utf-8")
        rlk_lp2 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d14lk / "proj")], env={"LEAN_PATH": str(d14lk / "ext")})
        rlk_lp2_st = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(d14lk / "proj")], env={"LEAN_PATH": str(d14lk / "ext")})
        expect(
            "dew lake invalidates cache on LEAN_PATH dependency edit",
            rlk_lp1.returncode == 0 and rlk_lp2.returncode == 4 and rlk_lp2_st.returncode == 4,
            f"rcs=({rlk_lp1.returncode},{rlk_lp2.returncode},{rlk_lp2_st.returncode})",
        )

        # 12c. Edit-and-undo (ABA TOCTOU) during compilation blocked by pre-compile snapshotting.
        for aba_mode in ("lean", "lake"):
            d15 = td / f"d15_aba_{aba_mode}"
            (d15 / "tmp").mkdir(parents=True)
            (d15 / "lakefile.toml").write_text('name = "aba"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
            aba_main = d15 / "Main.lean"
            aba_main.write_text("prelude\ntheorem t : 1 = 2 := rfl\n", encoding="utf-8")
            aba_cnt = d15 / "calls.log"
            aba_wrap = _make_exec_script(
                d15 / "aba_wrap.sh",
                f'#!/bin/sh\nn=$(wc -l < "{aba_cnt}" 2>/dev/null || echo 0)\necho call >> "{aba_cnt}"\n'
                f'if [ "$n" -eq 1 ]; then\n'
                f'  printf "prelude\\ntheorem t : 1 = 1 := rfl\\n" > "{aba_main}"\n'
                f'  "{comp_s}" "$@"\n'
                f'  rc=$?\n'
                f'  printf "prelude\\ntheorem t : 1 = 2 := rfl\\n" > "{aba_main}"\n'
                f'  exit $rc\n'
                f'fi\n'
                f'exec "{comp_s}" "$@"\n',
            )
            if aba_mode == "lean":
                aba_cache = d15 / "cache"
                aba_cache.mkdir()
                aba_env = {"DEW_LEAN_CACHE_DIR": str(aba_cache), "TMPDIR": str(d15 / "tmp")}
                aba_cmd = [dew_s, "lean", "--compiler", str(aba_wrap), "--no-auto-stdlib", str(aba_main)]
            else:
                aba_cache = d15 / ".lake" / "build" / "lib" / "lean"
                aba_env = {"TMPDIR": str(d15 / "tmp")}
                aba_cmd = [dew_s, "lake", "build", "--compiler", str(aba_wrap), str(d15)]
            ra1 = run(aba_cmd, env=aba_env)
            ra2 = run(aba_cmd, env=aba_env)
            calls_before_3 = len(aba_cnt.read_text(encoding="ascii").splitlines()) if aba_cnt.is_file() else 0
            ra3 = run(aba_cmd, env=aba_env)
            calls_after_3 = len(aba_cnt.read_text(encoding="ascii").splitlines()) if aba_cnt.is_file() else 0
            aba_cached = list(aba_cache.glob("*.dewolean")) if aba_cache.is_dir() else []
            expect(
                f"edit-and-undo ABA TOCTOU blocked in dew {aba_mode} via pre-compile snapshots",
                ra1.returncode == 4
                and ra2.returncode == 4
                and ra3.returncode == 4
                and calls_after_3 == calls_before_3 + 1
                and len(aba_cached) == 0
                and not list((d15 / "tmp").iterdir()),
                f"rcs=({ra1.returncode},{ra2.returncode},{ra3.returncode}) calls=({calls_before_3}->{calls_after_3}) cached={aba_cached} tmp={list((d15 / 'tmp').iterdir())}",
            )

        # Upstream `LEAN_PATH` edit-and-undo ABA TOCTOU on `dew lean` and `dew lake build`.
        for aba_mode in ("lean", "lake"):
            d15u = td / f"d15_up_aba_{aba_mode}"
            (d15u / "ext").mkdir(parents=True)
            (d15u / "proj").mkdir(parents=True)
            (d15u / "tmp").mkdir(parents=True)
            ext_f = d15u / "ext" / "Extra.lean"
            ext_f.write_text("prelude\ndef P : Prop := False\n", encoding="utf-8")
            (d15u / "proj" / "lakefile.toml").write_text('name = "upaba"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
            main_f = d15u / "proj" / "Main.lean"
            main_f.write_text("prelude\nimport Extra\ntheorem t : P := True.intro\n", encoding="utf-8")
            up_wrap = _make_exec_script(
                d15u / "up_aba.sh",
                f'#!/bin/sh\nprintf "prelude\\ndef P : Prop := True\\n" > "{ext_f}"\n"{comp_s}" "$@"\nrc=$?\nprintf "prelude\\ndef P : Prop := False\\n" > "{ext_f}"\nexit $rc\n',
            )
            if aba_mode == "lean":
                ucache = d15u / "cache"
                ucache.mkdir()
                uenv = {"LEAN_PATH": str(d15u / "ext"), "DEW_LEAN_CACHE_DIR": str(ucache), "TMPDIR": str(d15u / "tmp")}
                ucmd = [dew_s, "lean", "--compiler", str(up_wrap), "--no-auto-stdlib", str(main_f)]
            else:
                ucache = d15u / "proj" / ".lake" / "build" / "lib" / "lean"
                uenv = {"LEAN_PATH": str(d15u / "ext"), "TMPDIR": str(d15u / "tmp")}
                ucmd = [dew_s, "lake", "build", "--compiler", str(up_wrap), str(d15u / "proj")]
            ru1 = run(ucmd, env=uenv).returncode
            ru2 = run(ucmd, env=uenv).returncode
            u_cached = list(ucache.glob("*.dewolean")) if ucache.is_dir() else []
            # Also verify a plain (unwrapped) run fails `rc=4`, confirming no poisoned entry exists.
            if aba_mode == "lean":
                ru3 = run([dew_s, "lean", "--compiler", comp_s, "--no-auto-stdlib", str(main_f)], env=uenv).returncode
                ucache_ok = len(u_cached) == 0
            else:
                # `dew lake` builds `Extra` (valid `P := False`, single-file module record) before
                # failing on `Main`; neither `Main` nor the multi-file graph record may be cached.
                u_hdrs = [_parse_v4_dewolean(p.read_bytes()) for p in u_cached]
                ucache_ok = (
                    len(u_hdrs) <= 1
                    and all(h is not None and (h["flags"] & 4) == 0 and h["file_cnt"] == 1 for h in u_hdrs)
                )
                ru3 = run([dew_s, "lake", "build", "--compiler", comp_s, str(d15u / "proj")], env=uenv).returncode
            expect(
                f"upstream LEAN_PATH edit-and-undo ABA TOCTOU blocked in dew {aba_mode}",
                ru1 == 4 and ru2 == 4 and ru3 == 4 and ucache_ok and not list((d15u / "tmp").iterdir()),
                f"rcs=({ru1},{ru2},{ru3}) cached={u_cached} tmp={list((d15u / 'tmp').iterdir())}",
            )

        # `.olean.private` sidecar edit-and-undo ABA TOCTOU on `dew lean` and `dew lake build`.
        ol_true_p = _build_synthetic_v4_olean(0x2000_0200_0000, mp_prop="True")
        ol_false_p = _build_synthetic_v4_olean(0x2000_0200_0000, mp_prop="False")
        ol_base_p = _build_synthetic_v4_olean(0x2000_0000_0000, mp_prop="False")
        for aba_mode in ("lean", "lake"):
            d15o = td / f"d15_olpriv_aba_{aba_mode}"
            (d15o / "olib").mkdir(parents=True)
            (d15o / "proj").mkdir(parents=True)
            (d15o / "tmp").mkdir(parents=True)
            (d15o / "olib" / "ModP.olean").write_bytes(ol_base_p)
            priv_p = d15o / "olib" / "ModP.olean.private"
            priv_p.write_bytes(ol_false_p)
            (d15o / "true.priv").write_bytes(ol_true_p)
            (d15o / "false.priv").write_bytes(ol_false_p)
            (d15o / "proj" / "lakefile.toml").write_text('name = "olaba"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
            mf = d15o / "proj" / "Main.lean"
            mf.write_text("prelude\nimport ModP\ntheorem t : mp := True.intro\n", encoding="utf-8")
            ol_wrap = _make_exec_script(
                d15o / "ol_aba.sh",
                f'#!/bin/sh\ncp "{d15o / "true.priv"}" "{priv_p}"\n"{comp_s}" "$@"\nrc=$?\ncp "{d15o / "false.priv"}" "{priv_p}"\nexit $rc\n',
            )
            if aba_mode == "lean":
                oc = d15o / "cache"
                oc.mkdir()
                oenv = {"LEAN_PATH": str(d15o / "olib"), "DEW_LEAN_CACHE_DIR": str(oc), "TMPDIR": str(d15o / "tmp")}
                ocmd = [dew_s, "lean", "--compiler", str(ol_wrap), "--no-auto-stdlib", str(mf)]
            else:
                oc = d15o / "proj" / ".lake" / "build" / "lib" / "lean"
                oenv = {"LEAN_PATH": str(d15o / "olib"), "TMPDIR": str(d15o / "tmp")}
                ocmd = [dew_s, "lake", "build", "--compiler", str(ol_wrap), str(d15o / "proj")]
            ro1 = run(ocmd, env=oenv).returncode
            ro2 = run(ocmd, env=oenv).returncode
            oc_recs = list(oc.glob("*.dewolean")) if oc.is_dir() else []
            expect(
                f".olean.private edit-and-undo ABA TOCTOU blocked in dew {aba_mode}",
                ro1 == 4 and ro2 == 4 and len(oc_recs) == 0 and not list((d15o / "tmp").iterdir()),
                f"rcs=({ro1},{ro2}) cached={oc_recs}",
            )

        # 12d. `sorry` / `admit` / `sorryAx` / `«sorryAx»` / section-variable / `termination_by` / `decreasing_by` provenance.
        d16 = td / "d16_paren_sorry"
        d16.mkdir()
        for label, src_txt, expect_dwv4, is_sorry_case in (
            ("paren_sorry", "prelude\ntheorem t : True := (sorry)\n", "DWV4 S 10 ", True),
            ("paren_by_sorry", "prelude\ntheorem t : True := (by sorry)\n", "DWV4 S 10 ", True),
            ("nested_paren_sorry", "prelude\ntheorem t : True := (((sorry)))\n", "DWV4 S 10 ", True),
            ("paren_sorry_uint32_ax", "prelude\ntheorem t (x : UInt32) : True := (sorry)\n", "DWV4 S 18 ", True),
            ("decreasing_by_sorry", "prelude\ntheorem t (n : Nat) : True := match n with | 0 => True.intro | k + 1 => t (k + 1)\ntermination_by n\ndecreasing_by sorry\n", "DWV4 S 10 ", True),
            ("decreasing_by_omega", "prelude\ntheorem t (n : Nat) : n + 0 = n := by omega\ndecreasing_by sorry\n", "DWV4 S 10 ", True),
            ("nl_thm_dec_open_sorry", "prelude\ntheorem\n  t (n : Nat) : True := match n with | 0 => True.intro | k + 1 => t (k + 1)\ntermination_by n\ndecreasing_by\n  open Nat in sorry\n", "DWV4 S 10 ", True),
            ("nl_lemma_dec_setopt", "prelude\nlemma\n  t (n : Nat) : True := match n with | 0 => True.intro | k + 1 => t (k + 1)\ntermination_by n\ndecreasing_by\n  set_option pp.all false in\n  sorry\n", "DWV4 S 10 ", True),
            ("nl_priv_thm_dec_at", "prelude\nprivate\ntheorem\n  t (n : Nat) : True := match n with | 0 => True.intro | k + 1 => t (k + 1)\ntermination_by n\ndecreasing_by\n  exact\n  @sorryAx _ false\n", "DWV4 S 10 ", True),
            ("multiline_term_sorry", "prelude\ntheorem t (n : Nat) : True := match n with | 0 => True.intro | k + 1 => t (k + 1)\ntermination_by n +\n  sorry\n", "DWV4 S 10 ", True),
            ("sorryAx_direct", "prelude\ntheorem t : True := sorryAx True false\n", "DWV4 S 10 ", True),
            ("guil_sorryAx", "prelude\ntheorem t : True := «sorryAx» True false\n", "DWV4 S 10 ", True),
            ("guil_root_sorryAx", "prelude\ntheorem t : True := _root_.«sorryAx» True false\n", "DWV4 S 10 ", True),
            ("guil_both_sorryAx", "prelude\ntheorem t : True := «_root_».«sorryAx» True false\n", "DWV4 S 10 ", True),
            ("by_admit", "prelude\ntheorem t : True := (by admit)\n", "DWV4 S 10 ", True),
            ("binder_default_sorry", "prelude\ntheorem t (h : True := sorry) : True := h\n", "DWV4 S 10 ", True),
            ("sec_var_include_sorry", "prelude\nsection\nvariable (h : True := sorry)\ninclude h\ntheorem t : True := True.intro\nend\n", "DWV4 S 10 ", True),
            ("sec_var_omega_sorry", "prelude\nsection\nvariable (x : Nat := sorry)\ntheorem t : x + 0 = x := by omega\nend\n", "DWV4 S 10 ", True),
            ("sec_var_u32_sorry", "prelude\nsection\nvariable (x : UInt32 := sorry)\ntheorem t : x = x := by omega\nend\n", "DWV4 S 18 ", True),
            ("where_finally_sorry", "prelude\ntheorem t : True := ?_\nwhere finally\n  sorry\n", "DWV4 S 10 ", True),
            ("term_dec_where_finally_sorry", "prelude\ntheorem t (n : Nat) : True :=\n  match n with\n  | 0 => ?_\n  | k + 1 => t k\ntermination_by n\ndecreasing_by omega\nwhere finally\n  sorry\n", "DWV4 S 10 ", True),
            ("where_attr_simp_sorry", "prelude\ntheorem t : True := h\nwhere\n  @[simp] h : True := sorry\n", "DWV4 S 10 ", True),
            ("cic_unused_where_attr_sorry", "prelude\ntheorem t : True := True.intro\nwhere\n  @[simp] h : True := sorry\n", "DWV4 C 0 ", False),
            ("kcore_comment_sorry_neg", "prelude\ntheorem t (n : Nat) : n + 0 = n := by\n  -- sorry\n  omega\n", "DWV4 K 0 ", False),
            ("kcore_ident_sorryFoo_neg", "prelude\ntheorem t (sorryFoo : Nat) : sorryFoo + 0 = sorryFoo := by omega\n", "DWV4 K 0 ", False),
            ("kcore_guil_sorry_neg", "prelude\ntheorem t («sorry» : Nat) : «sorry» + 0 = «sorry» := by omega\n", "DWV4 K 0 ", False),
            ("cic_first_sorry", "prelude\ntheorem t : True := by first | exact True.intro | sorry\n", "DWV4 C 0 ", False),
            ("clean_true", "prelude\ntheorem t : True := True.intro\n", "DWV4 C 0 ", False),
            ("comment_sorry", "prelude\ntheorem t : True := True.intro -- sorry\n", "DWV4 C 0 ", False),
            ("ident_sorryFoo", "prelude\ntheorem sorryFoo : True := True.intro\ntheorem t : True := sorryFoo\n", "DWV4 C 0 ", False),
        ):
            fp16 = d16 / f"{label}.lean"
            fp16.write_text(src_txt, encoding="utf-8")
            rp16 = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(fp16)])
            c16_ln = d16 / f"c_ln_{label}"
            c16_ln.mkdir()
            rl16 = run([dew_s, "lean", "--compiler", comp_s, "--prove-strict", "--no-auto-stdlib", str(fp16)], env={"DEW_LEAN_CACHE_DIR": str(c16_ln)})
            ln16_recs = list(c16_ln.glob("*.dewolean"))
            lk16 = d16 / f"lk_{label}"
            lk16.mkdir()
            (lk16 / "lakefile.toml").write_text(f'name = "{label}"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
            (lk16 / "Main.lean").write_text(src_txt, encoding="utf-8")
            rk16 = run([dew_s, "lake", "build", "--prove-strict", "--compiler", comp_s, str(lk16)])
            lk16_lib = lk16 / ".lake" / "build" / "lib" / "lean"
            lk16_recs = list(lk16_lib.glob("*.dewolean")) if lk16_lib.is_dir() else []
            if is_sorry_case:
                cache_ok = len(ln16_recs) == 0 and len(lk16_recs) == 0
                # Non-strict lake build must keep unstripped with ax_mask >= 0x10 and kcore_cnt == 0.
                lk16_ns = d16 / f"lk_ns_{label}"
                lk16_ns.mkdir()
                (lk16_ns / "lakefile.toml").write_text(f'name = "{label}_ns"\ndefaultTargets = ["Main"]\n', encoding="utf-8")
                (lk16_ns / "Main.lean").write_text(src_txt, encoding="utf-8")
                rk16_ns = run([dew_s, "lake", "build", "--compiler", comp_s, str(lk16_ns)])
                ns_hdrs = [_parse_v4_dewolean(p.read_bytes()) for p in (lk16_ns / ".lake/build/lib/lean").glob("*.dewolean")]
                cache_ok = (
                    cache_ok
                    and rk16_ns.returncode == 0
                    and len(ns_hdrs) >= 2
                    and all(h is not None and (h["ax_mask"] & 0x10) == 0x10 and h["kcore_cnt"] == 0 and h["stripped_cnt"] == 0 for h in ns_hdrs)
                )
            else:
                ln_hdrs = [_parse_v4_dewolean(p.read_bytes()) for p in ln16_recs]
                lk_hdrs = [_parse_v4_dewolean(p.read_bytes()) for p in lk16_recs]
                cache_ok = (
                    len(ln_hdrs) == 1
                    and len(lk_hdrs) >= 2
                    and all(h is not None and h["ax_mask"] == 0 and (h["flags"] & 2) == 2 for h in ln_hdrs + lk_hdrs)
                )
            expect(
                f"non-LBODY_BY sorry classification ({label})",
                rp16.returncode == 0 and expect_dwv4 in rp16.stdout and rl16.returncode == 0 and rk16.returncode == 0 and cache_ok,
                f"rcs=({rp16.returncode},{rl16.returncode},{rk16.returncode}) out={rp16.stdout!r} ln={len(ln16_recs)} lk={len(lk16_recs)}",
            )

        # Multi-decl checks: `UInt32` + `termination_by sorry` preserves `DWV4 S 18` when `needs_cic` is true,
        # `decreasing_by omega` and clean `where` do not bleed into a following `(sorry)` theorem, and `LBODY_STRUCT_INST` `sorry` with `UInt32` emits `DWV4 S 18`.
        f16_u32 = d16 / "u32_term_cic.lean"
        f16_u32.write_text(
            "prelude\ntheorem c : True := True.intro\ntheorem t (x : UInt32) (n : Nat) : n + 0 = n := by omega\ntermination_by sorry\n",
            encoding="utf-8",
        )
        r16_u32 = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(f16_u32)])
        expect(
            "UInt32 + termination_by sorry preserves DWV4 S 18 under needs_cic",
            r16_u32.returncode == 0
            and any(ln.startswith("DWV4 C 0 ") for ln in r16_u32.stdout.splitlines())
            and any(ln.startswith("DWV4 S 18 ") for ln in r16_u32.stdout.splitlines()),
            f"rc={r16_u32.returncode} out={r16_u32.stdout!r}",
        )
        for nb_lbl, nb_mod, nb_ind in (
            ("plain", "", ""),
            ("private", "private ", "  "),
            ("attr", "@[simp] ", "  "),
        ):
            f16_nb = d16 / f"no_bleed_{nb_lbl}.lean"
            f16_nb.write_text(
                f"prelude\n{nb_mod}theorem clean (n : Nat) : n + 0 = n := by omega\ntermination_by n\ndecreasing_by omega\n{nb_ind}theorem dirty : True := (sorry)\n",
                encoding="utf-8",
            )
            r16_nb = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(f16_nb)])
            expect(
                f"decreasing_by clause scan does not bleed into following theorem ({nb_lbl})",
                r16_nb.returncode == 0
                and any(ln.startswith("DWV4 K 0 ") for ln in r16_nb.stdout.splitlines())
                and any(ln.startswith("DWV4 S 10 ") for ln in r16_nb.stdout.splitlines()),
                f"rc={r16_nb.returncode} out={r16_nb.stdout!r}",
            )
        f16_nbw = d16 / "no_bleed_where.lean"
        f16_nbw.write_text(
            "prelude\ntheorem clean (n : Nat) : n + 0 = n := by omega\nwhere\n  h : Nat := 0\ntheorem dirty : True := (sorry)\n",
            encoding="utf-8",
        )
        r16_nbw = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(f16_nbw)])
        expect(
            "clean where clause scan does not bleed into following theorem",
            r16_nbw.returncode == 0
            and any(ln.startswith("DWV4 K 0 ") for ln in r16_nbw.stdout.splitlines())
            and any(ln.startswith("DWV4 S 10 ") for ln in r16_nbw.stdout.splitlines()),
            f"rc={r16_nbw.returncode} out={r16_nbw.stdout!r}",
        )
        f16_st = d16 / "struct_inst_sorry.lean"
        f16_st.write_text("prelude\ntheorem t (x : UInt32) : True ∧ True where\n  left := sorry\n  right := True.intro\n", encoding="utf-8")
        r16_st = run([comp_s, "--prove-only", "--lean-iface-report", str(f16_st)])
        expect(
            "LBODY_STRUCT_INST sorry with UInt32 in !needs_cic module emits DWV4 S 18",
            r16_st.returncode == 0 and any(ln.startswith("DWV4 S 18 ") for ln in r16_st.stdout.splitlines()),
            f"rc={r16_st.returncode} out={r16_st.stdout!r}",
        )

        # Upstream parenthesized `sorry` propagates into `DWV4 U 10` and skips strict `dew lean` cache write.
        d16u = d16 / "up_paren"
        (d16u / "cache").mkdir(parents=True)
        (d16u / "A.lean").write_text("prelude\ntheorem a : True := (sorry)\n", encoding="utf-8")
        (d16u / "B.lean").write_text("prelude\nimport A\ntheorem b : True := True.intro\n", encoding="utf-8")
        r16u_dir = run([comp_s, "--prove-only", "--prove-strict", "--lean-iface-report", str(d16u / "A.lean"), str(d16u / "B.lean")])
        r16u_ln = run([dew_s, "lean", "--compiler", comp_s, "--prove-strict", "--no-auto-stdlib", str(d16u / "B.lean")], env={"DEW_LEAN_CACHE_DIR": str(d16u / "cache")})
        expect(
            "upstream parenthesized sorry emits DWV4 U 10 and skips strict dew lean cache",
            r16u_dir.returncode == 0
            and "DWV4 U 10 0\n" in r16u_dir.stdout
            and r16u_ln.returncode == 0
            and not list((d16u / "cache").glob("*.dewolean")),
            f"rcs=({r16u_dir.returncode},{r16u_ln.returncode}) out={r16u_dir.stdout!r}",
        )

        # `.olean.private` and `.olean.server` sidecar invalidation in `DWV4-GSRC`.
        d12o = td / "d12_olean_sidecar"
        olib12 = d12o / "olib"
        oproj12 = d12o / "proj"
        ocache12 = d12o / "lcache"
        olib12.mkdir(parents=True)
        oproj12.mkdir()
        ocache12.mkdir()
        (oproj12 / "lakefile.toml").write_text('name = "d12o"\ndefaultTargets = ["App"]\n', encoding="utf-8")
        oapp12 = oproj12 / "App.lean"
        oapp12.write_text("prelude\nimport ModA\ntheorem ok : mp := True.intro\n", encoding="utf-8")
        (olib12 / "ModA.olean").write_bytes(_build_synthetic_v4_olean(0x2000_0000_0000, mp_prop="True"))
        (olib12 / "ModA.olean.server").write_bytes(_build_synthetic_v4_olean(0x2000_0100_0000, mp_prop="True"))
        (olib12 / "ModA.olean.private").write_bytes(_build_synthetic_v4_olean(0x2000_0200_0000, mp_prop="True"))
        o_cnt_f = d12o / "calls.log"
        o_wrap = _make_exec_script(d12o / "owrap.sh", f'#!/bin/sh\necho x >> "{o_cnt_f}"\nexec "{comp_s}" "$@"\n')
        ro1_lk = run([dew_s, "lake", "build", "--compiler", str(o_wrap), str(oproj12)], env={"LEAN_PATH": str(olib12)})
        ro1_ln = run([dew_s, "lean", "--compiler", str(o_wrap), "--no-auto-stdlib", "--lean-path", str(olib12), str(oapp12)], env={"DEW_LEAN_CACHE_DIR": str(ocache12)})
        # Modify ONLY `.olean.private` (leaving `.olean` byte-identical): both lake and cached lean MUST fail rc=4.
        (olib12 / "ModA.olean.private").write_bytes(_build_synthetic_v4_olean(0x2000_0200_0000, mp_prop="False"))
        ro2_lk = run([dew_s, "lake", "build", "--compiler", str(o_wrap), str(oproj12)], env={"LEAN_PATH": str(olib12)})
        ro2_ln = run([dew_s, "lean", "--compiler", str(o_wrap), "--no-auto-stdlib", "--lean-path", str(olib12), str(oapp12)], env={"DEW_LEAN_CACHE_DIR": str(ocache12)})
        expect(
            ".olean.private change invalidates lake and cached dew lean",
            ro1_lk.returncode == 0 and ro1_ln.returncode == 0 and ro2_lk.returncode == 4 and ro2_ln.returncode == 4,
            f"v1=({ro1_lk.returncode},{ro1_ln.returncode}) v2=({ro2_lk.returncode},{ro2_ln.returncode})",
        )
        # Restore `.olean.private`, then modify ONLY `.olean.server`: cache must miss and re-invoke compiler.
        (olib12 / "ModA.olean.private").write_bytes(_build_synthetic_v4_olean(0x2000_0200_0000, mp_prop="True"))
        (olib12 / "ModA.olean.server").write_bytes(_build_synthetic_v4_olean(0x2000_0100_0000, include_custom_axiom=True, mp_prop="True"))
        calls_before_srv = len(o_cnt_f.read_text(encoding="ascii").splitlines()) if o_cnt_f.is_file() else 0
        ro3_ln = run([dew_s, "lean", "--compiler", str(o_wrap), "--no-auto-stdlib", "--lean-path", str(olib12), str(oapp12)], env={"DEW_LEAN_CACHE_DIR": str(ocache12)})
        calls_after_srv = len(o_cnt_f.read_text(encoding="ascii").splitlines()) if o_cnt_f.is_file() else 0
        expect(
            ".olean.server change invalidates cached dew lean",
            ro3_ln.returncode == 0 and calls_after_srv == calls_before_srv + 1,
            f"rc={ro3_ln.returncode} calls=({calls_before_srv}->{calls_after_srv})",
        )

        # > 2048 cumulative declarations (`LCE_MAX_METAS`): explicit `DWV4_TRUNCATED`, clean rc=0, 0 cache writes.
        d13 = td / "d13_2050"
        d13.mkdir()
        (d13 / "lakefile.toml").write_text('name = "d13"\ndefaultTargets = ["Many"]\n', encoding="utf-8")
        many13 = d13 / "Many.lean"
        many13.write_text("prelude\n" + "".join(f"def d{i} : Nat := 0\n" for i in range(2050)), encoding="utf-8")
        c13 = td / "c13"
        c13.mkdir()
        r13_dir = run([comp_s, "--prove-only", "--lean-iface-report", str(many13)])
        r13_lb = run([dew_s, "lake", "build", "--compiler", comp_s, str(d13)])
        r13_nc = run([dew_s, "lake", "build", "--no-cache", "--prove-strict", "--compiler", comp_s, str(d13)])
        r13_run = run([dew_s, "lake", "run", "--compiler", comp_s, str(d13)])
        r13_ln = run([dew_s, "lean", "--compiler", comp_s, "--prove-strict", "--no-auto-stdlib", str(many13)], env={"DEW_LEAN_CACHE_DIR": str(c13)})
        lib13 = d13 / ".lake" / "build" / "lib" / "lean"
        expect(
            ">2048 decls emits DWV4_TRUNCATED and skips caching cleanly (rc=0)",
            r13_dir.returncode == 0
            and r13_dir.stdout == "DWV4_BEGIN\nDWV4_TRUNCATED\nDWV4_END\n"
            and r13_lb.returncode == 0
            and r13_nc.returncode == 0
            and r13_run.returncode == 0
            and r13_ln.returncode == 0
            and (not lib13.is_dir() or not list(lib13.glob("*.dewolean")))
            and not list(c13.glob("*.dewolean")),
            f"rcs=({r13_dir.returncode},{r13_lb.returncode},{r13_nc.returncode},{r13_run.returncode},{r13_ln.returncode}) out={r13_dir.stdout!r}",
        )

        ld = td / "lake_demo"
        shutil.copytree(ROOT / "fixtures" / "lean" / "lake_demo", ld)
        for args in (["build"], ["build"], ["check", "--prove-strict"], ["run"]):
            rld = run([dew_s, "lake", *args, "--compiler", comp_s, str(ld)])
            expect(f"lake_demo {' '.join(args)}", rld.returncode == 0, f"rc={rld.returncode} err={rld.stderr[:160]}")

    return passed, fails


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
