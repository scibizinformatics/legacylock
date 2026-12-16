from django.db import transaction as db_transaction

from apps.common.exceptions import DomainError
from apps.contracts import services as contract_services
from apps.contracts.models import ContractInstance
from apps.transactions.models import Transaction
from apps.transactions.services import broadcast_recorded, record_transaction, reopen
from blockchain.bch_service import get_chain_provider

from .models import CheckInRecord


def build_checkin(contract):
    return contract_services.build_owner_signing_request(contract, "checkIn")


def submit_checkin(contract, user, utxo_txid, utxo_vout, signature_hex):
    """Returns (CheckInRecord, created). Idempotent while the spent output is still the current one:
    resubmitting rebroadcasts the identical transaction instead of creating a duplicate."""
    if not user.owner_pubkey:
        raise DomainError("Owner public key is not set.", code="owner_pubkey_required")
    chain = get_chain_provider()
    with db_transaction.atomic():
        locked = ContractInstance.objects.select_for_update().get(pk=contract.pk)
        spec, tx, utxo = contract_services.prepare_owner_spend(
            locked, "checkIn", utxo_txid, utxo_vout, signature_hex, user.owner_pubkey, chain)
        raw_hex = tx.serialize().hex()
        tx_model, created = record_transaction(
            locked, tx.txid(), Transaction.Type.CHECK_IN, to_address=locked.contract_address,
            from_address=locked.contract_address, amount=tx.outputs[0].value, raw_hex=raw_hex, user=user)
        reopen(tx_model)
        record, _ = CheckInRecord.objects.get_or_create(
            transaction=tx_model, defaults=dict(contract=locked, performed_by=user,
                                                spent_utxo_txid=utxo.txid, spent_utxo_vout=utxo.vout))
    if tx_model.status == Transaction.Status.PENDING:
        broadcast_recorded(tx_model, chain, raw_hex)
    return record, created
