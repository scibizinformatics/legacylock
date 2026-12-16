import logging

from django.conf import settings
from django.db import transaction as db_transaction
from django.utils import timezone

from apps.common.exceptions import Conflict
from apps.notifications.models import SystemEvent
from apps.notifications.services import emit_event
from blockchain.bch_service import get_chain_provider
from blockchain.errors import BlockchainError, NetworkUnavailable, TxNotFound

from .models import Transaction

logger = logging.getLogger(__name__)


def record_transaction(contract, txid, tx_type, *, to_address="", from_address="", amount=0, raw_hex="",
                       user=None, status=Transaction.Status.PENDING, confirmations=0, block_time=None):
    obj, created = Transaction.objects.get_or_create(txid=txid, defaults=dict(
        contract=contract, tx_type=tx_type, to_address=to_address, from_address=from_address,
        amount_sats=amount, raw_hex=raw_hex, created_by=user, status=status,
        confirmations=confirmations, block_time=block_time))
    if not created and obj.contract_id != contract.id:
        raise Conflict("This transaction id is already registered to a different contract.", code="txid_conflict")
    return obj, created


def _fail(tx, status, message):
    from apps.claims.models import Claim
    from apps.recovery.models import RecoveryRecord
    tx.status, tx.error_message = status, message[:300]
    tx.save(update_fields=["status", "error_message", "updated_at"])
    Claim.objects.filter(transaction=tx).update(status=Claim.Status.FAILED, error_message=message[:300])
    RecoveryRecord.objects.filter(transaction=tx).update(status=RecoveryRecord.Status.FAILED)
    emit_event(tx.contract.switch.owner, SystemEvent.Type.TRANSACTION_FAILED,
               f"A {tx.get_tx_type_display().lower()} transaction failed.", tx.contract,
               {"txid": tx.txid, "reason": message[:200]}, f"failed:{tx.txid}")


def reopen(tx):
    """Allow a retry of a deterministic transaction (same txid) that was previously rejected/dropped."""
    from apps.claims.models import Claim
    from apps.recovery.models import RecoveryRecord
    if tx.status in (Transaction.Status.REJECTED, Transaction.Status.FAILED):
        tx.status, tx.error_message = Transaction.Status.PENDING, ""
        tx.save(update_fields=["status", "error_message", "updated_at"])
        Claim.objects.filter(transaction=tx).update(status=Claim.Status.PENDING, error_message="")
        RecoveryRecord.objects.filter(transaction=tx).update(status=RecoveryRecord.Status.PENDING)


def mark_rejected(tx, message):
    _fail(tx, Transaction.Status.REJECTED, message)


def _on_confirmed(tx):
    from apps.checkins.models import CheckInRecord
    from apps.claims.models import Claim
    from apps.recovery.models import RecoveryRecord
    owner, contract = tx.contract.switch.owner, tx.contract
    if tx.tx_type == Transaction.Type.CHECK_IN:
        CheckInRecord.objects.filter(transaction=tx).update(confirmed_at=tx.block_time or timezone.now())
        emit_event(owner, SystemEvent.Type.CHECK_IN_CONFIRMED, "Check-in confirmed on-chain.", contract,
                   {"txid": tx.txid}, f"checkin:{tx.txid}")
    elif tx.tx_type == Transaction.Type.CLAIM:
        Claim.objects.filter(transaction=tx).update(status=Claim.Status.CONFIRMED)
        emit_event(owner, SystemEvent.Type.FUNDS_RELEASED, "Funds were released to the beneficiary.", contract,
                   {"txid": tx.txid, "amount_sats": tx.amount_sats}, f"released:{tx.txid}")
    elif tx.tx_type == Transaction.Type.RECOVERY:
        RecoveryRecord.objects.filter(transaction=tx).update(status=RecoveryRecord.Status.CONFIRMED)
        emit_event(owner, SystemEvent.Type.RECOVERY_CONFIRMED, "Recovery transaction confirmed.", contract,
                   {"txid": tx.txid}, f"recovered:{tx.txid}")


def refresh_transaction(tx, chain=None):
    """Update a pending transaction from chain data. Raises NetworkUnavailable on outage."""
    if tx.status != Transaction.Status.PENDING:
        return tx
    chain = chain or get_chain_provider()
    with db_transaction.atomic():
        tx = Transaction.objects.select_for_update(of=("self",)).select_related("contract__switch__owner").get(pk=tx.pk)
        if tx.status != Transaction.Status.PENDING:
            return tx
        try:
            info = chain.get_transaction(tx.txid)
        except TxNotFound:
            if (timezone.now() - tx.created_at).total_seconds() > settings.PENDING_TX_TTL_SECONDS:
                _fail(tx, Transaction.Status.FAILED, "Transaction not found on-chain; assumed dropped.")
            return tx
        tx.confirmations, tx.block_time = info.confirmations, info.block_time
        if info.confirmations >= settings.MIN_CONFIRMATIONS:
            tx.status = Transaction.Status.CONFIRMED
            tx.save()
            _on_confirmed(tx)
        else:
            tx.save()
    return tx


def broadcast_recorded(tx, chain, raw_hex):
    """Broadcast a transaction whose record already exists.
    Rejections mark it REJECTED; a network outage leaves it PENDING so a retry is idempotent."""
    try:
        node_txid = chain.broadcast(raw_hex)
    except NetworkUnavailable:
        raise
    except BlockchainError as exc:
        mark_rejected(tx, str(exc))
        raise
    if node_txid and node_txid != tx.txid:
        logger.error("Node returned a different txid than computed locally for %s", tx.txid)
