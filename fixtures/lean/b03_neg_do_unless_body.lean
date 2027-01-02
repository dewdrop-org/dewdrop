def test (b : Bool) : IO Unit := do
  unless b do
    let x : Bool := 1
    pure ()
