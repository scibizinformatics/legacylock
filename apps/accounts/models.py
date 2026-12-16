import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models


class User(AbstractUser):
    """Owner account. Beneficiaries are identified by BCH address and need no account.
    No private keys or seed phrases are ever stored: only the owner's PUBLIC key."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    owner_pubkey = models.CharField(
        max_length=66, blank=True,
        validators=[RegexValidator(r"^0[23][0-9a-fA-F]{64}$", "Must be a 33-byte compressed public key (hex).")],
        help_text="Compressed secp256k1 public key of the owner's wallet.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    REQUIRED_FIELDS = ["email"]
