(module
  (import "wasi_snapshot_preview1" "path_open"
    (func $open (param i32 i32 i32 i32 i32 i64 i64 i32 i32) (result i32)))
  (func (export "open_read") (param $preopen i32) (param $name i32)
                            (param $length i32) (param $descriptor i32) (result i32)
    (call $open (local.get $preopen) (i32.const 1) (local.get $name)
      (local.get $length) (i32.const 0) (i64.const 2097158) (i64.const 0)
      (i32.const 0) (local.get $descriptor))))
