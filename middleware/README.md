# Anchor payment middleware

A pre-payment guard for x402 clients. It screens the exact recipient the client
selected, then applies the wallet owner's local rules, before any signature is
created. If anything is ambiguous, the payment is aborted.

This is a reference implementation in this repository. It is not published as a
separate package yet.

## What it protects

The guard runs at the pre-payment hook, which is the last point where the
payment can be rejected before a signature exists. It reads the requirement the
client actually selected, so the recipient and amount checked are the ones that
will be signed.

It does not move funds and it does not replace your own compliance process. It
adds one Anchor screen call ($0.005 USDC) per payment.

## Wired into an x402 client

```python
import asyncio

from anchor_safe_pay import screen as anchor_screen
from middleware import InMemoryBudget, PaymentGuard, PaymentPolicy

def anchor_screen_factory(fetch, **kwargs):
    async def screen(pay_to: str) -> dict:
        # Run the blocking x402 client call off the event loop.
        return await asyncio.to_thread(anchor_screen, pay_to, fetch=fetch, **kwargs)
    return screen

# `fetch` is an x402-capable POST that settles the $0.005 screen.
# Use a different fetch from the one that pays, or screening recurses.
guard = PaymentGuard(
    anchor_screen_factory(fetch, timeout=4.0),
    PaymentPolicy(
        max_amount_atomic=5_000_000,              # 5 USDC on 6-decimal assets
        allowed_recipients=frozenset({"0xMerchant"}),  # or None to allow any
        budget=InMemoryBudget(limit=10_000_000),       # 10 USDC per window
        budget_key="agent-42",                          # one guard per agent/wallet
    ),
)

client.on_before_payment_creation(guard)
```

The hook receives the client's `PaymentCreationContext`. The guard extracts
`selected_requirements.pay_to` and its atomic amount, so a changed challenge
cannot slip past the check.

## Checks, in order

| Check | Abort reason | Runs the screen? |
|---|---|---|
| Requirement or amount missing | `invalid_request` | no |
| Amount above `max_amount_atomic` | `exceeds_cap` | no |
| Payee not in `allowed_recipients` | `recipient_not_allowed` | no |
| Verdict is block/review/partial | `flagged_recipient` | yes |
| Screen call fails | `screen_unavailable` | n/a |
| Budget exhausted | `budget_exceeded` | yes, after screen |
| Unrecognised verdict | `unrecognised_verdict` | yes |

Amounts are atomic units. A decimal amount is rejected as `invalid_request`
rather than guessing an asset's decimals.

`partial: true` with `allow` is treated as `review` and held. An incomplete
reputation check must not be reported as a clean bill of health.

## Fail-closed defaults

- Screen failure blocks (`on_error="block"`). Set `on_error="allow"` only when
  Anchor downtime must never pause payments, and accept that you are unscreened.
- Unknown recommendations block.
- Missing payTo or amount blocks.
- The budget is checked only after the recipient passes, so blocked payments do
  not spend budget.

## Budget scope

`InMemoryBudget` is per process and per `budget_key`. For a long-running agent
process that is usually enough. For serverless or multi-worker deployments each
instance would otherwise get its own budget; use a shared store (Redis,
DynamoDB, database) behind the same `Budget` interface.

Create one guard per agent/wallet if you need separate budgets. The guard does
not know which wallet is paying.

## Integration map

The guard is a pre-payment hook, so it attaches to whatever x402 client the
agent framework uses:

| Client / framework | Hook |
|---|---|
| `@x402` Python | `on_before_payment_creation` (verified here) |
| `@x402` JavaScript | `onBeforePaymentCreation` |
| elizaOS plugin-wallet | `onBeforePayment` |
| faremeter | `payerChooser` (throw to abort) |
| qntx/r402 | `before_payment_creation` |
| OpenAI Agents SDK, LangChain, etc. | no separate hook; wire into the x402 client or HTTP transport the framework uses |

Agent frameworks do not each need their own adapter. The adapter belongs to the
payment client; the framework only decides which client to construct.

## Tests

    PYTHONPATH=. .venv/bin/python -m unittest discover -s middleware/tests -v

13 tests cover allow/block/review/partial, caps, allowlists, budget refusal,
screen failures, missing fields, V1 amounts, and real `PaymentCreationContext`
objects from x402 2.9.0. No test signs or pays anything.

## Known limits

- One screen per payment. There is no cache, so repeated payments to the same
  address cost $0.005 each.
- Screening does not detect address-poisoning look-alikes; see the trust notes
  for the exact coverage of `/v1/screen`.
- This is not a rate limiter, a swap router, or a substitute for transaction
  simulation.
