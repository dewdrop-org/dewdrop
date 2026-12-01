(module
  (import "wasi_snapshot_preview1" "path_open"
    (func $open (param i32 i32 i32 i32 i32 i64 i64 i32 i32) (result i32)))
  ;; The Dew binding supplies open flags and base rights. Follow symlinks
  ;; within the preopen the same way as the existing Preview 1 runtime.
  (func (export "path_open") (param $directory i32) (param $path i32)
    (param $length i32) (param $flags i32) (param $rights i64) (param $result i32) (result i32)
    (call $open (local.get $directory) (i32.const 1) (local.get $path)
      (local.get $length) (local.get $flags) (local.get $rights) (i64.const 0)
      (i32.const 0) (local.get $result))))
