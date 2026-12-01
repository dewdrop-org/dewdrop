(module
  (memory (export "data") 1 1)
  (data (i32.const 0) "\1c\00\00\00")
  (func (export "read") (result i32)
    (i32.load (i32.const 0)))
  (func (export "trap_now") (result i32) unreachable))
