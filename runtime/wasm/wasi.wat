(module
  (import "rt" "memory" (memory $memory 0))
  (import "wasi_snapshot_preview1" "fd_write" (func $write (param i32 i32 i32 i32) (result i32)))
  (import "wasi_snapshot_preview1" "proc_exit" (func $exit (param i32)))
  (export "process_exit" (func $exit))
  (func (export "write_chunk") (param $fd i32) (param $vector i32) (param $written i32) (result i32)
    (local $errno i32)
    (local.set $errno (call $write (local.get $fd) (local.get $vector) (i32.const 1) (local.get $written)))
    (if (result i32) (i32.eq (local.get $errno) (i32.const 27)) ;; EINTR
      (then (i32.const 1))
      (else (i32.sub (i32.const 0) (local.get $errno)))))
)
