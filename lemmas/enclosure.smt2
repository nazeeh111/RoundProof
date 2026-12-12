; Linear consequences of five truncations. Units are 2^-76 in the factor.
; Hypotheses: each exact recurrence multiplier is in [0, 2^-14],
; each downward truncation loses at most one unit, and the analytic tail
; is bounded by 2^-11 units. The series identities remain external.
(set-logic QF_LRA)
(declare-const a Real)
(declare-const b Real)
(declare-const c Real)
(declare-const d Real)
(declare-const e Real)
(declare-const tail Real)
(assert (and (<= 0 a) (<= a 1)))
(assert (and (<= 0 b) (<= b (+ 1 (/ a 16384)))))
(assert (and (<= 0 c) (<= c (+ 1 (/ b 16384)))))
(assert (and (<= 0 d) (<= d (+ 1 (/ c 16384)))))
(assert (and (<= 0 e) (<= e (+ 1 (/ d 16384)))))
(assert (and (<= 0 tail) (<= tail (/ 1 2048))))
(define-fun total () Real (+ a b c d e tail))
(push)
(assert (>= total 16))
(check-sat)
(pop)
; Negative control. The same premises cannot justify four units.
(assert (>= total 4))
(check-sat)
