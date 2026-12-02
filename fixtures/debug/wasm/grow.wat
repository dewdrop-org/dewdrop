(module
  (import "wasi_snapshot_preview1" "sched_yield" (func $host_yield (result i32)))
  (memory (export "data") 1 2)
  (data (i32.const 0) "\15\00\00\00")
  (func (export "grow") (param i32) (result i32)
    (drop (call $host_yield))
    (drop (memory.grow (i32.const 1)))
    (i32.store (i32.const 65536) (local.get 0))
    (i32.load (i32.const 65536))))
