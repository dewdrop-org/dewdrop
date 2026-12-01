(module
  (import "wasi:sockets/tcp@0.2.0" "[method]tcp-socket.start-connect"
    (func $connect (param i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32)))
  (import "wasi:sockets/tcp@0.2.0" "[method]tcp-socket.start-bind"
    (func $bind (param i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32 i32)))
  ;; The current standard library uses IPv4. Zero the unused joined fields of
  ;; the flattened IPv6 alternative. The caller owns the return area in memory 0.
  (func (export "start_connect_ipv4")
    (param $socket i32) (param $network i32) (param $port i32) (param $ip i32) (param $out i32)
    (call $connect (local.get $socket) (local.get $network) (i32.const 0) (local.get $port)
      (i32.shr_u (local.get $ip) (i32.const 24))
      (i32.and (i32.shr_u (local.get $ip) (i32.const 16)) (i32.const 255))
      (i32.and (i32.shr_u (local.get $ip) (i32.const 8)) (i32.const 255))
      (i32.and (local.get $ip) (i32.const 255))
      (i32.const 0) (i32.const 0) (i32.const 0) (i32.const 0) (i32.const 0) (i32.const 0)
      (local.get $out)))
  (func (export "start_bind_ipv4")
    (param $socket i32) (param $network i32) (param $port i32) (param $ip i32) (param $out i32)
    (call $bind (local.get $socket) (local.get $network) (i32.const 0) (local.get $port)
      (i32.shr_u (local.get $ip) (i32.const 24))
      (i32.and (i32.shr_u (local.get $ip) (i32.const 16)) (i32.const 255))
      (i32.and (i32.shr_u (local.get $ip) (i32.const 8)) (i32.const 255))
      (i32.and (local.get $ip) (i32.const 255))
      (i32.const 0) (i32.const 0) (i32.const 0) (i32.const 0) (i32.const 0) (i32.const 0)
      (local.get $out))))
