"""Who is calling, until the Identity component supplies the authenticated principal.

``SEC-authenticated-access`` is not built, so every route runs on a developer's machine
with Synthetic Data, and the caller is the server's synthetic Reviewer. The identity
never comes from the request body; tests override ``caller_identity`` to act as a
second Reviewer or as the Author (design/ass.md, Implementation rules).
"""

SYNTHETIC_REVIEWER = "Synthetic Reviewer"


def caller_identity() -> str:
    return SYNTHETIC_REVIEWER
