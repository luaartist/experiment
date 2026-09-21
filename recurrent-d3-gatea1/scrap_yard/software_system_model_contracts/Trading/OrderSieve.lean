import Mathlib.Data.Nat.Basic
import Mathlib.Data.UInt

/-!
# SoftwareSystemModel.Trading.OrderSieve
# Compartment 11.2: Order Parameter Bounds & Max Slippage Sieve
-/

namespace SoftwareSystemModel.Trading.OrderSieve

/-- Order Request. -/
structure OrderRequest where
  symbol         : String
  requestedQty   : Nat
  maxSlippageBps : Nat
  limitPrice     : UInt64
deriving DecidableEq, Repr

/-- Maximum allowed slippage is 500 basis points (5.00%). -/
def MAX_ALLOWED_SLIPPAGE_BPS : Nat := 500

/-- Safety sieve predicate. -/
def isValidOrder (order : OrderRequest) : Bool :=
  order.requestedQty > 0 &&
  order.maxSlippageBps <= MAX_ALLOWED_SLIPPAGE_BPS &&
  order.limitPrice > 0

/-- Theorem: Valid orders never exceed max slippage threshold. -/
theorem valid_order_slippage_safe (order : OrderRequest) (h : isValidOrder order = true) :
    order.maxSlippageBps ≤ MAX_ALLOWED_SLIPPAGE_BPS := by
  unfold isValidOrder at h
  simp only [Bool.and_eq_true, decide_eq_true_eq] at h
  rcases h with ⟨⟨_, h_slip⟩, _⟩
  exact h_slip

end SoftwareSystemModel.Trading.OrderSieve
