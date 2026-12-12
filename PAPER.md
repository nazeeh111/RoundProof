# RoundProof · Checking final AArch64 code for two cancellation residuals

Technical report · 11 December 2026 · RP1

## Result and scope

We obtained the correctly rounded binary32 return value of log(1+x)−x and
exp(x)−1−x at every binary32 x in [2⁻¹⁵, 2⁻¹⁴) under round-to-nearest,
ties-to-even. We checked two instruction sequences for each function. A small
decoder reconstructs the arithmetic and branch from the loaded code. An
integer program proves each return by finite enumeration and rigorous
series bounds. A separate directed MPFR run confirmed every native result.
The checker itself has no machine-checked soundness proof.

This is a residual for a caller that already knows the range. It excludes
negative arguments, ±0, subnormals, other normal numbers including the
upper endpoint, infinities, NaNs, all other rounding modes, exception
behavior and errno. Calling the generated C directly does **no** range
validation. The caller must supply identical binary32 bits in s0, FPCR zero
throughout, untrapped scalar arithmetic and a valid return address. Only the
returned low 32 bits of v0 are claimed. No fast-math, LTO or dispatch wrapper
inherits a proof automatically.

## Audit and choice of problem

[CORE-MATH](https://core-math.gitlabpages.inria.fr/) lists binary32 log1p
and expm1, including glibc integrations. Its [check procedure](https://github.com/lntue/core-math/blob/e0a3599597503f2af90311c82e2ca92dc06c789a/README.md)
includes exhaustive single-argument testing. Returning a rounded log1p and
then subtracting x loses information already discarded by the first return.
At x = 2⁻¹⁵ the leading residual is of order 2⁻³¹. A binary32 rounding error
on a value near x can span thousands of residual ulps.

[The RLIBM Project](https://github.com/rutgers-apl/The-RLIBM-Project)
uses rounding intervals and higher-precision round-to-odd targets.
[RLibm-MultiRound](https://arxiv.org/abs/2504.07409) addresses dependence
on the ambient mode through rounding-invariant outputs or input bounds.
Here we fix the mode and decide if a short polynomial can be used on the
current point. We found no directly comparable residual entry in those
catalogues. No RLibm speed is imputed.

The practical motivation is incomplete gamma and Poisson calculations.
[Mächler's account](https://cran.r-project.org/web/packages/DPQ/vignettes/log1pmx-etc.pdf)
and the [R implementation](https://github.com/wch/r-source/blob/trunk/src/nmath/pgamma.c)
already address cancellation. The unresolved question in this audit was how
to check correct rounding of a fast binary32 residual after compilation with
reusable evidence for the code actually called. We make no global priority
claim. One binade fixes the exponent, includes a change of output spacing
and permits all 2²³ cases to be replayed cheaply.

| Method | Evidence or guarantee | Relation to this work |
|---|---|---|
| [Gappa](https://arxiv.org/abs/0801.0523) | Interval propagation and proof generation for formal checking | Can bound a modeled expression. Mapping that expression to final bytes is an additional obligation. |
| [FloVer](https://cakeml.org/fmcad18.pdf) | Verified certificate validators for roundoff and range analysis, with a CakeML route | A stronger foundation for the checker. A global roundoff bound by itself leaves midpoint cases. |
| [FloatLib](https://github.com/lean-dojo/FloatLib) | Lean floating-point semantics and verified arithmetic | Broader formal foundation. RP1 pays for a much smaller, manually trusted decoder and verifier. |
| [s2n-bignum](https://github.com/awslabs/s2n-bignum) | HOL Light proofs of machine-code arithmetic | A precedent for verification at the ISA level. RP1 models a narrow floating-point grammar directly. |
| [MPFR](https://www.mpfr.org/mpfr-2.4.2/mpfr.html) | Directed evaluation of elementary functions | Measured independent exhaustive enclosure baseline below. |

These are differences in what gets checked. We did not time Gappa, FloVer,
FloatLib or HOL Light on this task and do not assert a speedup over them.

## Search, guard and fallback

Write z = x², h = −1/2 or +1/2, and let b,d,e be the binary64 Taylor
coefficients of orders 3,4,5. The log coefficients are 1/3, −1/4, 1/5.
The exp coefficients are 1/6, 1/24, 1/120. Compute y = z(h+ax) and
conditionally replace it by z(h+x(b+x(d+xe))). The fallback adds terms at
the same binary64 precision. The product z is exact because x has 24 bits.
Four multiply-add sites independently admit fused or split rounding. The
final product by z is separate. Narrow only once on return.

The generator searches 161 dyadic values of a near b, spaced 2⁻²² for log
and 2⁻²³ for exp. It minimizes the largest sampled deviation from the
quintic in local binary64 ulps over 4,097 points. The chosen constants,
0x1.5552p−2 and 0x1.55568p−3, fit two move-wide instructions. Add 0.5%
and two guard bins to the estimated radius, rounding upward. This is a
cost heuristic. Failure to establish even one required inequality rejects
the whole candidate. There is no optimality theorem.

A normal binary64 magnitude has 29 bits below the binary32 significand.
A midpoint appears at residue 2²⁸ modulo 2²⁹. The branch keeps bits 13–28
and takes the fallback if their unsigned distance from 32768 is at most r.
For each x, let E be the maximum distance from y to the two rigorous reference
endpoints. Count a risk when E reaches the midpoint within this binade.
The checker rejects an unguarded risk and also checks the actual result
against **both** endpoints for every x, even across a power of two. The
latter test covers asymmetric spacing at binade edges. Clearance statistics
refer only to the within-binade test.

| Exhaustive count per build | log1pmx | expm1mx |
|---|---:|---:|
| Radius r | 346 | 45 |
| Errors if selected cubic always returned | 18,603 | 3,252 |
| Risks | 36,985 | 6,503 |
| Fallback evaluations | 89,425 (1.0660%) | 11,785 (0.1405%) |
| Errors after fallback | 0 | 0 |
| Maximum E, rounded up in binary64 ulps | 2,796,349 | 349,521 |
| Minimum fast clearance, rounded down in binary64 ulps | 49,869 | 25,372 |

For example, log input 0x380005a4 hits bin 32785. The cubic rounds to
0xb0000a9e. The slow result and the independent reference are 0xb0000a9d.

For comparison, make compare uses the same integer semantics on a fused
Taylor cubic with a=b. It counts 116,892 and 19,581 uncorrected errors.
Using the maximum error divided by 8192 and rounded up as a uniform
radius takes 525,142 and 88,239 slow paths. The log radius 2048 is outside
RP1's encoding limit, so this is an arithmetic comparison. The always-on
quintic also passed all numerical cases. Its separately compiled benchmark
has no RP1 machine certificate.

## Why the arithmetic check works

For input index i = 0,…,2²³−1 set m = 2²³+i. Then x = m·2⁻³⁸.
The checker represents the factor after removing x² in units of 2⁻⁷⁶.
Starting with magnitude 1/2, multiply by x(k−1)/k for log or x/k for exp,
truncating downward for k=3,…,7. Sum with the Taylor signs. Each recurrence
contracts by less than 2⁻¹⁴, so five truncations contribute at most
5/(1−2⁻¹⁴) units. The alternating log remainder after division by x² is
at most x⁶/8, below 2⁻¹¹ units. The positive exp tail is bounded by
x⁶/(8!·(1−x)), smaller still. Thus ±16 units strictly encloses either
factor. Signs are fixed. Multiplying the magnitude endpoints by m² gives
exact integers in units of 2⁻¹⁵².

Decoded coefficients are restricted near the relevant Taylor values.
All factors and products here are normal. In each Horner step the exact
product has scale 2⁻¹¹⁴. Split evaluation rounds this product to 53 bits
before aligning and adding the constant. Fused evaluation rounds only the
sum. Every factor after addition is exactly representable on the 2⁻⁷⁶
grid, which replay tests. For p significant bits and k positive discarded
bits, add 2^(k−1)−1 plus the retained low bit, then clear k bits. This
implements nearest-even, including carry. The square times the last factor
gets 53 bits and then 24. The largest scale-152 magnitudes are below 2¹²⁴,
and aligned sums and recurrence numerators fit signed 128 bits.
All magnitude comparisons are exact. Equal rounding of the reference
endpoints implies equal rounding throughout by monotonicity.

## Identity and trust boundary

build.py generates C with inline constant materialization, invokes the
compiler and linker, loads a trusted local single-entry dylib and reads the
actual symbol bytes. The section size supplies the candidate extent.
livecheck.py checks them again against the independent target and archived
proof. bench.c compares the same loaded address it calls with the certified
byte string and checks FPCR. The offline checker never loads code.

check.py decodes little-endian words, symbolically tracks scalar registers,
checks the unsigned guard sequence, follows the single B.HI to the shared
FCVT and RET, and reconstructs both dataflow expressions. It recognizes
move-wide constants, FMOV, FCVT, FMUL, FADD, FMADD, the specified integer
extract/add/compare sequence and fixed exit. See [Arm's A64 overview](https://developer.arm.com/-/media/Files/pdf/graphics-and-multimedia/ARMv8_InstructionSetOverview.pdf).
The format forbids calls, literal pools, loads, stores and other control
flow. No relocations are needed in these bodies. Substitution of unsupported
bytes fails even with the digest updated.

We trust the series derivation, checker source, its Python and C++ runtimes,
compiler and operating environment, A64 encoding interpretation, CPU
semantics, caller ABI and FP state. For in-use claims we also trust the
loader, symbol selection, address readback, integrity between check and
call, and the benchmark harness. The kernel generator, C frontend,
optimizer, assembler and linker need not preserve the intended arithmetic
for an accepted body. Their **other** effects, including library initializers,
dispatch, prologues outside the checked range or replacement after load, are
outside the theorem. This is not a whole-program equivalence proof. The
hash commits to bytes but gives no provenance or signature. MPFR and the
legacy ABI declarations are trusted only for the independent experiment.

## Regeneration, rejection and transfer

RP1 was frozen after log and before exp, with both target meanings specified.
make freeze verifies the archived first implementation and first artifacts.
Independent review found a mutable Python return alias to the session cache.
The current verifier copies the rows and tests both mutation rejection and
subsequent original acceptance. No schema or numerical change was required.

Each session recomputes the graph from bytes. An equal graph reuses all
32 numerical blocks after the first successful replay. A different graph,
including any contraction bit change, reruns all 8,388,608 execution
obligations and reuses only the same target's 8,388,608 reference centers.
A different target starts cold. No external cache is accepted. The compact
certificates are deterministic replay records, so a cold verifier performs
the full numerical work. They are not succinct proofs.

| Median seconds, five local trials | log | exp |
|---|---:|---:|
| Full source search, build, readback and fresh split proof | 0.61149 | 0.60474 |
| Cold fused verification | 0.47314 | 0.43883 |
| Split verification after fused | 0.36081 | 0.35655 |
| Same split graph again | 0.000093 | 0.000096 |

Verification timers start after process launch and include decoding and
certificate comparison. Full regeneration includes launch and shutdown.
The measurements mix different contraction patterns and show workflow
costs. They do not isolate the cost of each cached center.

Apple Clang 21.0.0 with -O3 and contraction fast or off gave 140 or 156
bytes respectively, including all constants and the fallback. LLVM 22.1.0
via llvmlite emitted identical bodies from the same Apple frontend IR after
removal of the Darwin stack-probe attribute. Both use Apple's assembler
and linker. Generic Arm scheduling moved MOVN before the supported guard.
That target and the Linux AArch64 ELF text were rejected. Linux was
cross-compiled only. Unoptimized code and cold outlining also failed.
The comparison covers two backend versions and one frontend. It establishes
no other architecture or OS support.

The adversarial suite runs 17 negative tests per function. They include
missing coverage, mode, domain, duplicate keys, stale contraction certificates,
register aliasing, wrong exit, branch, call, load and FMSUB. A zero guard
and a corrupted slow coefficient have fresh hashes and decoded graphs.
Both fail numerical replay itself.

## Independent experiment and performance

For each x, oracle.c evaluated log1p or expm1 at 160 bits with MPFR 2.4.2
in both directed modes, then subtracted exact x in the same direction.
Directed binary64 conversion preserves enclosure. Both enclosing numbers
narrowed to identical nearest-even binary32 values for every input.
Four workers took 112.56 s for log and 30.37 s for exp, including oracle
build, file assembly and hashing. Repeated oracle streams matched SHA-256.
Each loaded build was compared bitwise over the entire domain, totaling
33,554,432 kernel comparisons. No claim depends on agreement by sampling.

Darwin 27.2 arm64, Apple Silicon, Clang 21, -O3. The table gives the
first run's medians of seven trials, 32 × 65,536 indirect calls each.
Independent inputs use a deterministic permutation prefix. In the chain,
the previous output bits and loop index select the next in-range input.
Both columns include dispatch and harness cost. Chain time is end-to-end
dependency latency, with no overhead subtraction. Errors are exhaustive.

| Method | log ns independent / chain | log errors | exp ns independent / chain | exp errors |
|---|---:|---:|---:|---:|
| Identity control | 1.412 / 6.540 | — | 1.289 / 6.547 | — |
| RP fused | 1.889 / 12.619 | 0 | 1.962 / 13.567 | 0 |
| RP split | 1.924 / 13.103 | 0 | 2.135 / 14.147 | 0 |
| Always fused quintic | 1.723 / 14.894 | 0 | 2.357 / 16.232 | 0 |
| Apple binary32 then subtract | 4.212 / 25.318 | 8,388,399 | 5.471 / 16.323 | 8,388,399 |
| Apple binary64 then subtract | 6.348 / 31.707 | 353 | 6.468 / 44.681 | 349 |
| CORE binary32 then subtract | 6.403 / 21.657 | 8,388,399 | 6.017 / 25.957 | 8,388,399 |
| R-style atanh series | 4.505 / 32.248 | 0 | — | — |

The CORE rows use the [pinned mirror](https://github.com/lntue/core-math/tree/e0a3599597503f2af90311c82e2ca92dc06c789a)
with contraction off. The errors belong to the residual compositions.
The final row reimplements the small-argument expansion with r=x/(2+x)
through r⁹, without timing R itself.

The fused kernels delivered about 529 and 510 million independent calls/s
in that run. A repeat gave 2.821 and 2.268 ns per independent call and
15.502 and 14.889 ns per chain call, with the same error counts. Frequency,
core placement and system load were uncontrolled. The log quintic won
independent throughput in both runs. Both guarded fused kernels had lower
chain times than their quintics. The evidence favors measuring the caller's
actual mix before deploying a branch. There is no universal speedup claim.

## Limits

The chosen domain, instruction grammar and proof cost are intentionally
small. A general library still needs dispatch and treatment of every other
input and mode. A new target needs a mathematical enclosure and external
validation. Exhaustive replay scales with the number of encodings. Formalizing
the decoder and checker would reduce the largest remaining source of
logical risk. The accompanying patch is a local proposal with no confirmed
upstream acceptance.
