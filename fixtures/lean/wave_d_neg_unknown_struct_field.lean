-- Wave D Fail-Closed Negative Fixture: Unknown struct field in named-field pattern
structure Pt where
  x : UInt32
  y : UInt32

def bad_struct_field (p : Pt) : UInt32 :=
  match p with
  | { z := a } => a
