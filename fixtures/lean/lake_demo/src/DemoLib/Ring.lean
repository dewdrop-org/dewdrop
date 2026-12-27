-- Workspace library `DemoLib.Ring` importing Lake dependency `MathPkg.Monoid`
import MathPkg.Monoid

def DemoLib.binomialSum (a b : UInt64) : UInt64 :=
  MathPkg.mulAdd a a (2 * a * b + b * b)

theorem DemoLib.square_binomial (a b : Int) :
    (a + b) * (a + b) = a * a + 2 * a * b + b * b := by
  ring

theorem DemoLib.diff_of_squares (a b : Int) :
    (a - b) * (a + b) = a * a - b * b := by
  ring
