from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.checkins import services as checkin_services
from apps.checkins.models import CheckInRecord
from apps.common.exceptions import Conflict
from apps.common.throttles import ChainThrottle
from apps.contracts.serializers import CheckInSerializer, OwnerSpendSerializer
from apps.contracts.services import sync_contract

from .models import SwitchConfiguration
from .serializers import SwitchReadSerializer, SwitchWriteSerializer


class SwitchViewSet(viewsets.ModelViewSet):
    """Owner-scoped: other owners' switches are invisible (404), so they can never be modified."""

    def get_queryset(self):
        return (SwitchConfiguration.objects.filter(owner=self.request.user)
                .select_related("beneficiary", "contract"))

    def get_serializer_class(self):
        return SwitchReadSerializer if self.action in ("list", "retrieve") else SwitchWriteSerializer

    def create(self, request, *args, **kwargs):
        ser = SwitchWriteSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        sw = ser.save()
        return Response(SwitchReadSerializer(sw).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        sw = self.get_object()
        ser = SwitchWriteSerializer(sw, data=request.data, partial=kwargs.get("partial", False),
                                    context={"request": request})
        ser.is_valid(raise_exception=True)
        ser.save()
        sw = self.get_queryset().get(pk=sw.pk)
        return Response(SwitchReadSerializer(sw).data)

    def destroy(self, request, *args, **kwargs):
        sw = self.get_object()
        contract = getattr(sw, "contract", None)
        if contract is None or not contract.ever_funded and not contract.transactions.exists():
            if contract is not None:
                contract.delete()
            sw.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        # funded (or possibly funded) on-chain: never destroy; hide from the dashboard only
        sw.status = SwitchConfiguration.Status.ARCHIVED
        sw.save(update_fields=["status", "updated_at"])
        return Response({"detail": "Switch archived. The on-chain contract is unaffected and still enforceable.",
                         "status": sw.status}, status=status.HTTP_200_OK)

    def _contract(self):
        sw = self.get_object()
        contract = getattr(sw, "contract", None)
        if contract is None:
            raise Conflict("This switch has no deployed contract yet.", code="not_deployed")
        return sw, contract

    @action(detail=True, methods=["post"], url_path="check-in/build")
    def check_in_build(self, request, pk=None):
        _, contract = self._contract()
        return Response(checkin_services.build_checkin(contract))

    @action(detail=True, methods=["post"], url_path="check-in")
    def check_in(self, request, pk=None):
        _, contract = self._contract()
        ser = OwnerSpendSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        record, created = checkin_services.submit_checkin(contract, request.user, **ser.validated_data)
        return Response(CheckInSerializer(record).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="check-ins")
    def check_ins(self, request, pk=None):
        _, contract = self._contract()
        qs = CheckInRecord.objects.filter(contract=contract).select_related("transaction")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(CheckInSerializer(page, many=True).data)

    @action(detail=True, methods=["get"], url_path="activity", throttle_classes=[ChainThrottle])
    def activity(self, request, pk=None):
        _, contract = self._contract()
        try:
            contract = sync_contract(contract)
            stale = False
        except Exception:  # noqa: BLE001 - fall back to cached state, flagged as stale
            contract.refresh_from_db()
            stale = True
        latest = (CheckInRecord.objects.filter(contract=contract, confirmed_at__isnull=False)
                  .order_by("-confirmed_at").first())
        remaining = None
        if contract.deadline_at:
            from django.utils import timezone
            remaining = max(0, int((contract.deadline_at - timezone.now()).total_seconds()))
        return Response({
            "state": contract.activity_state(),
            "last_activity_at": contract.last_activity_at,
            "deadline_at": contract.deadline_at,
            "remaining_seconds": remaining,
            "effective_period_seconds": contract.effective_period_seconds,
            "latest_confirmed_check_in_id": str(latest.id) if latest else None,
            "stale": stale,
            "note": ("Advisory. The contract enforces the lock on-chain from the confirmation of its current "
                     "output, using median-time-past; actual eligibility can lag this estimate by about an hour."),
        })
