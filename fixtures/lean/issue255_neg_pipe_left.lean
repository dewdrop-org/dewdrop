-- Negative regression test for GitHub issue #255:
-- Must fail closed when an equality involving `<|` and `id` is false.

theorem bad_pipe_left_eq : (id <| 3) = 4 := by rfl
