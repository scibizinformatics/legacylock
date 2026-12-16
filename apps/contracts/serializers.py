from rest_framework import serializers

from apps.checkins.models import CheckInRecord
from apps.claims.models import Claim
from apps.recovery.models import RecoveryRecord
from apps.transactions.models import Transaction

from .models import ContractInstance


class ContractSerializer(serializers.ModelSerializer):
    switch_id = serializers.UUIDField(read_only=True)
    activity_state = serializers.SerializerMethodField()
    last_activity_at = serializers.DateTimeField(read_only=True)
    deadline_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = ContractInstance
        fields = ("id", "switch_id", "network", "address_type", "contract_address", "status", "balance_sats",
                  "amount_sats", "effective_period_seconds", "miner_fee_sats", "utxo_txid", "utxo_vout",
                  "utxo_value_sats", "extra_utxo_count", "activity_state", "last_activity_at", "deadline_at",
                  "last_synced_at", "last_sync_error", "artifact_hash", "created_at")

    def get_activity_state(self, obj):
        return obj.activity_state()


class DeploySerializer(serializers.Serializer):
    switch_id = serializers.UUIDField()


class FundingSerializer(serializers.Serializer):
    txid = serializers.CharField(max_length=64)


class OwnerSpendSerializer(serializers.Serializer):
    utxo_txid = serializers.RegexField(r"^[0-9a-fA-F]{64}$")
    utxo_vout = serializers.IntegerField(min_value=0)
    signature_hex = serializers.RegexField(r"^[0-9a-fA-F]{18,146}$")

    def validate_utxo_txid(self, value):
        return value.lower()


class ClaimRequestSerializer(serializers.Serializer):
    beneficiary_address = serializers.CharField(max_length=100, required=False, allow_blank=True)
    challenge_nonce = serializers.RegexField(r"^[0-9a-f]{32}$", required=False)
    signature = serializers.CharField(max_length=120, required=False)  # base64 compact signature

    def validate(self, attrs):
        if bool(attrs.get("challenge_nonce")) != bool(attrs.get("signature")):
            raise serializers.ValidationError("challenge_nonce and signature must be provided together.")
        return attrs


class ChallengeSerializer(serializers.Serializer):
    nonce = serializers.CharField()
    message = serializers.CharField()
    expires_at = serializers.DateTimeField()


class TransactionSerializer(serializers.ModelSerializer):
    contract_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Transaction
        fields = ("id", "txid", "contract_id", "tx_type", "from_address", "to_address", "amount_sats", "status",
                  "confirmations", "block_time", "error_message", "created_at", "updated_at")


class CheckInSerializer(serializers.ModelSerializer):
    txid = serializers.CharField(source="transaction.txid", read_only=True)
    status = serializers.CharField(source="transaction.status", read_only=True)
    confirmations = serializers.IntegerField(source="transaction.confirmations", read_only=True)

    class Meta:
        model = CheckInRecord
        fields = ("id", "contract_id", "txid", "status", "confirmations", "confirmed_at", "created_at")


class ClaimSerializer(serializers.ModelSerializer):
    txid = serializers.CharField(source="transaction.txid", read_only=True)
    tx_status = serializers.CharField(source="transaction.status", read_only=True)

    class Meta:
        model = Claim
        fields = ("id", "contract_id", "kind", "beneficiary_address", "amount_sats", "remaining_balance_sats",
                  "beneficiary_verified", "status", "txid", "tx_status", "error_message", "created_at", "updated_at")


class RecoverySerializer(serializers.ModelSerializer):
    txid = serializers.CharField(source="transaction.txid", read_only=True)
    tx_status = serializers.CharField(source="transaction.status", read_only=True)

    class Meta:
        model = RecoveryRecord
        fields = ("id", "contract_id", "recovery_address", "amount_sats", "status", "txid", "tx_status", "created_at")
