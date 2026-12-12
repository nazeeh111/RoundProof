// Compare trusted local builds at the exact address called. No arbitrary images.
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef float (*kernel)(float);
int main(int argc, char **argv) {
    if (argc != 4 || (strcmp(argv[1], "log1pmx") && strcmp(argv[1], "expm1mx")))
        return 2;
    void *h = dlopen(argv[2], RTLD_NOW | RTLD_LOCAL);
    if (!h) return 3;
    char symbol[64], stream[64];
    snprintf(symbol, sizeof symbol, "rp_%s", argv[1]);
    snprintf(stream, sizeof stream, "work/%s.oracle", argv[1]);
    kernel f = (kernel)dlsym(h, symbol);
    FILE *body = fopen(argv[3], "rb"), *ref = fopen(stream, "rb");
    if (!body || !ref || !f) return 4;
    unsigned char bytes[193];
    size_t size = fread(bytes, 1, sizeof bytes, body);
    if (!feof(body) || size < 100 || size > 192 || memcmp((const void *)f, bytes, size))
        return 5;
    uint64_t fpcr;
    __asm__ volatile("mrs %0, fpcr":"=r"(fpcr));
    if (fpcr) return 6;
    uint32_t expected[4096];
    unsigned count = 0;
    for (uint32_t i = 0x38000000; i < 0x38800000; i += 4096) {
        if (fread(expected, sizeof *expected, 4096, ref) != 4096) return 7;
        for (uint32_t j = 0; j < 4096; ++j) {
            uint32_t bits = i + j;
            float x;
            memcpy(&x, &bits, 4);
            float y = f(x);
            if (memcmp(&y, expected + j, 4)) {
                fprintf(stderr, "Mismatch at %08x\n", bits);
                return 8;
            }
            count++;
        }
    }
    if (fgetc(ref) != EOF || ferror(ref)) return 9;
    printf("%u\n", count);
    return 0;
}
