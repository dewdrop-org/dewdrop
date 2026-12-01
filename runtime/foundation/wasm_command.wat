(module
  (import "rt" "foundation_command" (func $run (result i32)))
  (import "os" "process_exit" (func $exit (param i32)))
  (func (export "_start") (call $exit (call $run))))
