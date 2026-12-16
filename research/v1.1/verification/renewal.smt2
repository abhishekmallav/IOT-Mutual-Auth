; Master phase 0 open, 1 challenge in flight, 2 CONFIRM seen and 23 sent.
; e session epoch, j latest challenge generation, r sensor marked, a activated.
; m=1 if an activation message was lost, d=1 denotes competing renewal demand.
; Retained evidence may be redelivered. Wrong epochs and references never match.
(set-logic HORN)
(declare-rel st (Int Int Int Int Int Int Int))
(declare-var e Int)
(declare-var j Int)
(declare-var r Int)
(declare-var a Int)
(declare-var p Int)
(declare-var m Int)
(declare-var d Int)
(declare-var x Int)
(declare-var y Int)
(declare-rel race ())
(declare-rel recovered ())
(declare-rel bysample ())
(declare-rel idle ())
(rule (st 1 0 0 0 0 0 0))
; Fresh replacement or control timeout followed by new authenticated session.
(rule (=> (st e j r a p m d) (st (+ e 1) 0 0 0 0 0 0)))
; Demand may arrive in any phase. Only an open gate permits new issuance.
(rule (=> (st e j r a p m d) (st e j r a p m 1)))
(rule (=> (st e j r a 0 m 1) (st e (+ j 1) r a 1 0 0)))
; Any loss or duplicate can leave state unchanged.
(rule (=> (st e j r a p m d) (st e j r a p m d)))
(rule (=> (st e j r a 1 m d) (st e j j a 1 m d)))
(rule (=> (st e j j a 1 m d) (st e j j a 2 m d)))
; 23 delivered. Issue 14 locally. Delivery of 14 may be lost.
(rule (=> (st e j j a 2 m d) (st e j j j 2 m d)))
(rule (=> (st e j j j 2 m d) (st e j j j 2 1 d)))
; Model retained activation evidence for sessions x and generations y.
; Only the matching pair can close the barrier.
(rule (=> (and (st e j r a 2 m d) (> x 0) (<= x e) (> y 0)
               (or (< x e) (<= y a)) (= x e) (= y j))
          (st e j r a 0 m d)))
; A qualifying new-token sample may arrive first.
(rule (=> (st e j j j 2 m d) (st e j j j 0 0 d)))
(declare-rel sampleClosed (Int Int Int))
(rule (=> (st e j j j 2 1 1) (sampleClosed e j j)))
(rule (=> (sampleClosed e j a) (st e j j a 0 0 1)))
(rule (=> (and (sampleClosed e j a) (= j a) (> e 1) (> j 1)) bysample))
(rule (=> (and (st e j r a 0 1 1) (> j 0)) recovered))
(rule (=> (and (st e j r a 0 m d) (>= j 2) (> e 1)) idle))
; No open gate for an unactivated token, no two unactivated offers.
(rule (=> (and (st e j r a p m d)
 (or (> j (+ a 1)) (and (= p 0) (> j a)) (> a r) (> r j))) race))
(query recovered)
(query bysample)
(query idle)
(query race)
; v1 regression: master opens immediately when receiving 12, before 23 delivery.
(rule (=> (st e j j a 1 m d) (st e j j a 0 m d)))
(query race)
