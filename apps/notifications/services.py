from .models import SystemEvent


def emit_event(owner, event_type, message, contract=None, payload=None, dedupe_key=None):
    """Create an event; when dedupe_key is given the same event is never created twice."""
    defaults = {"owner": owner, "contract": contract, "event_type": event_type,
                "message": message[:300], "payload": payload or {}}
    if dedupe_key:
        event, _ = SystemEvent.objects.get_or_create(dedupe_key=dedupe_key, defaults=defaults)
        return event
    return SystemEvent.objects.create(**defaults)


def emit_deadline_events(contract):
    """Emit once per contract-UTXO epoch when the deadline is near / passed."""
    if not contract.utxo_txid:
        return
    epoch = f"{contract.id}:{contract.utxo_txid}:{contract.utxo_vout}"
    state = contract.activity_state()
    owner = contract.switch.owner
    if state == "approaching_expiration":
        emit_event(owner, SystemEvent.Type.DEADLINE_APPROACHING, "Inactivity deadline is approaching. Check in soon.",
                   contract, {"deadline_at": contract.deadline_at.isoformat()}, f"approaching:{epoch}")
    elif state == "inactive":
        emit_event(owner, SystemEvent.Type.INACTIVITY_EXPIRED,
                   "The inactivity period has elapsed; the beneficiary may claim.", contract,
                   {"deadline_at": contract.deadline_at.isoformat()}, f"expired:{epoch}")
