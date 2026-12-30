#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char B64_ENC[65] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

int main(void) {
    const size_t total = 33554432;
    uint8_t *raw = (uint8_t *)calloc(total, 1);
    size_t enc_len = ((total + 2) / 3) * 4;
    uint8_t *enc = (uint8_t *)malloc(enc_len);
    uint8_t *dec = (uint8_t *)malloc(total);
    if (!raw || !enc || !dec) return 1;
    for (size_t p = 0; p < total; p += 4096) raw[p] = 5;

    size_t j = 0;
    size_t i = 0;
    for (; i + 3 <= total; i += 3) {
        uint32_t v = ((uint32_t)raw[i] << 16) | ((uint32_t)raw[i + 1] << 8) | raw[i + 2];
        enc[j++] = (uint8_t)B64_ENC[(v >> 18) & 63];
        enc[j++] = (uint8_t)B64_ENC[(v >> 12) & 63];
        enc[j++] = (uint8_t)B64_ENC[(v >> 6) & 63];
        enc[j++] = (uint8_t)B64_ENC[v & 63];
    }
    if (i < total) {
        uint32_t a = raw[i];
        uint32_t b = (i + 1 < total) ? raw[i + 1] : 0;
        enc[j++] = (uint8_t)B64_ENC[(a >> 2) & 63];
        enc[j++] = (uint8_t)B64_ENC[((a & 3) << 4) | (b >> 4)];
        enc[j++] = (i + 1 < total) ? (uint8_t)B64_ENC[(b & 15) << 2] : '=';
        enc[j++] = '=';
    }

    uint8_t dt[256];
    memset(dt, 64, sizeof(dt));
    for (int k = 0; k < 64; k++) dt[(uint8_t)B64_ENC[k]] = (uint8_t)k;
    size_t out_n = 0;
    size_t limit = j;
    size_t pad = 0;
    if (limit >= 1 && enc[limit - 1] == '=') pad++;
    if (limit >= 2 && enc[limit - 2] == '=') pad++;
    size_t main_end = pad ? (limit - 4) : limit;
    for (size_t k = 0; k < main_end; k += 4) {
        uint32_t v = ((uint32_t)dt[enc[k]] << 18) | ((uint32_t)dt[enc[k + 1]] << 12) |
                     ((uint32_t)dt[enc[k + 2]] << 6) | dt[enc[k + 3]];
        dec[out_n++] = (uint8_t)(v >> 16);
        dec[out_n++] = (uint8_t)(v >> 8);
        dec[out_n++] = (uint8_t)v;
    }
    if (pad) {
        uint32_t a = dt[enc[main_end]];
        uint32_t b = dt[enc[main_end + 1]];
        dec[out_n++] = (uint8_t)((a << 2) | (b >> 4));
        if (pad == 1) {
            uint32_t c = dt[enc[main_end + 2]];
            dec[out_n++] = (uint8_t)((b << 4) | (c >> 2));
        }
    }

    uint64_t checksum = out_n;
    for (size_t p = 0; p < total; p += 4096) checksum += dec[p];
    free(dec); free(enc); free(raw);
    printf("%" PRIu64 "\n", checksum);
    return 0;
}
