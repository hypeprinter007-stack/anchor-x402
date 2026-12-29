"""OpenAI Agents SDK + x402 with a fail-closed Anchor payment guard.

Same compliance-agent shape as agent.py, but the paying x402 client has a
PaymentGuard installed. Every payment is screened by Anchor at the pre-payment
hook, capped, then optionally allowlist/budget checked — before a signature is
created.

The screen is paid by a separate x402 client (same wallet), so screening a
payment can never recurse into the guard.

Dry run (no keys, no network, no funds):

    python agent_guarded.py --dry-run

Real run (needs OPENAI_API_KEY and a funded Base wallet):

    export OPENAI_API_KEY=sk-...
    export BASE_PRIVATE_KEY=0x...
    python agent_guarded.py 0x...<wallet>
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys

from x402.client import x402Client
from x402.http.clients.httpx import x402HttpxClient
from x402.mechanisms.evm.exact.client import ExactEvmScheme
from x402.mechanisms.evm.signers import EthAccountSigner

# Allow running the script directly from this directory.
sys.path.insert(
    0,
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
)

from middleware.policy import PaymentGuard, PaymentPolicy

ANCHOR_X402 = "https://api.anchor-x402.com"
BASE_NETWORK = "eip155:8453"
DEFAULT_MAX_ATOMIC = 5_000_000  # 5 USDC on a 6-decimal asset


def _build_client(private_key: str) -> x402Client:
    from eth_account import Account

    account = Account.from_key(private_key)
    client = x402Client()
    client.register(BASE_NETWORK, ExactEvmScheme(EthAccountSigner(account)))
    return client


def _make_screen(paying_private_key: str):
    """Return an async screen that pays the $0.005 call with its own client."""
    screen_client = _build_client(paying_private_key)

    async def screen(pay_to: str) -> dict:
        async with x402HttpxClient(screen_client) as http:
            response = await http.post(
                f"{ANCHOR_X402}/v1/screen", json={"wallet": pay_to}
            )
            response.raise_for_status()
            return response.json()

    return screen


def _build_guard(private_key: str, max_atomic: int) -> PaymentGuard:
    return PaymentGuard(
        _make_screen(private_key),
        PaymentPolicy(max_amount_atomic=max_atomic),
    )


async def _run_guarded_agent(wallet: str, max_atomic: int) -> None:
    from agents import Agent, Runner, function_tool
    import hashlib

    private_key = os.environ.get("BASE_PRIVATE_KEY")
    if not private_key:
        raise SystemExit("BASE_PRIVATE_KEY env var required (0x-prefixed)")

    paying_client = _build_client(private_key)
    guard = _build_guard(private_key, max_atomic)
    paying_client.on_before_payment_creation(guard)

    @function_tool
    async def screen_wallet(wallet: str) -> dict:
        """Screen a wallet for sanctions and address reputation (~$0.005)."""
        async with x402HttpxClient(paying_client) as http:
            response = await http.get(f"{ANCHOR_X402}/v1/screen?wallet={wallet}")
            response.raise_for_status()
            return response.json()

    @function_tool
    async def anchor_hash(hex_hash: str, note: str | None = None) -> dict:
        """Anchor a 32-byte hash to Base + Solana (~$0.005)."""
        body = {"hash": hex_hash, "note": note} if note else {"hash": hex_hash}
        async with x402HttpxClient(paying_client) as http:
            response = await http.post(f"{ANCHOR_X402}/v1/anchor", json=body)
            response.raise_for_status()
            return response.json()

    @function_tool
    def sha256_of(data: str) -> str:
        """SHA-256 of a UTF-8 string. Free, client-side."""
        return hashlib.sha256(data.encode("utf-8")).hexdigest()

    agent = Agent(
        name="Guarded Compliance Agent",
        instructions=(
            "You vet wallet addresses for sanctions risk. For each address: "
            "(1) call screen_wallet; (2) if the verdict is not allow, stop and "
            "report it; (3) otherwise compute a SHA-256 and anchor the verdict "
            "with anchor_hash. Every payment is pre-screened by the guard; a "
            "blocked payment aborts before signature creation."
        ),
        tools=[screen_wallet, sha256_of, anchor_hash],
    )

    result = await Runner.run(agent, f"Vet this wallet: {wallet}")
    print(result.final_output)


def dry_run() -> None:
    """Exercise the guard policy with a fake screen. No keys, no network."""
    import asyncio

    async def allow(pay_to: str) -> dict:
        return {"recommendation": "allow", "risk_score": 0}

    async def block(pay_to: str) -> dict:
        return {"recommendation": "block", "risk_score": 100}

    class Req:
        pay_to = "0xRecipient"
        amount = "100000"
        network = "eip155:8453"
        asset = "usdc"

    class Ctx:
        selected_requirements = Req()
        payment_required = None

    async def main() -> None:
        capped = PaymentGuard(allow, PaymentPolicy(max_amount_atomic=250_000))
        print("allow under cap ->", await capped(Ctx()))
        over = PaymentGuard(allow, PaymentPolicy(max_amount_atomic=50_000))
        print("over cap ->", (await over(Ctx())).reason)
        blocked = PaymentGuard(block, PaymentPolicy(max_amount_atomic=1_000_000))
        print("blocked ->", (await blocked(Ctx())).reason)

    asyncio.run(main())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wallet", nargs="?", help="wallet address to vet")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="run the guard policy with a fake screen; no keys or network",
    )
    parser.add_argument(
        "--max-atomic",
        type=int,
        default=DEFAULT_MAX_ATOMIC,
        help="per-send cap in atomic units (default 5000000 = 5 USDC)",
    )
    args = parser.parse_args()

    if args.dry_run:
        dry_run()
        return
    if not args.wallet:
        parser.print_usage(sys.stderr)
        sys.exit(2)
    asyncio.run(_run_guarded_agent(args.wallet, args.max_atomic))


if __name__ == "__main__":
    main()
