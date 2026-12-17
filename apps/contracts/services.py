import logging

from django.conf import settings
from django.db import IntegrityError, transaction as db_transaction
from django.utils import timezone

from apps.common.exceptions import Conflict, DomainError
from apps.notifications.models import SystemEvent
from apps.notifications.services import emit_deadline_events, emit_event
from apps.switches.models import SwitchConfiguration
from apps.transactions.models import Transaction
from apps.transactions.services import record_transaction, refresh_transaction
from blockchain import cashscript_service as cs
from blockchain.address_validator import validate_p2pkh_address
from blockchain.bch_service import get_chain_provider
from blockchain.errors import ArtifactError, BlockchainError, InvalidTransaction, NetworkUnavailable
from blockchain.secp256k1 import is_valid_pubkey
from blockchain.script import hash160
from blockchain.transaction_service import (address_from_locking, sender_address, validate_txid, verify_funding)

from .models import ContractInstance

logger = logging.getLogger(__name__)


def get_spec(contract: ContractInstance) -> cs.ContractSpec:
    artifact = cs.load_artifact(settings.CASHSCRIPT_ARTIFACT_PATH)
    if cs.artifact_hash(artifact) != contract.artifact_hash:
        raise ArtifactError("Compiled artifact differs from the one this contract was created with.")
    params = cs.ContractParams(bytes.fromhex(contract.owner_pkh), bytes.fromhex(contract.beneficiary_pkh),
                               bytes.fromhex(contract.recovery_pkh), contract.period_encoded,
                               contract.amount_sats, contract.miner_fee_sats)
    spec = cs.ContractSpec(artifact, params, contract.network, contract.address_type)
    if spec.locking_bytecode.hex() != contract.locking_bytecode_hex:
        raise ArtifactError("Re-derived contract address does not match the stored address.")
    return spec


def choose_primary(utxos):
    """The contract supports one managed UTXO: pick the largest confirmed one (oldest on ties)."""
    return max(utxos, key=lambda u: (u.value, -u.height)) if utxos else None


def confirmed_utxos(chain, contract):
    utxos = chain.get_utxos(bytes.fromhex(contract.locking_bytecode_hex))
    tip = chain.get_tip_height()
    return [u for u in utxos if u.height > 0 and tip - u.height + 1 >= settings.MIN_CONFIRMATIONS], utxos


def current_confirmed_utxo(chain, contract):
    confirmed, _ = confirmed_utxos(chain, contract)
    utxo = choose_primary(confirmed)
    if utxo is None:
        raise Conflict("The contract has no confirmed funds.", code="no_funds")
    return utxo


@db_transaction.atomic
def instantiate_contract(switch: SwitchConfiguration) -> ContractInstance:
    switch = SwitchConfiguration.objects.select_for_update().select_related("owner", "beneficiary").get(pk=switch.pk)
    if ContractInstance.objects.filter(switch=switch).exists():
        raise Conflict("A contract has already been instantiated for this switch.", code="already_instantiated")
    if switch.status == SwitchConfiguration.Status.ARCHIVED:
        raise Conflict("Archived switches cannot be deployed.")
    pubkey = switch.owner.owner_pubkey
    if not pubkey:
        raise DomainError("Set owner_pubkey on your profile (compressed public key of your BCH wallet) first.",
                          code="owner_pubkey_required")
    if not is_valid_pubkey(pubkey):
        raise DomainError("The owner public key on your profile is not a valid secp256k1 key. "
                          "Correct it before creating a contract.", code="invalid_owner_pubkey")
    network = settings.BCH_NETWORK
    artifact = cs.load_artifact(settings.CASHSCRIPT_ARTIFACT_PATH)
    owner_pkh = hash160(bytes.fromhex(pubkey))
    beneficiary_pkh = validate_p2pkh_address(switch.beneficiary.address, network).payload
    recovery_pkh = (validate_p2pkh_address(switch.recovery_address, network).payload
                    if switch.recovery_address else owner_pkh)
    period, effective = cs.encode_time_period(switch.inactivity_period_seconds)
    spec = cs.ContractSpec(artifact, cs.ContractParams(owner_pkh, beneficiary_pkh, recovery_pkh, period,
                                                      switch.release_amount_sats, settings.MINER_FEE_SATS),
                           network, settings.CONTRACT_ADDRESS_TYPE)
    if ContractInstance.objects.filter(contract_address=spec.address).exists():
        raise Conflict("A contract with identical parameters (same address) already exists.",
                       code="duplicate_contract")
    contract = ContractInstance.objects.create(
        switch=switch, network=network, address_type=spec.address_type, artifact_hash=cs.artifact_hash(artifact),
        owner_pkh=owner_pkh.hex(), beneficiary_pkh=beneficiary_pkh.hex(), recovery_pkh=recovery_pkh.hex(),
        period_encoded=period, effective_period_seconds=effective, amount_sats=switch.release_amount_sats,
        miner_fee_sats=settings.MINER_FEE_SATS, redeem_script_hex=spec.redeem_script.hex(),
        locking_bytecode_hex=spec.locking_bytecode.hex(), contract_address=spec.address)
    switch.status = SwitchConfiguration.Status.AWAITING_FUNDING
    switch.save(update_fields=["status", "updated_at"])
    emit_event(switch.owner, SystemEvent.Type.CONTRACT_CREATED, "Contract address created. Fund it to activate.",
               contract, {"address": contract.contract_address})
    return contract


def _refresh_pending(contract, chain):
    """Settle pending transactions first so the UTXO reconciliation below sees their final state."""
    for tx in contract.transactions.filter(status=Transaction.Status.PENDING):
        try:
            refresh_transaction(tx, chain)
        except NetworkUnavailable:
            raise
        except BlockchainError:
            logger.warning("Could not refresh transaction %s", tx.txid, exc_info=True)  # try again next pass


def sync_contract(contract: ContractInstance, chain=None) -> ContractInstance:
    """Reconcile the cached state from the chain. Raises NetworkUnavailable (state left untouched)."""
    chain = chain or get_chain_provider()
    try:
        _refresh_pending(contract, chain)
        confirmed, all_utxos = confirmed_utxos(chain, contract)
        primary = choose_primary(confirmed)
        block_time = None
        if primary and (contract.utxo_txid, contract.utxo_vout) != (primary.txid, primary.vout):
            block_time = chain.get_block_time(primary.height)
    except BlockchainError as exc:
        ContractInstance.objects.filter(pk=contract.pk).update(last_sync_error=str(exc)[:255])
        raise

    with db_transaction.atomic():
        c = ContractInstance.objects.select_for_update(of=("self",)).select_related("switch__owner").get(pk=contract.pk)
        sw, owner = c.switch, c.switch.owner
        c.last_synced_at, c.last_sync_error = timezone.now(), ""
        spend_in_flight = c.transactions.filter(
            status=Transaction.Status.PENDING,
            tx_type__in=(Transaction.Type.CLAIM, Transaction.Type.RECOVERY, Transaction.Type.CHECK_IN)).exists()
        if confirmed or not all_utxos:
            c.balance_sats = sum(u.value for u in confirmed)
        # else: the old coin is already spent in the mempool and its replacement is unconfirmed;
        # keep the last confirmed balance instead of flashing 0.
        if primary:
            if (c.utxo_txid, c.utxo_vout) != (primary.txid, primary.vout):
                c.utxo_confirmed_at = block_time or chain.get_block_time(primary.height)
            c.utxo_txid, c.utxo_vout, c.utxo_value_sats = primary.txid, primary.vout, primary.value
            c.utxo_height, c.extra_utxo_count = primary.height, len(confirmed) - 1
            if c.status != ContractInstance.Status.FUNDED:
                c.status, c.ever_funded = ContractInstance.Status.FUNDED, True
                emit_event(owner, SystemEvent.Type.FUNDING_CONFIRMED, "Contract funding confirmed on-chain.", c,
                           {"txid": primary.txid, "amount_sats": primary.value}, f"funded:{c.id}:{primary.txid}")
            if sw.status in (SwitchConfiguration.Status.AWAITING_FUNDING, SwitchConfiguration.Status.DEPLETED):
                sw.status = SwitchConfiguration.Status.ACTIVE
                sw.save(update_fields=["status", "updated_at"])
        elif (not all_utxos and c.ever_funded and c.status == ContractInstance.Status.FUNDED
              and not spend_in_flight):
            # nothing left on-chain and no spend still waiting for confirmation: really depleted
            c.status = ContractInstance.Status.DEPLETED
            c.utxo_txid, c.utxo_vout, c.utxo_value_sats, c.utxo_height, c.utxo_confirmed_at = "", None, None, None, None
            c.extra_utxo_count = 0
            if sw.status != SwitchConfiguration.Status.ARCHIVED:
                sw.status = SwitchConfiguration.Status.DEPLETED
                sw.save(update_fields=["status", "updated_at"])
        c.save()
        emit_deadline_events(c)
    return c


def get_balance(contract, chain=None):
    chain = chain or get_chain_provider()
    confirmed, all_utxos = confirmed_utxos(chain, contract)
    confirmed_keys = {(u.txid, u.vout) for u in confirmed}
    return {
        "confirmed_sats": sum(u.value for u in confirmed),
        "unconfirmed_sats": sum(u.value for u in all_utxos if (u.txid, u.vout) not in confirmed_keys),
        "utxos": [{"txid": u.txid, "vout": u.vout, "value_sats": u.value, "height": u.height or None}
                  for u in all_utxos],
        "queried_at": timezone.now(),
    }


def register_funding(contract: ContractInstance, txid: str, user, chain=None):
    chain = chain or get_chain_provider()
    txid = validate_txid(txid)
    info = chain.get_transaction(txid)  # raises TxNotFound
    funding = verify_funding(info, bytes.fromhex(contract.locking_bytecode_hex))
    status = (Transaction.Status.CONFIRMED if funding.confirmations >= settings.MIN_CONFIRMATIONS
              else Transaction.Status.PENDING)
    tx, _ = record_transaction(
        contract, txid, Transaction.Type.FUNDING, to_address=contract.contract_address,
        from_address=sender_address(chain, info, contract.network), amount=funding.amount, raw_hex=info.raw_hex,
        user=user, status=status, confirmations=funding.confirmations, block_time=info.block_time)
    try:
        sync_contract(contract, chain)
    except NetworkUnavailable:
        logger.warning("Funding recorded but sync postponed (network)")
    tx.refresh_from_db()
    return tx


# ------------------------------------------------------------------ owner-signed spends
def build_owner_signing_request(contract, function, chain=None):
    chain = chain or get_chain_provider()
    spec = get_spec(contract)
    utxo = current_confirmed_utxo(chain, contract)
    tx = cs.build_owner_spend_tx(spec, function, utxo.txid, utxo.vout, utxo.value)
    digest = cs.owner_sighash(spec, tx, utxo.value)
    return {
        "function": function,
        "spent_utxo": {"txid": utxo.txid, "vout": utxo.vout, "value_sats": utxo.value},
        "outputs": [{"address": address_from_locking(o.locking_bytecode, contract.network), "value_sats": o.value}
                    for o in tx.outputs],
        "unsigned_tx_hex": tx.serialize().hex(),
        "sighash_hex": digest.hex(),
        "sighash_type": cs.SIGHASH_ALL_FORKID,
        "redeem_script_hex": spec.redeem_script.hex(),
        "instructions": ("Sign sighash_hex with the owner key (Schnorr 64 bytes, or DER ECDSA) and append the "
                         "sighash-type byte 0x41; submit the result as signature_hex."),
    }


def prepare_owner_spend(contract, function, utxo_txid, utxo_vout, signature_hex, owner_pubkey_hex, chain):
    """Rebuild the spend deterministically from chain data (the client never supplies the tx)."""
    spec = get_spec(contract)
    utxo = current_confirmed_utxo(chain, contract)
    if (utxo.txid, utxo.vout) != (utxo_txid, utxo_vout):
        raise Conflict("The contract output changed since the signing request was built; request a new one.",
                       code="stale_utxo")
    try:
        signature = bytes.fromhex(signature_hex)
        pubkey = bytes.fromhex(owner_pubkey_hex)
    except ValueError:
        raise InvalidTransaction("signature_hex must be hexadecimal.")
    tx = cs.build_owner_spend_tx(spec, function, utxo.txid, utxo.vout, utxo.value)
    cs.finalize_owner_spend(spec, tx, function, pubkey, signature)
    cs.validate_covenant(spec, function, tx, utxo.value)
    return spec, tx, utxo
