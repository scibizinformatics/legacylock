from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from blockchain.secp256k1 import is_valid_pubkey

INVALID_PUBKEY = "Not a valid secp256k1 public key. Copy the compressed public key from your wallet exactly."

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ("id", "username", "email", "password", "owner_pubkey")

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_owner_pubkey(self, value):
        value = value.lower()
        if value and not is_valid_pubkey(value):
            raise serializers.ValidationError(INVALID_PUBKEY)
        return value

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], User(username=attrs["username"], email=attrs["email"]))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)  # password is hashed (Argon2)


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "owner_pubkey", "first_name", "last_name", "created_at")
        read_only_fields = ("id", "username", "created_at")

    def validate_owner_pubkey(self, value):
        value = value.lower()
        if value and not is_valid_pubkey(value):
            raise serializers.ValidationError(INVALID_PUBKEY)
        from apps.contracts.models import ContractInstance
        user = self.instance
        if user and user.owner_pubkey and value != user.owner_pubkey \
                and ContractInstance.objects.filter(switch__owner=user).exists():
            raise serializers.ValidationError(
                "The owner key is baked into existing contracts and cannot be changed.")
        return value

    def validate_email(self, value):
        value = value.lower()
        if User.objects.exclude(pk=self.instance.pk).filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value
