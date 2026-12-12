; Carry lemma for integer nearest-even rounding. For k discarded bits,
; h = 2^(k-1), t = x mod (2h), p = (x div 2h) mod 2.
; Abstracting h to *any* positive integer strengthens this local lemma.
(set-logic QF_LIA)
(declare-const h Int)
(declare-const t Int)
(declare-const p Int)
(declare-const x Int)
(assert (and (<= 1 h) (<= h 633825300114114700748351602688))) ; 2^99
(assert (and (<= 0 t) (< t (* 2 h))))
(assert (or (= p 0) (= p 1)))
(assert (and (<= 0 x) (< x 21267647932558653966460912964485513216))) ; 2^124
(define-fun bias () Int (+ (- h 1) p))
(define-fun biased-tail () Int (+ t bias))
(define-fun spec () Bool (or (> t h) (and (= t h) (= p 1))))
(push)
; At most one carry, exactly on a round up. Adding the bias cannot overflow.
(assert (or (>= biased-tail (* 4 h))
            (xor (>= biased-tail (* 2 h)) spec)
            (>= (+ x bias) 340282366920938463463374607431768211456)))
(check-sat)
(pop)
; Negative control. Ignoring parity breaks ties.
(assert (xor (>= (+ t (- h 1)) (* 2 h)) spec))
(check-sat)
