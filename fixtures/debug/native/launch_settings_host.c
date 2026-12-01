#include <stddef.h>
#include <stdint.h>

#if defined(__x86_64__)
#define DEW_ABI __attribute__((sysv_abi))
#else
#define DEW_ABI
#endif

extern DEW_ABI uint32_t ddf_win_environment(const char *name, char *value, uint32_t capacity);
extern DEW_ABI uintptr_t ddf_win_open(const wchar_t *name);
extern DEW_ABI uintptr_t ddf_win_standard(uint32_t which);
extern DEW_ABI uint32_t ddf_win_read(uintptr_t handle, void *buffer, uint32_t length,
                                    uint32_t *received, void *overlapped);
extern DEW_ABI uint32_t ddf_win_close(uintptr_t handle);

static int first_byte(uintptr_t handle, char expected) {
    uint32_t received = 0;
    char value = 0;
    return ddf_win_read(handle, &value, 1, &received, 0) && received == 1 && value == expected;
}

DEW_ABI uint32_t dh_launch_options(void) {
    char value[4];
    if (ddf_win_environment("DEW_DEBUG_UPDATE", value, sizeof(value)) != 1 || value[0] != 'y')
        return 1;
    if (ddf_win_environment("DEW_DEBUG_REMOVE", value, sizeof(value)) != 0)
        return 2;
    if (ddf_win_environment("DEW_DEBUG_ADD", value, sizeof(value)) != 1 || value[0] != 'a')
        return 3;

    uintptr_t file = ddf_win_open(L"working directory.txt");
    if (file == UINTPTR_MAX)
        return 4;
    int marker = first_byte(file, 'c');
    ddf_win_close(file);
    if (!marker)
        return 5;

    return first_byte(ddf_win_standard((uint32_t)-10), 'i') ? 42 : 6;
}
