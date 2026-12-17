from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.claims import services as claim_services
from apps.common.throttles import ChainThrottle, ClaimChallengeThrottle, ClaimThrottle
from apps.notifications.models import SystemEvent
from apps.notifications.serializers import EventSerializer
from apps.recovery import services as recovery_services
from apps.recovery.models import RecoveryRecord
from apps.switches.models import SwitchConfiguration
from apps.transactions.models import Transaction

from . import services
from .models import ContractInstance
from .serializers import (ChallengeSerializer, ClaimRequestSerializer, ClaimSerializer, ContractSerializer,
                          DeploySerializer,
                          FundingSerializer, OwnerSpendSerializer, RecoverySerializer, TransactionSerializer)


class ContractViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ContractSerializer

    def get_queryset(self):
        qs = ContractInstance.objects.select_related("switch__owner", "switch__beneficiary")
        if self.action in ("claim", "claim_challenge"):  # public endpoint: any contract may be claimed against
            return qs
        return qs.filter(switch__owner=self.request.user)

    @action(detail=False, methods=["post"], url_path="deploy")
    def deploy(self, request):
        """Instantiate = compile + derive the P2SH address. No on-chain deployment tx exists on BCH."""
        ser = DeploySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        switch = SwitchConfiguration.objects.filter(owner=request.user, pk=ser.validated_data["switch_id"]).first()
        if switch is None:
            return Response({"error": {"code": "not_found", "message": "Switch not found."}},
                            status=status.HTTP_404_NOT_FOUND)
        contract = services.instantiate_contract(switch)
        return Response(ContractSerializer(contract).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="status", throttle_classes=[ChainThrottle])
    def contract_status(self, request, pk=None):
        contract = self.get_object()
        stale = False
        try:
            contract = services.sync_contract(contract)
        except Exception:  # noqa: BLE001 - serve cached state, flagged
            contract.refresh_from_db()
            stale = True
        return Response({**ContractSerializer(contract).data, "stale": stale})

    @action(detail=True, methods=["post"], url_path="funding", throttle_classes=[ChainThrottle])
    def funding(self, request, pk=None):
        ser = FundingSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        tx = services.register_funding(self.get_object(), ser.validated_data["txid"], request.user)
        return Response(TransactionSerializer(tx).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="balance", throttle_classes=[ChainThrottle])
    def balance(self, request, pk=None):
        return Response(services.get_balance(self.get_object()))

    @action(detail=True, methods=["get"], url_path="transactions")
    def transactions(self, request, pk=None):
        qs = Transaction.objects.filter(contract=self.get_object())
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(TransactionSerializer(page, many=True).data)

    @action(detail=True, methods=["get"], url_path="events")
    def events(self, request, pk=None):
        qs = SystemEvent.objects.filter(contract=self.get_object(), owner=request.user)
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(EventSerializer(page, many=True).data)

    @action(detail=True, methods=["post"], url_path="claim", permission_classes=[AllowAny],
            authentication_classes=[], throttle_classes=[ClaimThrottle])
    def claim(self, request, pk=None):
        """Public and permissionless by design: the covenant fixes every output, so anyone may
        broadcast, but funds can only ever reach the beneficiary."""
        ser = ClaimRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        contract = self.get_object()
        data = ser.validated_data
        verified = claim_services.authorize_claim(contract, data.get("challenge_nonce"), data.get("signature"))
        claim, created = claim_services.submit_claim(
            contract, data.get("beneficiary_address") or None, verified=verified)
        return Response(ClaimSerializer(claim).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="claim/challenge", permission_classes=[AllowAny],
            authentication_classes=[], throttle_classes=[ClaimChallengeThrottle])
    def claim_challenge(self, request, pk=None):
        """Optional step: the beneficiary signs `message` with the key of the beneficiary address
        (Bitcoin signed-message format) and sends nonce + signature with the claim."""
        ch = claim_services.create_challenge(self.get_object())
        return Response(ChallengeSerializer(ch).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="recovery")
    def recovery(self, request, pk=None):
        contract = self.get_object()
        if request.method == "GET":
            return Response(RecoverySerializer(RecoveryRecord.objects.filter(contract=contract)
                                               .select_related("transaction"), many=True).data)
        ser = OwnerSpendSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        record, created = recovery_services.submit_recovery(contract, request.user, **ser.validated_data)
        return Response(RecoverySerializer(record).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="recovery/build")
    def recovery_build(self, request, pk=None):
        return Response(recovery_services.build_recovery(self.get_object()))
