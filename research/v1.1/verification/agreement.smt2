; Ideal authenticated events, one honest pair and arbitrarily many fresh epochs.
; This proves correspondence at the profile boundary, not EDHOC itself.
(set-logic HORN)
; stage 0 start, 1 sensor checked M2, 2 master checked M3, 3 sensor checked M4,
; 4 master verified READY, 5 sensor verified ANCHOR, 6 master verified CONFIRM,
; 7 sensor verified CONFIRMED, 8 ACTIVATED enqueued, 9 sample sent, 10 admitted, 11 released.
; A valid new-token sample can also close the barrier. See renewal.smt2.
; Columns: stage, epoch, sensor-believed epoch, master-believed epoch,
; peer evidence bits as integers, master live, queued observation's epoch.
(declare-rel st (Int Int Int Int Int Int Int Int))
(declare-var n Int)
(declare-var e Int)
(declare-var s Int)
(declare-var m Int)
(declare-var a Int)
(declare-var b Int)
(declare-var l Int)
(declare-var q Int)
(declare-rel bad ())
(declare-rel live ())
(rule (=> (> e 0) (st 0 e 0 0 0 0 0 0)))
(rule (=> (st 0 e s m a b l q) (st 1 e e m 1 b l q)))
(rule (=> (st 1 e s m a b l q) (st 2 e s e a 1 l q)))
(rule (=> (st 2 e s m a b l q) (st 3 e s m a b l q)))
(rule (=> (and (st 3 e s m a b l q) (= s m)) (st 4 e s m a b 1 q)))
(rule (=> (and (st n e s m a b 1 q) (>= n 4) (< n 9)) (st (+ n 1) e s m a b 1 q)))
(rule (=> (st 9 e s m a b 1 q) (st 10 e s m a b 1 s)))
(rule (=> (and (st 10 e s m a b 1 q) (= q m)) (st 11 e s m a b 1 q)))
; Master invalidation and fresh replacement. Old queue is cleared.
(rule (=> (st n e s m a b 1 q) (st n e s m a b 0 0)))
(rule (=> (st n e s m a b l q) (st 0 (+ e 1) 0 0 0 0 0 0)))
(rule (=> (st 11 e s m a b 1 q) live))
(rule (=> (and (st 11 e s m a b 1 q) (or (distinct s m) (distinct q e) (= a 0) (= b 0))) bad))
(query live)
(query bad)
; Negative control: permit unverified initiator to enter the staged exchange.
(rule (=> (st 1 e s m a b l q) (st 2 e s e a 0 l q)))
(query bad)
