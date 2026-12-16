"""Uniform error body: {"error": {"code", "message", "details"}}."""
import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

from blockchain import errors as bc

logger = logging.getLogger(__name__)

STATUS = [
    (bc.InvalidAddress, 400), (bc.InvalidTransaction, 400), (bc.TxNotFound, 404),
    (bc.ContractRuleViolation, 409), (bc.InsufficientFunds, 409), (bc.NetworkUnavailable, 503),
    (bc.BroadcastRejected, 422), (bc.ChainRpcError, 502), (bc.ArtifactError, 500),
]


def api_exception_handler(exc, context):
    if isinstance(exc, bc.BlockchainError):
        code = next((s for c, s in STATUS if isinstance(exc, c)), 500)
        message = str(exc)
        if code == 500:
            logger.error("Blockchain configuration error: %s", exc)
            message = "Internal blockchain configuration error."
        return Response({"error": {"code": exc.code, "message": message}}, status=code)
    response = drf_handler(exc, context)
    if response is None:
        return None
    details = response.data
    if isinstance(details, dict) and "detail" in details:
        message = str(details["detail"])
    else:
        message = "Validation failed." if response.status_code == 400 else "Request failed."
    codes = exc.get_codes() if hasattr(exc, "get_codes") else None
    code = codes if isinstance(codes, str) else (getattr(exc, "default_code", None) or "error")
    if code == "invalid":
        code = "validation_error"
    response.data = {"error": {"code": str(code), "message": message,
                              "details": getattr(exc, "extra", None) or details}}
    return response
