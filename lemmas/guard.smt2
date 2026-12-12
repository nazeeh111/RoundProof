; Both authorized A64 guard idioms for any binary64 bit pattern.
(set-logic QF_BV)
(declare-const y (_ BitVec 64))
(declare-const r (_ BitVec 32))
(assert (bvule r #x000007ff))
(define-fun w () (_ BitVec 32) ((_ extract 31 0) y))
(define-fun lsr () (_ BitVec 32) (bvlshr w #x0000000d))
(define-fun uxth () (_ BitVec 32) (bvand lsr #x0000ffff))
(define-fun ubfx () (_ BitVec 32) ((_ zero_extend 16) ((_ extract 28 13) w)))
(define-fun movn () (_ BitVec 32) (bvnot (bvsub #x00007fff r)))
(define-fun takes-slow ((z (_ BitVec 32))) Bool
  (bvule (bvadd movn z) (bvadd r r)))
(define-fun expected () Bool
  (and (bvuge ubfx (bvsub #x00008000 r)) (bvule ubfx (bvadd #x00008000 r))))
(push)
(assert (or (xor (takes-slow uxth) expected) (xor (takes-slow ubfx) expected)))
(check-sat)
(pop)
; Negative control. Replacing the inclusive condition by unsigned < is wrong.
(assert (xor (bvult (bvadd movn uxth) (bvadd r r)) expected))
(check-sat)
