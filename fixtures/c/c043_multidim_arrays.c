#include <assert.h>
static int sum_2d(int (*rows)[4], int n) {
    int s = 0;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < 4; j++)
            s += rows[i][j];
    return s;
}
int main(void) {
    int m[3][4] = {
        {1, 2, 3, 4},
        {5, 6, 7, 8},
        {9, 10, 11, 12}
    };
    assert(sum_2d(m, 3) == 78);
    int cube[2][2][2] = {{{1, 2}, {3, 4}}, {{5, 6}, {7, 8}}};
    assert(cube[1][0][1] == 6);
    assert(cube[1][1][1] == 8);
    return 0;
}
