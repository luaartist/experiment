"""
Decision Logger Addon for TypeSafe Jev Advisory.

Logs decisions made by the Jev advisory (or any decision) to a JSONL file.
Each log entry includes a timestamp, the decision context, the decision made,
and any additional metadata.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class DecisionLogger:
    """
    Logs decisions to a JSONL file.
    """

    def __init__(self, log_file: Optional[str] = None):
        """
        Initialize the DecisionLogger.

        Args:
            log_file: Path to the log file. If None, defaults to
                      './logs/decisions.jsonl' relative to the Grok_Research_Tool root.
        """
        if log_file is None:
            # Default to a logs directory in the Grok_Research_Tool root
            self.log_file = Path(
                "/home/ai-conceptions/workspace/Grok_Research_Tool/logs/decisions.jsonl"
            )
        else:
            self.log_file = Path(log_file)

        # Ensure the log directory exists
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def log_decision(
        self,
        context: str,
        decision: Any,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Log a decision.

        Args:
            context: A string describing the context of the decision (e.g., "D1.1 volume selection").
            decision: The decision made (can be any JSON-serializable object).
            metadata: Additional metadata to log (optional).
        """
        entry = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "context": context,
            "decision": decision,
            "metadata": metadata or {},
        }

        with self.log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


# Convenience function for quick logging
def log_decision(
    context: str,
    decision: Any,
    metadata: Optional[Dict[str, Any]] = None,
    log_file: Optional[str] = None,
) -> None:
    """
    Log a decision using a default logger instance.

    Args:
        context: A string describing the context of the decision.
        decision: The decision made.
        metadata: Additional metadata to log (optional).
        log_file: Path to the log file (optional). If None, uses the default.
    """
    logger = DecisionLogger(log_file)
    logger.log_decision(context, decision, metadata)


if __name__ == "__main__":
    # Example usage
    logger = DecisionLogger()
    logger.log_decision(
        context="Test decision",
        decision={"action": "proceed", "confidence": 0.95},
        metadata={"test": True},
    )
    print(f"Logged decision to {logger.log_file}")