# A lower bound on the RP1 guard radius

This optional companion to [RP1](FORMAT.md) certifies a design choice. It
does not extend the RP1 checker, input domain, opcode list or proof schema.
RP1 alone certifies the return value.

For each external target let `q = 22` for log and `q = 23` for exp. The
candidate cubic coefficient is `n / 2^q`. Take 161 consecutive integers
centred at the nearest integer to `2^q / 3` or `2^q / 6`, respectively.
All coefficients have at most 21 significant bits. Multiplication by
any input is exact in binary64, so the fast path has the same arithmetic
with or without contraction.

Each `proofs/tight/TARGET.grid` is ASCII with LF line endings. The first
line gives the selected numerator and radius as two unsigned decimal
integers separated by one space. The next 161 lines each contain an
eight-digit lowercase hexadecimal binary32 input, one per numerator
in increasing order. Each is a witness that the candidate encounters an
RP1 risk at a guard distance at least as large as the selected radius.

`check_grid.py` checks this lower bound with unbounded integers. For the
upper bound it requires both matching RP1 proofs, checked over all inputs,
and verifies the selected coefficient and radius in each decoded graph.
Together these show that **no smaller symmetric radius on this grid can
satisfy the RP1 risk rule**. They say nothing about arbitrary coefficients,
different guard mechanisms, minimum execution time, or fewest fallbacks
across candidates with different fast values.
