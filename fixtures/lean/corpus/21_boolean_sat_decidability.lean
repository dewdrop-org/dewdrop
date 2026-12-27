-- Corpus 21: Boolean Circuit Equivalence & Propositional SAT Decidability
-- Verifies full-adder sum/carry symmetry, MUX selection laws, and NAND completeness.

def nand (a b : Bool) : Bool := !(a && b)

def mux2 (sel a b : Bool) : Bool := if sel then a else b

def halfAdderSum (a b : Bool) : Bool := (a && (!b)) || ((!a) && b)
def halfAdderCarry (a b : Bool) : Bool := a && b

theorem nand_not (a : Bool) : nand a a = (!a) := by
  decide

theorem nand_and (a b : Bool) : nand (nand a b) (nand a b) = (a && b) := by
  decide

theorem nand_or (a b : Bool) : nand (nand a a) (nand b b) = (a || b) := by
  decide

theorem mux2_same (sel a : Bool) : mux2 sel a a = a := by
  decide

theorem mux2_not_sel (sel a b : Bool) : mux2 (!sel) a b = mux2 sel b a := by
  decide

theorem half_adder_comm_sum (a b : Bool) : halfAdderSum a b = halfAdderSum b a := by
  decide

theorem half_adder_comm_carry (a b : Bool) : halfAdderCarry a b = halfAdderCarry b a := by
  decide

theorem full_adder_carry_majority (a b c : Bool) :
    ((a && b) || (b && c) || (a && c)) = ((b && a) || (c && b) || (c && a)) := by
  decide
