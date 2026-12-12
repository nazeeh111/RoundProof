// Untrusted search. Each eliminated coefficient leaves a single witness.
// check_grid.py rechecks those witnesses without this arithmetic header.
#include "work/arithmetic.hpp"
#include <cstdlib>
#include <string>

struct Candidate {
    unsigned radius = 0, witness = 0;
};

// The grid coefficient has <= 21 significant bits. Its product with x is
// exact in binary64, so the fast value is independent of contraction here.
static Candidate evaluate(unsigned numerator, unsigned bits, bool logcase,
                          unsigned bound, const std::vector<I> &ref) {
    const I a = I(numerator) << (76 - bits);
    const I h = logcase ? -one / 2 : one / 2;
    Candidate c;
    // Visit a dispersed subset first to discard poor coefficients cheaply.
    // A survivor must visit every mantissa.
    for (unsigned j = 0; j < N; ++j) {
        const unsigned i = ((j & 32767) << 8) | (j >> 15);
        const unsigned m = N + i;
        const U z = uint64_t(m) * m;
        const U y = rn(z * mag(step(a, m, h, true)), 53);
        const unsigned k = width(y) - 53;
        const int tail = int((y >> k) & 0x1fffffff);
        const unsigned radius = unsigned(std::abs((tail >> 13) - 32768));
        if (radius <= c.radius) continue;
        const U midpoint = U(std::abs(tail - (1 << 28))) << k;
        const U center_value = mag(ref[i]) * z;
        const U error = (y < center_value ? center_value - y : y - center_value) + 16 * z;
        if (midpoint <= error) {
            c = {radius, 0x38000000 + i};
            if (radius >= bound) break;
        }
    }
    return c;
}

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    const bool logcase = std::string(argv[1]) == "log1pmx";
    require(logcase || std::string(argv[1]) == "expm1mx");
    const unsigned bits = logcase ? 22 : 23;
    const unsigned middle = ((1u << bits) + (logcase ? 1 : 3)) / (logcase ? 3 : 6);
    const unsigned seed = std::stoul(argv[2]);
    require(seed >= middle - 80 && seed <= middle + 80);
    std::vector<I> ref(N);
    for (unsigned i = 0; i < N; ++i) ref[i] = center(N + i, logcase);
    unsigned best = 32769, winner = 0;
    Candidate evidence[161];
    auto attempt = [&](unsigned n) {
        Candidate c = evaluate(n, bits, logcase, best, ref);
        evidence[n - (middle - 80)] = c;
        if (c.radius < best) {
            best = c.radius;
            winner = n;
        }
    };
    attempt(seed);
    for (unsigned n = middle - 80; n <= middle + 80; ++n)
        if (n != seed) attempt(n);
    require(best > 0 && best <= 2047);
    std::cout << winner << ' ' << best << '\n';
    for (auto c : evidence) {
        require(c.radius >= best && c.witness);
        std::cout << std::hex << c.witness << '\n';
    }
}
