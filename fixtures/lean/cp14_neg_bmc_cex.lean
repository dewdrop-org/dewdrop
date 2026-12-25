-- CP14 NEGATIVE 4 (Doppio / Kernel Arena): forged `(List.range 256).all` must be refuted with counterexample
theorem forged_bmc :
    (List.range 256).all (fun n => UInt32.ofNat n < 200) = true := by decide +kernel
