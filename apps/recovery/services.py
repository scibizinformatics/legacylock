from django.db import transaction as db_transaction

from apps.common.exceptions import DomainError
from apps.contracts import services as contract_services
from apps.contracts.models import ContractInstance
from apps.notifications.models import SystemEvent
from apps.notifications.services import emit_event
from apps.transactions.models import Transaction
from apps.transactions.services import broadcast_recorded, record_transaction, reopen
from blockchain.address_validator import pkh_to_address
from blockchain.bch_service import get_chain_provider

from .models import RecoveryRecord


def build_recovery(contract):
    return contract_services.build_owner_signing_request(contract, "recover")


def submit_recovery(contract, user, utxo_txid, utxo_vout, signature_hex):
    """Owner-signed withdrawal; the contract itself forces the output to the recovery address."""
    if not user.owner_pubkey:
        raise DomainError("Owner public key is not set.", code="owner_pubkey_required")
    chain = get_chain_provider()
    recovery_address = pkh_to_address(bytes.fromhex(contract.recovery_pkh), contract.network)
    with db_transaction.atomic():
        locked = ContractInstance.objects.select_for_update().get(pk=contract.pk)
        spec, tx, utxo = contract_services.prepare_owner_spend(
            locked, "recover", utxo_txid, utxo_vout, signature_hex, user.owner_pubkey, chain)
        raw_hex = tx.serialize().hex()
        tx_model, created = record_transaction(
            locked, tx.txid(), Transaction.Type.RECOVERY, to_address=recovery_address,
            from_address=locked.contract_address, amount=tx.outputs[0].value, raw_hex=raw_hex, user=user)
        reopen(tx_model)
        record, _ = RecoveryRecord.objects.get_or_create(
            transaction=tx_model, defaults=dict(contract=locked, recovery_address=recovery_address,
                                                amount_sats=tx.outputs[0].value, requested_by=user,
                                                spent_utxo_txid=utxo.txid, spent_utxo_vout=utxo.vout))
        if created:
            emit_event(user, SystemEvent.Type.RECOVERY_SUBMITTED, "Recovery transaction submitted.", locked,
                       {"txid": tx_model.txid})
    if tx_model.status == Transaction.Status.PENDING:
        broadcast_recorded(tx_model, chain, raw_hex)
    return record, created
