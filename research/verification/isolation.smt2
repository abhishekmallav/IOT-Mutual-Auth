; Unbounded Horn abstraction of the profile after ideal EDHOC.
; Terms P, exporter and key are opaque. Knowing ciphertext does not imply
; knowing a key. No extraction oracle, side channel or long-term key leak.
(set-logic HORN)
(declare-rel known (Int Int Int))
(declare-rel bad ())
(declare-var e Int)
(declare-var i Int)
(declare-var k Int)
; term classes 0 = transcript, 1 = identity signing key, 2 = ephemeral
; secret, 3 = exporter root, 4/5 = traffic keys, 6 = protected record.
; peer 0 honest, 1 compromised. Independent per-peer roots are assumed.
(rule (=> (and (>= e 0) (or (= i 0) (= i 1))) (known i e 0)))
(rule (=> (known i e 0) (known i e 6)))
(rule (=> (>= e 0) (known 1 e 1)))
(rule (=> (>= e 0) (known 1 e 2)))
(rule (=> (and (known i e 0) (known i e 2)) (known i e 3)))
(rule (=> (known i e 3) (known i e 4)))
(rule (=> (known i e 3) (known i e 5)))
(rule (=> (and (known 0 e k) (or (= k 4) (= k 5))) bad))
(query bad)
; Check the compromised peer is actually reachable.
(declare-rel control ())
(rule (=> (known 1 e 4) control))
(query control)
; Negative control: revealing the honest ephemeral secret changes the result.
(rule (known 0 1 2))
(query bad)
