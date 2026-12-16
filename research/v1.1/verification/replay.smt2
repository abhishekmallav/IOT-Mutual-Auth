; IOT-Auth v1.1 replay induction step. Distance x of a previously marked packet.
; Delta k is the advance of the high-water mark, with nonwrapping sequence numbers.
(set-logic QF_BV)
(declare-const x (_ BitVec 64))
(declare-const k (_ BitVec 64))
(declare-const w (_ BitVec 64))
(define-fun one () (_ BitVec 64) (_ bv1 64))
(define-fun marked ((b (_ BitVec 64)) (a (_ BitVec 64))) Bool
 (not (= (bvand b (bvshl one a)) (_ bv0 64))))
(assert (bvult x (_ bv64 64)))
(assert (marked w x))
(assert (bvule k (_ bv16777216 64)))
; A new in-window acceptance ORs one bit into the old window.
(push)
(assert (bvult k (_ bv64 64)))
(assert (not (marked (bvor w (bvshl one k)) x)))
(check-sat)
(pop)
; An advance either ages out the old packet or preserves its mark.
(assert (bvugt k (_ bv0 64)))
(define-fun newW () (_ BitVec 64) (bvor one (bvshl w k)))
(assert (bvult (bvadd x k) (_ bv64 64)))
(push)
(assert (not (marked newW (bvadd x k))))
(check-sat)
(pop)
; Negative control: forgetting history on every advance permits a repeat.
(assert (not (marked one (bvadd x k))))
(check-sat)
