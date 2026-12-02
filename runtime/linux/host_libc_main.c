/* Host-libc C entry point for Linux binaries linked with --libc or --host-tls.
 * Hands command-line arguments to Dew's checked runtime (dd_main) after CRT
 * startup, TLS setup, and static constructors have run. */

#include <stdint.h>

extern uint32_t dd_main(uint64_t argc, char **argv);
#ifdef DEW_DEBUG_INSPECT
extern void dd_debug_root_enter(uintptr_t stack_boundary);
#endif

int main(int argc, char **argv) {
#ifdef DEW_DEBUG_INSPECT
    dd_debug_root_enter((uintptr_t)__builtin_frame_address(0));
#endif
    return (int)dd_main((uint64_t)argc, argv);
}
