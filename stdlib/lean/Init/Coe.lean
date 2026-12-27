-- Lean 4 `Init.Coe` — Coercion classes & transitive coercion laws.

structure InitCoeWrap where
  val : UInt64

def Init.Coe.idU64 (x : UInt64) : UInt64 := x

def Init.Coe.wrapU64 (x : UInt64) : InitCoeWrap := InitCoeWrap.mk x

def Init.Coe.unwrapU64 (w : InitCoeWrap) : UInt64 := w.val

theorem Init.Coe.wrap_unwrap (x : UInt64) : Init.Coe.unwrapU64 (Init.Coe.wrapU64 x) = x := rfl

theorem Init.Coe.id_law (x : Nat) : x = x := rfl
