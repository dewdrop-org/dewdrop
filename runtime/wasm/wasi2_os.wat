(module
  (import "rt" "memory" (memory $mem 1))
  (import "rt" "$call" (func $run (param i32) (result i32)))
  (import "wasi:cli/exit@0.2.0" "exit" (func $exit (param i32)))
  (import "wasi:cli/stdout@0.2.0" "get-stdout" (func $get_stdout (result i32)))
  (import "wasi:cli/stderr@0.2.0" "get-stderr" (func $get_stderr (result i32)))
  (import "wasi:io/streams@0.2.0" "[method]output-stream.blocking-write-and-flush"
    (func $write_flush (param i32 i32 i32 i32)))
  (import "wasi:io/error@0.2.0" "[resource-drop]error" (func $drop_err (param i32)))

  (global $stdout (mut i32) (i32.const -1))
  (global $stderr (mut i32) (i32.const -1))

  (func $stream_for_fd (param $fd i32) (result i32)
    (if (i32.eq (local.get $fd) (i32.const 1))
      (then
        (if (i32.eq (global.get $stdout) (i32.const -1))
          (then (global.set $stdout (call $get_stdout))))
        (return (global.get $stdout))))
    (if (i32.eq (global.get $stderr) (i32.const -1))
      (then (global.set $stderr (call $get_stderr))))
    (global.get $stderr))

  ;; Matches checked runtime os.write_chunk(fd, iov_ptr, written_ptr) -> status (0=ok)
  (func (export "write_chunk") (param $fd i32) (param $iov i32) (param $written i32) (result i32)
    (local $ptr i32)
    (local $len i32)
    (local $chunk i32)
    (local $stream i32)
    (local.set $ptr (i32.load (local.get $iov)))
    (local.set $len (i32.load offset=4 (local.get $iov)))
    (if (i32.eqz (local.get $len))
      (then
        (i32.store (local.get $written) (i32.const 0))
        (return (i32.const 0))))
    (local.set $chunk
      (select (local.get $len) (i32.const 4096) (i32.lt_u (local.get $len) (i32.const 4096))))
    (local.set $stream (call $stream_for_fd (local.get $fd)))
    ;; Use scratch ret area at address 48 (16 bytes free inside low static page)
    (call $write_flush (local.get $stream) (local.get $ptr) (local.get $chunk) (i32.const 48))
    (if (i32.eqz (i32.load8_u (i32.const 48)))
      (then
        (i32.store (local.get $written) (local.get $chunk))
        (return (i32.const 0))))
    (if (i32.eqz (i32.load8_u (i32.const 52)))
      (then (call $drop_err (i32.load (i32.const 56)))))
    (i32.const 2))

  (func (export "process_exit") (param $status i32)
    (call $exit (i32.ne (local.get $status) (i32.const 0)))
    (unreachable))

  (func (export "wasi:cli/run@0.2.0#run") (result i32)
    (local $status i32)
    (local.set $status (call $run (i32.const 0)))
    (i32.ne (local.get $status) (i32.const 0)))
)
