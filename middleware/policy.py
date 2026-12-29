"""Fail-closed payment policy for x402 pre-payment hooks.

The guard plugs into a client's ``on_before_payment_creation`` hook. It reads
the exact requirement the client selected, so the amount and recipient cannot
drift between the policy check and the signature.

Order of checks (cheapest and most local first):

1. Extract the selected requirement; reject malformed requests.
2. Enforce the per-send amount cap.
3. Enforce an optional recipient allowlist.
4. Screen the recipient with Anchor (default: block review and block).
5. Consume the optional cumulative budget.

Screening errors and unrecognised verdicts block by default. Set
``on_error="allow"`` only when Anchor downtime must never pause payments.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from x402.schemas.hooks import AbortResult

__all__ = [
    "Budget",
    "InMemoryBudget",
    "PaymentGuard",
    "PaymentPolicy",
    "Screen",
]


class Screen(Protocol):
    async def __call__(self, pay_to: str) -> dict: ...


@runtime_checkable
class Budget(Protocol):
    async def consume(self, key: str, amount: int) -> bool:
        """Reserve *amount* under *key*. False when the budget is exhausted."""


class InMemoryBudget:
    """Fixed-window budget in a single process.

    Sufficient for a long-running agent process. Serverless and multi-worker
    deployments need a shared store (Redis, DynamoDB, database) because each
    instance otherwise gets its own budget.

    ``consume`` is atomic within the process and reserves the amount only when
    the full amount fits in the window.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: int = 86_400,
        clock=time.time,
    ) -> None:
        if limit < 0:
            raise ValueError("limit must be non-negative")
        self.limit = limit
        self.window_seconds = window_seconds
        self._clock = clock
        self._entries: dict[str, list[tuple[float, int]]] = {}
        self._lock = asyncio.Lock()

    async def consume(self, key: str, amount: int) -> bool:
        async with self._lock:
            now = self._clock()
            cutoff = now - self.window_seconds
            entries = [(t, a) for t, a in self._entries.get(key, []) if t >= cutoff]
            used = sum(a for _, a in entries)
            if used + amount > self.limit:
                self._entries[key] = entries
                return False
            entries.append((now, amount))
            self._entries[key] = entries
            return True


@dataclass(frozen=True)
class PaymentPolicy:
    """Local rules applied after the recipient passes Anchor screening."""

    block_on: tuple[str, ...] = ("block", "review")
    max_amount_atomic: int | None = None
    allowed_recipients: frozenset[str] | None = None
    budget: Budget | None = None
    budget_key: str = "default"
    on_error: str = "block"  # "block" or "allow"
    screen_timeout: float = 5.0

    def __post_init__(self) -> None:
        if self.on_error not in ("block", "allow"):
            raise ValueError("on_error must be 'block' or 'allow'")
        if self.max_amount_atomic is not None and self.max_amount_atomic < 0:
            raise ValueError("max_amount_atomic must be non-negative")
        if self.screen_timeout <= 0:
            raise ValueError("screen_timeout must be positive")


@dataclass(frozen=True)
class _Intent:
    pay_to: str
    amount: int
    network: str
    asset: str


def _requirement(context):
    req = getattr(context, "selected_requirements", None)
    if req is None:
        # Tolerate clients that pass the raw 402 and let us choose the first
        # requirement; the real client should have selected one.
        accepts = getattr(getattr(context, "payment_required", None), "accepts", None)
        if accepts:
            req = accepts[0]
    if req is None:
        raise ValueError("missing payment requirements")
    return req


def _intent(context) -> _Intent:
    req = _requirement(context)
    pay_to = getattr(req, "pay_to", None) or getattr(req, "payTo", None)
    if not pay_to:
        raise ValueError("missing pay_to")
    raw = getattr(req, "amount", None)
    if raw is None:
        raw = getattr(req, "max_amount_required", None)
    if raw is None:
        raise ValueError("missing amount")
    text = str(raw)
    # x402 amounts are atomic units. Reject decimals rather than guessing an
    # asset's decimals, which would silently mis-price the cap.
    if not text.isdigit():
        raise ValueError("amount is not atomic units")
    return _Intent(
        pay_to=str(pay_to),
        amount=int(text),
        network=str(getattr(req, "network", "") or ""),
        asset=str(getattr(req, "asset", "") or ""),
    )


def _abort(reason: str) -> AbortResult:
    return AbortResult(reason=reason)


class PaymentGuard:
    """Pre-payment hook that combines screening with local policy."""

    def __init__(
        self,
        screen: Screen,
        policy: PaymentPolicy | None = None,
    ) -> None:
        self._screen = screen
        self._policy = policy or PaymentPolicy()

    @property
    def policy(self) -> PaymentPolicy:
        return self._policy

    async def __call__(self, context) -> AbortResult | None:
        policy = self._policy
        try:
            intent = _intent(context)
        except ValueError:
            return _abort("invalid_request")

        if (
            policy.max_amount_atomic is not None
            and intent.amount > policy.max_amount_atomic
        ):
            return _abort("exceeds_cap")

        if (
            policy.allowed_recipients is not None
            and intent.pay_to not in policy.allowed_recipients
        ):
            return _abort("recipient_not_allowed")

        try:
            verdict = await asyncio.wait_for(
                self._screen(intent.pay_to), timeout=policy.screen_timeout
            )
        except Exception:
            if policy.on_error == "allow":
                return None
            return _abort("screen_unavailable")

        if not isinstance(verdict, dict):
            if policy.on_error == "allow":
                return None
            return _abort("screen_unavailable")

        recommendation = str(verdict.get("recommendation", "")).lower()
        if verdict.get("partial") and recommendation == "allow":
            # Reputation coverage was incomplete. Never describe a partial
            # check as a clean bill of health.
            recommendation = "review"

        if recommendation in policy.block_on:
            return _abort("flagged_recipient")
        if recommendation != "allow":
            if policy.on_error == "allow":
                return None
            return _abort("unrecognised_verdict")

        if policy.budget is not None:
            try:
                allowed = await policy.budget.consume(policy.budget_key, intent.amount)
            except Exception:
                if policy.on_error == "allow":
                    return None
                return _abort("budget_unavailable")
            if not allowed:
                return _abort("budget_exceeded")

        return None
