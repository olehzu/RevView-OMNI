"""Supply the actor for assessment and finding operations in the demo.

The Application authorizes the shared demo account separately. This dependency
supplies the synthetic Reviewer identity recorded by the services. Tests override
it to act as a second Reviewer or as the Author (design/ass.md).
"""

SYNTHETIC_REVIEWER = "Synthetic Reviewer"


def caller_identity() -> str:
    """Return the synthetic Reviewer actor used by assessment and finding operations."""
    return SYNTHETIC_REVIEWER
