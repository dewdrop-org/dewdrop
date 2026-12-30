#pragma STDC FP_CONTRACT OFF
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>

int main(void) {
    uint64_t total = 0;
    for (int y = 0; y < 2000; y++) {
        double ci = (double)y * 0.001 - 1.0;
        for (int x = 0; x < 2000; x++) {
            double cr = (double)x * 0.001 - 1.5;
            double zr = 0.0;
            double zi = 0.0;
            int it = 0;
            while (it < 200) {
                double a = zr * zr;
                double b = zi * zi;
                if (a + b > 4.0) break;
                double t = zr * zi;
                zi = t + t + ci;
                zr = a - b + cr;
                it++;
            }
            total += (uint64_t)it;
        }
    }
    printf("%" PRIu64 "\n", total);
    return 0;
}
