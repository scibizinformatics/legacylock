"""Exceptions raised by the blockchain integration layer (no Django imports)."""


class BlockchainError(Exception):
    code = "blockchain_error"


class InvalidAddress(BlockchainError):
    code = "invalid_address"


class InvalidTransaction(BlockchainError):
    code = "invalid_transaction"


class TxNotFound(BlockchainError):
    code = "transaction_not_found"


class ArtifactError(BlockchainError):
    code = "artifact_error"


class ContractRuleViolation(BlockchainError):
    """A transaction would violate the contract's spending conditions."""

    code = "contract_rule_violation"


class InsufficientFunds(BlockchainError):
    code = "insufficient_funds"


class NetworkUnavailable(BlockchainError):
    code = "network_unavailable"


class ChainRpcError(BlockchainError):
    code = "chain_rpc_error"


class BroadcastRejected(BlockchainError):
    code = "broadcast_rejected"


class NotYetEligible(ContractRuleViolation):
    """Node rejected the spend because the relative time-lock has not matured."""

    code = "not_yet_claimable"


class UtxoAlreadySpent(ContractRuleViolation):
    code = "utxo_already_spent"
