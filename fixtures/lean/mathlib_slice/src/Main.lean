import Mathlib.Logic
import Mathlib.Algebra.Monoid

open Mathlib.Logic
open Mathlib.Algebra

theorem main_outparam_check : HScale.hScale 3 4 = 7 := rfl

theorem main_diamond_nat (a : Nat) : MySemigroup.op a MyMonoid.one = a :=
  op_one_right a

theorem main_diamond_left_comm (a b c : Nat) :
    MySemigroup.op a (MySemigroup.op b c) = MySemigroup.op b (MySemigroup.op a c) :=
  op_left_comm a b c

theorem main_prop_ext (P Q : Prop) : (P ∧ Q) = (Q ∧ P) :=
  and_comm_eq P Q

theorem main_direct_inst_check : MyCommMonoid Nat := inferInstance
