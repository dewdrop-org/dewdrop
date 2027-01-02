-- Positive diff fixture: custom inductive type and pattern matching.

inductive Dir where
  | north
  | south
  | east
  | west

def opposite (d : Dir) : Dir :=
  match d with
  | Dir.north => Dir.south
  | Dir.south => Dir.north
  | Dir.east  => Dir.west
  | Dir.west  => Dir.east

theorem opposite_involutive (d : Dir) : opposite (opposite d) = d := by
  cases d <;> rfl
