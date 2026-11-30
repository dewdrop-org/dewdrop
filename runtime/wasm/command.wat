(module
  (import "rt" "$call" (func $run (param i32) (result i32)))
  (import "os" "process_exit" (func $exit (param i32)))
  (func (export "_start") (call $exit (call $run (i32.const 0))))
)
