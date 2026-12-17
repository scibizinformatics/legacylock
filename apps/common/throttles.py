from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class ClaimThrottle(AnonRateThrottle):
    scope = "claim"


class ClaimChallengeThrottle(AnonRateThrottle):
    scope = "claim_challenge"


class ChainThrottle(UserRateThrottle):
    """Endpoints that make the server query the blockchain node on every call."""
    scope = "chain"
