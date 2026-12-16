from rest_framework import viewsets

from apps.contracts.serializers import ClaimSerializer

from .models import Claim


class ClaimViewSet(viewsets.ReadOnlyModelViewSet):
    """Owners see claims made against their own contracts."""
    serializer_class = ClaimSerializer

    def get_queryset(self):
        return (Claim.objects.filter(contract__switch__owner=self.request.user)
                .select_related("transaction"))
