(module
  (import "wasi_snapshot_preview1" "path_open"
    (func $open (param i32 i32 i32 i32 i32 i64 i64 i32 i32) (result i32)))
  ;; Low 16 bits of $flags carry WASI oflags; high 16 bits carry fdflags (e.g. APPEND=1).
  ;; Pass $rights as both base and inheriting rights so opened directories stay usable.
  (func (export "path_open") (param $directory i32) (param $path i32)
    (param $length i32) (param $flags i32) (param $rights i64) (param $result i32) (result i32)
    (call $open (local.get $directory) (i32.const 1) (local.get $path)
      (local.get $length)
      (i32.and (local.get $flags) (i32.const 65535))
      (local.get $rights) (i64.const 268435455)
      (i32.shr_u (local.get $flags) (i32.const 16))
      (local.get $result))))
