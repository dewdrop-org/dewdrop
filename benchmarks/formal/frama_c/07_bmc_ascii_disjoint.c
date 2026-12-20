#include <stdbool.h>
#include <stdint.h>

/*@ requires ch <= 255;
    assigns \nothing;
    ensures \result == 1;
*/
int ascii_digit_letter_disjoint(uint32_t ch) {
    bool is_digit = (ch >= 48u && ch <= 57u);
    bool is_letter = ((ch >= 65u && ch <= 90u) || (ch >= 97u && ch <= 122u));
    return !(is_digit && is_letter) ? 1 : 0;
}
