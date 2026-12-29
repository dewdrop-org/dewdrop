-- 6-Language `#repr(rust)` Compile-Time Interop — Lean 4 Side
-- Declares `@[repr(rust)] structure SharedPacket` and exports a verified Lean helper.

@[repr(rust)]
structure LeanRustPacket where
  tag : UInt8
  val : Int64
  small : UInt16
  flags : UInt8

def lean_combine_with_rust (a : Int64) (b : Int64) : Int64 :=
  a + b + 7
