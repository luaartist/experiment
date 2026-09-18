"""
Confidence Tracker Addon for TypeSafe Jev Advisory.

Tracks confidence scores (e.g., the 'advance' value from Jev advisory) over time.
Provides methods to add scores and compute basic statistics.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
import statistics


class ConfidenceTracker:
    """
    Tracks confidence scores over time.
    """

    def __init__(self, storage_file: Optional[str] = None):
        """
        Initialize the ConfidenceTracker.

        Args:
            storage_file: Path to the JSON file storing confidence scores.
                          If None, defaults to './logs/confidence.json' relative to the Grok_Research_Tool root.
        """
        if storage_file is None:
            self.storage_file = Path(
                "/home/ai-conceptions/workspace/Grok_Research_Tool/logs/confidence.json"
            )
        else:
            self.storage_file = Path(storage_file)

        # Ensure the storage directory exists
        self.storage_file.parent.mkdir(parents=True, exist_ok=True)

        # Load existing scores if the file exists
        self.scores: List[float] = []
        if self.storage_file.exists():
            try:
                with self.storage_file.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.scores = data.get("scores", [])
            except (json.JSONDecodeError, IOError):
                self.scores = []

    def add_score(self, score: float, context: Optional[str] = None) -> None:
        """
        Add a confidence score.

        Args:
            score: The confidence score (float between 0 and 1, or any float).
            context: Optional context for the score (e.g., which checkpoint).
        """
        # We store just the score, but we could store context too if needed.
        self.scores.append(float(score))
        self._save()

    def get_statistics(self) -> Dict[str, Any]:
        """
        Compute and return basic statistics for the tracked scores.

        Returns:
            A dictionary with keys: count, mean, median, min, max, stdev (if count >= 2).
        """
        if not self.scores:
            return {"count": 0}

        stats: Dict[str, Any] = {
            "count": len(self.scores),
            "mean": statistics.mean(self.scores),
            "min": min(self.scores),
            "max": max(self.scores),
        }
        if len(self.scores) >= 2:
            stats["median"] = statistics.median(self.scores)
            stats["stdev"] = statistics.stdev(self.scores)
        else:
            stats["median"] = self.scores[0]
            stats["stdev"] = 0.0

        return stats

    def _save(self) -> None:
        """Save the current scores to the storage file."""
        data = {
            "scores": self.scores,
            "last_updated_utc": datetime.now(timezone.utc).isoformat(),
        }
        with self.storage_file.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)


# Convenience functions
def add_confidence_score(
    score: float,
    context: Optional[str] = None,
    storage_file: Optional[str] = None,
) -> None:
    """
    Add a confidence score using a default tracker instance.

    Args:
        score: The confidence score.
        context: Optional context for the score.
        storage_file: Path to the storage file (optional).
    """
    tracker = ConfidenceTracker(storage_file)
    tracker.add_score(score, context)


def get_confidence_statistics(
    storage_file: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Get confidence statistics using a default tracker instance.

    Args:
        storage_file: Path to the storage file (optional).

    Returns:
        Statistics dictionary.
    """
    tracker = ConfidenceTracker(storage_file)
    return tracker.get_statistics()


if __name__ == "__main__":
    # Example usage
    tracker = ConfidenceTracker()
    tracker.add_score(0.36, context="C06 Jev advisory advance")
    tracker.add_score(0.92, context="Test score 2")
    print("Statistics:", tracker.get_statistics())