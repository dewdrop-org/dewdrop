#include <stdint.h>

typedef uint32_t (__attribute__((ms_abi)) *Worker)(uintptr_t);

extern Worker ddf_worker_address(void);
extern uintptr_t ddf_win_create_thread(uintptr_t, uint64_t, Worker, uintptr_t, uint32_t, uintptr_t);
extern uintptr_t ddf_win_open(uintptr_t);
extern uint32_t check_worker_preservation(Worker, uintptr_t);

uintptr_t __attribute__((ms_abi)) CreateThread(uintptr_t attributes, uint64_t size, Worker worker,
                                              uintptr_t argument, uint32_t flags, uintptr_t tid) {
    if (attributes != 123 || size != UINT64_C(0x1122334455667788) ||
        argument != 41 || flags != 456 || tid != UINT64_C(0x8877665544332211))
        return 0;
    return check_worker_preservation(worker, argument);
}

uintptr_t __attribute__((ms_abi)) CreateFileW(uintptr_t path, uint32_t access, uint32_t share,
                                            uintptr_t attributes, uint32_t disposition,
                                            uint32_t flags, uintptr_t template) {
    return path == UINT64_C(0x1234567890123456) && access == UINT32_C(0x80000000) &&
        share == 1 && attributes == 0 && disposition == 3 && flags == 0x80 && template == 0;
}

int main(void) {
    uintptr_t thread = ddf_win_create_thread(123, UINT64_C(0x1122334455667788), ddf_worker_address(),
                                             41, 456, UINT64_C(0x8877665544332211));
    if (thread != 42)
        return 1;
    return ddf_win_open(UINT64_C(0x1234567890123456)) != 1;
}
