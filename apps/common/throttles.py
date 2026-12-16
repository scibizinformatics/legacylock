from rest_framework.throttling import AnonRateThrottle


class ClaimThrottle(AnonRateThrottle):
    scope = "claim"


class ClaimChallengeThrottle(AnonRateThrottle):
    scope = "claim_challenge"
