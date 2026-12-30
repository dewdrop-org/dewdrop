#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    const unsigned char *s;
    size_t pos;
    size_t len;
} Parser;

static void skip_ws(Parser *p) {
    while (p->pos < p->len) {
        unsigned char c = p->s[p->pos];
        if (c == ' ' || c == '\t' || c == '\n' || c == '\r') p->pos++;
        else break;
    }
}

static int parse_value(Parser *p, int depth);

static int parse_string(Parser *p) {
    if (p->pos >= p->len || p->s[p->pos] != '"') return 0;
    p->pos++;
    while (p->pos < p->len) {
        unsigned char c = p->s[p->pos++];
        if (c == '"') return 1;
        if (c < 0x20) return 0;
        if (c == '\\') {
            if (p->pos >= p->len) return 0;
            unsigned char e = p->s[p->pos++];
            if (e == '"' || e == '\\' || e == '/' || e == 'b' || e == 'f' || e == 'n' || e == 'r' || e == 't') continue;
            if (e == 'u') {
                if (p->pos + 4 > p->len) return 0;
                for (int k = 0; k < 4; k++) {
                    unsigned char h = p->s[p->pos++];
                    int ok = (h >= '0' && h <= '9') || (h >= 'a' && h <= 'f') || (h >= 'A' && h <= 'F');
                    if (!ok) return 0;
                }
                continue;
            }
            return 0;
        }
    }
    return 0;
}

static int parse_number(Parser *p) {
    if (p->pos < p->len && p->s[p->pos] == '-') p->pos++;
    if (p->pos >= p->len) return 0;
    if (p->s[p->pos] == '0') {
        p->pos++;
    } else if (p->s[p->pos] >= '1' && p->s[p->pos] <= '9') {
        while (p->pos < p->len && p->s[p->pos] >= '0' && p->s[p->pos] <= '9') p->pos++;
    } else {
        return 0;
    }
    if (p->pos < p->len && p->s[p->pos] == '.') {
        p->pos++;
        if (p->pos >= p->len || p->s[p->pos] < '0' || p->s[p->pos] > '9') return 0;
        while (p->pos < p->len && p->s[p->pos] >= '0' && p->s[p->pos] <= '9') p->pos++;
    }
    if (p->pos < p->len && (p->s[p->pos] == 'e' || p->s[p->pos] == 'E')) {
        p->pos++;
        if (p->pos < p->len && (p->s[p->pos] == '+' || p->s[p->pos] == '-')) p->pos++;
        if (p->pos >= p->len || p->s[p->pos] < '0' || p->s[p->pos] > '9') return 0;
        while (p->pos < p->len && p->s[p->pos] >= '0' && p->s[p->pos] <= '9') p->pos++;
    }
    return 1;
}

static int parse_value(Parser *p, int depth) {
    if (depth > 128) return 0;
    skip_ws(p);
    if (p->pos >= p->len) return 0;
    unsigned char c = p->s[p->pos];
    if (c == '"') return parse_string(p);
    if (c == '{') {
        p->pos++;
        skip_ws(p);
        if (p->pos < p->len && p->s[p->pos] == '}') { p->pos++; return 1; }
        for (;;) {
            skip_ws(p);
            if (!parse_string(p)) return 0;
            skip_ws(p);
            if (p->pos >= p->len || p->s[p->pos] != ':') return 0;
            p->pos++;
            if (!parse_value(p, depth + 1)) return 0;
            skip_ws(p);
            if (p->pos >= p->len) return 0;
            if (p->s[p->pos] == '}') { p->pos++; return 1; }
            if (p->s[p->pos] != ',') return 0;
            p->pos++;
        }
    }
    if (c == '[') {
        p->pos++;
        skip_ws(p);
        if (p->pos < p->len && p->s[p->pos] == ']') { p->pos++; return 1; }
        for (;;) {
            if (!parse_value(p, depth + 1)) return 0;
            skip_ws(p);
            if (p->pos >= p->len) return 0;
            if (p->s[p->pos] == ']') { p->pos++; return 1; }
            if (p->s[p->pos] != ',') return 0;
            p->pos++;
        }
    }
    if (c == 't') {
        if (p->pos + 4 <= p->len && p->s[p->pos+1]=='r' && p->s[p->pos+2]=='u' && p->s[p->pos+3]=='e') { p->pos += 4; return 1; }
        return 0;
    }
    if (c == 'f') {
        if (p->pos + 5 <= p->len && p->s[p->pos+1]=='a' && p->s[p->pos+2]=='l' && p->s[p->pos+3]=='s' && p->s[p->pos+4]=='e') { p->pos += 5; return 1; }
        return 0;
    }
    if (c == 'n') {
        if (p->pos + 4 <= p->len && p->s[p->pos+1]=='u' && p->s[p->pos+2]=='l' && p->s[p->pos+3]=='l') { p->pos += 4; return 1; }
        return 0;
    }
    return parse_number(p);
}

int main(void) {
    FILE *f = fopen("payload.json", "rb");
    if (!f) return 1;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    if (sz < 0) { fclose(f); return 1; }
    fseek(f, 0, SEEK_SET);
    unsigned char *buf = (unsigned char *)malloc((size_t)sz);
    if (!buf) { fclose(f); return 1; }
    if (fread(buf, 1, (size_t)sz, f) != (size_t)sz) { free(buf); fclose(f); return 1; }
    fclose(f);

    Parser p = { buf, 0, (size_t)sz };
    skip_ws(&p);
    if (p.pos >= p.len || p.s[p.pos] != '[') { free(buf); return 2; }
    p.pos++;
    skip_ws(&p);
    size_t count = 0;
    if (p.pos < p.len && p.s[p.pos] == ']') {
        p.pos++;
    } else {
        for (;;) {
            if (!parse_value(&p, 1)) { free(buf); return 2; }
            count++;
            skip_ws(&p);
            if (p.pos >= p.len) { free(buf); return 2; }
            if (p.s[p.pos] == ']') { p.pos++; break; }
            if (p.s[p.pos] != ',') { free(buf); return 2; }
            p.pos++;
        }
    }
    skip_ws(&p);
    if (p.pos != p.len) { free(buf); return 2; }
    free(buf);
    printf("%zu\n", count);
    return 0;
}
