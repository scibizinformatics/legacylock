from rest_framework import viewsets
from rest_framework.response import Response

from apps.common.throttles import ChainThrottle
from apps.contracts.serializers import TransactionSerializer
from blockchain.transaction_service import validate_txid

from . import services
from .models import Transaction


class TransactionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TransactionSerializer
    lookup_field = "txid"
    lookup_value_regex = "[0-9a-fA-F]{64}"

    def get_queryset(self):
        qs = Transaction.objects.filter(contract__switch__owner=self.request.user)
        tx_type = self.request.query_params.get("type")
        if tx_type:
            qs = qs.filter(tx_type=tx_type)
        return qs

    def get_throttles(self):
        if self.action == "retrieve":  # live refresh hits the node
            return [ChainThrottle()]
        return super().get_throttles()

    def retrieve(self, request, *args, **kwargs):
        txid = validate_txid(kwargs["txid"])
        tx = self.get_queryset().filter(txid=txid).first()
        if tx is None:
            return Response({"error": {"code": "not_found", "message": "Transaction not found."}}, status=404)
        try:
            tx = services.refresh_transaction(tx)  # live confirmation tracking
        except Exception:  # noqa: BLE001 - cached values are returned if the chain is unreachable
            pass
        return Response(TransactionSerializer(tx).data)
