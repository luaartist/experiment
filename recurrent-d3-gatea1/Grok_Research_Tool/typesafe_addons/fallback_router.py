"""
Fallback Router Addon for TypeSafe Jev Advisory.

Provides fallback routing decisions based on Jev advisory output.
If the advisory suggests a risky or divergent path, the fallback router
can suggest a safer alternative.
"""

from typing import Any, Dict, Optional, Tuple


class FallbackRouter:
    """
    Routes to a fallback action based on Jev advisory decisions.
    """

    def __init__(self):
        """
        Initialize the FallbackRouter with default rules.
        """
        # Default rules: (evaluation, advance_threshold) -> fallback_action
        # We can also have rules based solely on evaluation.
        self.rules: List[Tuple[Optional[str], Optional[float], str]] = [
            # If evaluation is 'divergent', always fallback to 'safe_ground'
            ("divergent", None, "safe_ground"),
            # If evaluation is 'collapsed_null', fallback to 'safe_ground'
            ("collapsed_null", None, "safe_ground"),
            # If advance is below a threshold, consider it low confidence and fallback.
            # Lowered to 0.15 for Track A.2 autonomous recurrence probe so that
            # nominal advance ~0.25 allows the model to continue evolving naturally
            # without coordinator resets overwriting the latent state.
            (None, 0.15, "low_confidence_fallback"),
        ]
        # Default fallback if no rule matches
        self.default_fallback = "proceed_as_advised"

    def add_rule(
        self,
        evaluation: Optional[str],
        advance_threshold: Optional[float],
        fallback_action: str,
    ) -> None:
        """
        Add a rule for fallback routing.

        Args:
            evaluation: The Jev evaluation to match (e.g., "stable_ground", "divergent", "collapsed_null").
                        If None, matches any evaluation.
            advance_threshold: If the Jev advance is less than this threshold, trigger the fallback.
                               If None, does not consider advance.
            fallback_action: The action to take when the rule matches.
        """
        self.rules.append((evaluation, advance_threshold, fallback_action))

    def route(
        self, evaluation: str, advance: float
    ) -> str:
        """
        Determine the fallback action based on the Jev advisory output.

        Args:
            evaluation: The evaluation from Jev advisory (e.g., "stable_ground").
            advance: The advance value from Jev advisory (float).

        Returns:
            A string indicating the fallback action to take.
        """
        for eval_threshold, adv_threshold, action in self.rules:
            # Check evaluation match
            if eval_threshold is not None and eval_threshold != evaluation:
                continue
            # Check advance threshold
            if adv_threshold is not None and advance >= adv_threshold:
                # We only trigger fallback if advance is BELOW the threshold
                continue
            # If we reach here, the rule matches
            return action
        # If no rule matches, return the default fallback
        return self.default_fallback

    def set_default_fallback(self, action: str) -> None:
        """
        Set the default fallback action.

        Args:
            action: The default fallback action.
        """
        self.default_fallback = action


# Convenience function
def fallback_route(evaluation: str, advance: float) -> str:
    """
    Get the fallback action for a given Jev advisory output using a default router.

    Args:
        evaluation: The evaluation from Jev advisory.
        advance: The advance value from Jev advisory.

    Returns:
        The fallback action string.
    """
    router = FallbackRouter()
    return router.route(evaluation, advance)


if __name__ == "__main__":
    # Example usage
    router = FallbackRouter()
    print("Route for (stable_ground, 0.36):", router.route("stable_ground", 0.36))
    print("Route for (divergent, 0.5):", router.route("divergent", 0.5))
    print("Route for (stable_ground, 0.8):", router.route("stable_ground", 0.8))