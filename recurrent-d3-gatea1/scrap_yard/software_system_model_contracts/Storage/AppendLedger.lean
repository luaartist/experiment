import Mathlib.Data.Nat.Basic
import Mathlib.Data.List.Basic
import Mathlib.Data.UInt

/-!
# SoftwareSystemModel.Storage.AppendLedger
# Compartment 10.1: Append-Only Transaction Ledger

Formalizes immutable financial/audit transaction ledger state.
-/

namespace SoftwareSystemModel.Storage.AppendLedger

/-- Immutable Transaction Entry. -/
structure LedgerEntry where
  txId        : UInt64
  symbol      : String
  quantity    : Nat
  priceMicro  : UInt64
  timestamp   : UInt64
deriving DecidableEq, Repr

/-- State of the Persistent Ledger. -/
structure LedgerState where
  entries : List LedgerEntry
deriving DecidableEq, Repr

/-- Empty initial ledger. -/
def emptyLedger : LedgerState := ⟨[]⟩

/-- Single transaction commit operation. -/
def commitTransaction (state : LedgerState) (entry : LedgerEntry) : LedgerState :=
  ⟨entry :: state.entries⟩

/-- Theorem: Length increases by 1 upon commit. -/
theorem commit_increases_length (state : LedgerState) (entry : LedgerEntry) :
    (commitTransaction state entry).entries.length = state.entries.length + 1 := by
  rfl

end SoftwareSystemModel.Storage.AppendLedger
