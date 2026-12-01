# Checked runtime storage layout

The runtime keeps an independent zero-initialized context for each active
execution. These little-endian offsets belong to the trusted runtime and are
independent of the checked Dew aggregate layout.

| Context offset | Contents |
| --- | --- |
| 0, 4, 8, 12 | U32 scratch top, arena top, recursion depth, and callback depth |
| 16, 20, 24 | U32 code flags, U32 code generation, and U64 code address |
| 32, 40 | U64 staged output address and U32 bytes written |
| 48, 56 | U64 command thread key and U32 Wasm command entry flag |
| 64 | 32 one-byte callback permits |
| 96 | Per-activation clock result storage |
| 128 | Eight 32-byte roots |
| 512 | 80 scratch slots, each 32 bytes |
| 3072 | 256 arena slots, each 32 bytes |
| 11264 | 64 scratch buffers of 256 U32 words each |
| 76800 | 16 scratch buffers of eight U32 words each |
| 77312 | 256 arena buffers of 256 U32 words each |

A slot stores its U32 word length at offset 0, generation at 4, flags at 8,
inline word capacity at 12, zero-extended storage address at 16, and
allocated extent in bytes at 24. Flag bit 0 allows growth. Bit 1 records that
a generation has been observed. A root stores its U64 address at offset 0
and U32 count, stride, capacity, committed bytes, and reserved bytes at
offsets 8, 12, 16, 20, and 24.

The owner context ends at byte 339456. Linux places its two reusable scratch
addresses and a count directly after that context. Wasm addresses stored in
this layout refer to the runtime memory. Application roots use the linked
root dispatch.

`messages.txt` is indexed by the diagnostic numbers in checked Dew.
Each fixed-width diagnostic record contains the prefixed, newline-terminated
message followed by zero padding.
