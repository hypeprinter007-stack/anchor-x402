"""Anchor payment-policy middleware for x402 clients.

The guard runs before a payment signature is created. It screens the exact
payTo and amount from the selected 402 requirement, then applies the wallet
owner's local rules. Anything ambiguous fails closed.
"""

from .policy import (
    InMemoryBudget,
    PaymentGuard,
    PaymentPolicy,
)

__all__ = ["InMemoryBudget", "PaymentGuard", "PaymentPolicy"]
