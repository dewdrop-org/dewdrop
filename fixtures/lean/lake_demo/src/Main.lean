-- Lake executable entry point importing `DemoLib.Ring` (and transitively `MathPkg.Monoid`)
import DemoLib.Ring

theorem Main.cube_identity (a b : Int) :
    (a + b) * (a + b) * (a + b) = a * a * a + 3 * a * a * b + 3 * a * b * b + b * b * b := by
  ring

def main : IO UInt32 := do
  -- (3 + 4)^2 = 49
  let r := DemoLib.binomialSum 3 4
  if r == 49 then
    return 0
  else
    return 1
