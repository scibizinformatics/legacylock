import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction as db_transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.common.exceptions import NotYetClaimable
from apps.contracts import services as contract_services
from apps.contracts.models import ContractInstance
from apps.notifications.models import SystemEvent
from apps.notifications.services import emit_event
from apps.transactions.models import Transaction
from apps.transactions.services import broadcast_recorded, record_transaction, reopen
from blockchain import cashscript_service as cs
from blockchain.address_validator import InvalidAddress, normalize_p2pkh, pkh_to_address
from blockchain.bch_service import get_chain_provider
from blockchain.message_signing import verify_message

from .models import Claim, ClaimChallenge


def create_challenge(contract: ContractInstance) -> ClaimChallenge:
    ClaimChallenge.objects.filter(expires_at__lt=timezone.now() - timedelta(days=1)).delete()
    nonce = secrets.token_hex(16)
    message = (f"Dead Man's Switch claim\ncontract: {contract.contract_address}\nnonce: {nonce}")
    return ClaimChallenge.objects.create(
        contract=contract, nonce=nonce, message=message,
        expires_at=timezone.now() + timedelta(seconds=settings.CLAIM_CHALLENGE_TTL_SECONDS))


def authorize_claim(contract: ContractInstance, nonce=None, signature=None) -> bool:
    """Optional API-level check that the caller controls the beneficiary key.

    Returns True when a valid signed challenge was presented. The challenge is consumed atomically
    (single use). It is NOT what protects the funds: the covenant already fixes the outputs. It only
    lets deployments restrict who may trigger a claim. Raises PermissionDenied on any failure.
    """
    if not nonce and not signature:
        if settings.REQUIRE_BENEFICIARY_SIGNATURE:
            raise PermissionDenied("A signed challenge from the beneficiary is required to claim.")
        return False
    challenge = ClaimChallenge.objects.filter(contract=contract, nonce=nonce).first()
    now = timezone.now()
    if challenge is None or challenge.used_at is not None or challenge.expires_at < now:
        raise PermissionDenied("Challenge is unknown, expired or already used.")
    if not verify_message(bytes.fromhex(contract.beneficiary_pkh), challenge.message, signature):
        raise PermissionDenied("Signature does not match the beneficiary address.")
    if not ClaimChallenge.objects.filter(pk=challenge.pk, used_at__isnull=True).update(used_at=now):
        raise PermissionDenied("Challenge is unknown, expired or already used.")  # lost a replay race
    return True


def submit_claim(contract: ContractInstance, requested_beneficiary_address=None, verified=False):
    """Assemble, validate and broadcast the beneficiary claim. Returns (Claim, created).

    Eligibility is decided by the BCH node evaluating the contract's OP_CHECKSEQUENCEVERIFY.
    The wall-clock check below is only a cheap necessary-condition pre-filter (it can only
    reject early, never authorise); the database timestamp never authorises a release.
    """
    chain = get_chain_provider()
    spec = contract_services.get_spec(contract)
    beneficiary = pkh_to_address(bytes.fromhex(contract.beneficiary_pkh), contract.network)
    if requested_beneficiary_address:
        try:
            normalized = normalize_p2pkh(requested_beneficiary_address, contract.network)
        except InvalidAddress:
            raise PermissionDenied("Address is not the beneficiary of this contract.")
        if normalized != beneficiary:
            raise PermissionDenied("Address is not the beneficiary of this contract.")

    utxo = contract_services.current_confirmed_utxo(chain, contract)
    eligible_at = chain.get_block_time(utxo.height) + timedelta(seconds=contract.effective_period_seconds)
    if chain.current_time() < eligible_at:
        raise NotYetClaimable("The inactivity period has not elapsed.",
                              extra={"earliest_possible_at": eligible_at.isoformat()})

    tx, function = cs.build_claim_tx(spec, utxo.txid, utxo.vout, utxo.value)
    cs.validate_covenant(spec, function, tx, utxo.value)
    raw_hex, txid = tx.serialize().hex(), tx.txid()
    paid = tx.outputs[0].value
    remaining = tx.outputs[1].value if function == "claim" else 0

    try:
        with db_transaction.atomic():
            locked = ContractInstance.objects.select_for_update().get(pk=contract.pk)
            tx_model, _ = record_transaction(locked, txid, Transaction.Type.CLAIM, to_address=beneficiary,
                                             from_address=locked.contract_address, amount=paid, raw_hex=raw_hex)
            reopen(tx_model)
            claim = Claim.objects.filter(transaction=tx_model).first()
            created = claim is None
            if created:
                claim = Claim.objects.create(
                    contract=locked, transaction=tx_model, beneficiary_address=beneficiary, amount_sats=paid,
                    remaining_balance_sats=remaining, spent_utxo_txid=utxo.txid, spent_utxo_vout=utxo.vout,
                    kind=Claim.Kind.PARTIAL if function == "claim" else Claim.Kind.FINAL_SWEEP,
                    beneficiary_verified=verified)
                emit_event(locked.switch.owner, SystemEvent.Type.CLAIM_PENDING,
                           "A beneficiary claim was submitted.", locked,
                           {"txid": txid, "amount_sats": paid}, f"claim:{txid}")
    except IntegrityError:
        existing = Claim.objects.filter(contract=contract, spent_utxo_txid=utxo.txid,
                                        spent_utxo_vout=utxo.vout).exclude(status=Claim.Status.FAILED).first()
        if existing is None:
            raise
        return existing, False  # idempotent: a live claim for this output already exists

    if tx_model.status == Transaction.Status.PENDING:
        broadcast_recorded(tx_model, chain, raw_hex)
    return claim, created
