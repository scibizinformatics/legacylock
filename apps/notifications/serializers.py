from rest_framework import serializers

from .models import SystemEvent


class EventSerializer(serializers.ModelSerializer):
    contract_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = SystemEvent
        fields = ("id", "contract_id", "event_type", "message", "payload", "is_read", "created_at")
        read_only_fields = fields
