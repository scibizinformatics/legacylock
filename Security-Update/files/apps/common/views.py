from django.conf import settings
from django.db import connection
from django.db.models import Max
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from blockchain.bch_service import get_chain_provider
from blockchain.errors import BlockchainError


class RootView(APIView):
    """Public landing response for `/` so the bare address is not a 404."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({
            "name": "Dead Man's Switch API",
            "network": settings.BCH_NETWORK if hasattr(settings, "BCH_NETWORK") else None,
            "health": request.build_absolute_uri("/api/health/"),
            "admin": request.build_absolute_uri("/" + settings.ADMIN_URL),
            "docs": "See docs/API.md in the repository for the endpoint reference.",
        })


class HealthView(APIView):
    """Public liveness/readiness probe. `?chain=1` also contacts the chain server.

    HTTP 200 whenever the database works (status may be "degraded"); 503 if the database is down.
    `monitor_lag_seconds` shows how long ago the background monitor last synced any contract.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        data = {"status": "ok", "network": settings.BCH_NETWORK, "time": timezone.now()}
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT 1")
            data["database"] = "ok"
        except Exception:  # noqa: BLE001
            data["database"] = "error"
            data["status"] = "down"
            return Response(data, status=503)

        from apps.contracts.models import ContractInstance
        last = ContractInstance.objects.aggregate(m=Max("last_synced_at"))["m"]
        data["last_contract_sync_at"] = last
        data["monitor_lag_seconds"] = int((timezone.now() - last).total_seconds()) if last else None

        if request.query_params.get("chain") in ("1", "true"):
            try:
                data["chain"] = {"reachable": True, "tip_height": get_chain_provider().get_tip_height()}
            except BlockchainError as exc:
                data["chain"] = {"reachable": False, "error": str(exc)[:120]}
                data["status"] = "degraded"
        return Response(data)
