"""Startup configuration checks (run by `manage.py check`, runserver and test)."""
from pathlib import Path

from django.conf import settings
from django.core.checks import Error, Warning, register

from blockchain.address_validator import NETWORK_PREFIX


@register()
def check_bch_settings(app_configs, **kwargs):
    problems = []
    if settings.BCH_NETWORK not in NETWORK_PREFIX:
        problems.append(Error(f"BCH_NETWORK '{settings.BCH_NETWORK}' is not supported.",
                              hint=f"Use one of: {', '.join(NETWORK_PREFIX)}.", id="dms.E001"))
    if not 512 <= settings.MIN_INACTIVITY_SECONDS <= settings.MAX_INACTIVITY_SECONDS:
        problems.append(Error("MIN_INACTIVITY_SECONDS must be between 512 and the contract maximum "
                              f"({settings.MAX_INACTIVITY_SECONDS}).", id="dms.E002"))
    if settings.CONTRACT_ADDRESS_TYPE not in ("p2sh32", "p2sh20"):
        problems.append(Error("CONTRACT_ADDRESS_TYPE must be p2sh32 or p2sh20.", id="dms.E003"))
    if not Path(settings.CASHSCRIPT_ARTIFACT_PATH).is_file():
        problems.append(Warning(f"Compiled contract artifact not found at {settings.CASHSCRIPT_ARTIFACT_PATH}.",
                                hint="Obtain the compiled artifact JSON from the contracts branch; deploy and claim "
                                     "requests will fail until it exists.", id="dms.W001"))
    if not settings.DEBUG and not settings.ELECTRUM_VERIFY_TLS:
        problems.append(Warning("ELECTRUM_VERIFY_TLS is off outside DEBUG: chain data could be spoofed.",
                                id="dms.W002"))
    if settings.MINER_FEE_SATS < 500:
        problems.append(Warning("MINER_FEE_SATS is below 500; spending transactions (~400 bytes) may fall "
                                "under the minimum relay fee.", id="dms.W003"))
    return problems
