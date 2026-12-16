"""Periodic monitoring. Works with Celery (beat) or via `manage.py run_monitor` from cron."""
import logging

from blockchain.errors import NetworkUnavailable

logger = logging.getLogger(__name__)


def run_monitor_pass():
    from .models import ContractInstance
    from .services import sync_contract
    from blockchain.bch_service import get_chain_provider
    chain, ok, failed = get_chain_provider(), 0, 0
    for contract in ContractInstance.objects.select_related("switch__owner"):
        try:
            sync_contract(contract, chain)
            ok += 1
        except NetworkUnavailable:
            logger.warning("Chain unreachable; stopping this pass")
            failed += 1
            break
        except Exception:  # noqa: BLE001 - one bad contract must not stop the pass
            logger.exception("Sync failed for contract %s", contract.pk)
            failed += 1
    return {"synced": ok, "failed": failed}


try:
    from celery import shared_task

    @shared_task(name="apps.contracts.tasks.sync_all_contracts")
    def sync_all_contracts():
        return run_monitor_pass()
except ImportError:  # Celery not installed
    pass
