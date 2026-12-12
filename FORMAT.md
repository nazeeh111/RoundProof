# RoundProof RP1 • frozen interface

The verifier takes an external target, raw little-endian AArch64 bytes starting
at the actual entry PC, and a certificate. The only accepted certificate is the
ASCII serialization of the regenerated object (sorted keys, decimal integers,
compact JSON, one LF). No extensibility, embedded code, pointers or cache imports.

* format RP1, abi A64-LE-RN. Scalar float in s0 and out s0, AAPCS64
  caller-clobbered scratch only, RN ties even, FPCR zero, traps disabled.
* target log1pmx = log(1+x)-x or expm1mx = exp(x)-1-x. External name must match.
* lo 38000000 inclusive, end 38800000 exclusive, binary32 encodings in hex.
* sha256 lowercase, over the entire instruction extent ending with RET x30.
* graph [logcase, flags, radius, a, b, d, e]. Constants are unsigned binary64
  encodings. Use h=-1/2 for logcase=1, +1/2 otherwise. For x widened from input,
  z=x*x, y=z*(h+x*a), slow=z*(h+x*(b+x*(d+x*e))). All operations binary64.
  The flags bits 0..3 select fused multiply-add for fast, innermost slow,
  middle slow and outer slow respectively. Z products remain separate.
  Use slow iff unsigned bits 13..28 inclusive of y are within radius of
  32768 inclusive. Narrow exactly once to binary32. Radius in [0,2047].
  Only the whitelist in check.py is supported including a direct HI branch
  to shared conversion and return. No literal memory, calls or other edges.
* blocks in increasing order, 32 implicit consecutive ranges of 262144 inputs.
  Each [slow count, incorrect unguarded count, risk count, max error ceiling,
  min fast clearance floor]. Error is the furthest distance from y to either
  endpoint of the Q76 factor interval multiplied by z. Clearance subtracts
  this error from distance to the binary32 midpoint in the current binade.
  Risk means nonpositive clearance, even if unguarded rounding happens to work.
  Last two fields use binary64 ulps of y. Sentinel for empty fast set is 2^64-1.
  Q76 center starts at h and accumulates magnitudes from k=3 to 7, each
  truncated from the previous magnitude times x times (k-1)/k for log or
  x/k for exp, alternating (+ at k=3) for log. Enlarge by 16 units each way.
  Both endpoints must have the same nearest binary32 and each decoded return
  must give it. Every risk must take the slow branch.

Replay is exhaustive. A process may reuse its own verified blocks for an
identical graph and its own centers for the same target, always decoding raw
bytes anew. No compiler identity or producer assertions have proof authority.
