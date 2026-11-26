#!/usr/bin/env python3
"""Pay one anchor-x402 call in USDC on Arc, settled by Circle's Facilitator Service.

    .venv/bin/python scripts/arc_demo.py [wallet-to-screen]

An agent screens a wallet before paying it: POST /v1/screen ($0.005). The first
request gets HTTP 402 with the price; the client signs an EIP-3009 USDC
authorization for the Arc option only and resends; anchor verifies and settles
it through Circle, then returns the verdict. The buyer is our pulse wallet
(0x7818…74c5), so this is a real payment from a wallet we control.
"""
from __future__ import annotations

import base64
import json
import sys

import boto3
import requests

API = "https://api.anchor-x402.com"
ARC = "eip155:5042"
EXPLORER = "https://explorer.arc.io/tx/"
LAZARUS = "0x098b716b8aaf21512996dc57eb0615e2383e2f96"  # OFAC SDN, Lazarus Group


def main() -> None:
    wallet = sys.argv[1] if len(sys.argv) > 1 else LAZARUS
    body = {"wallet": wallet}

    print(f"1. POST {API}/v1/screen without payment")
    challenge = requests.post(f"{API}/v1/screen", json=body, timeout=30)
    required = json.loads(base64.b64decode(challenge.headers["payment-required"]))
    arc = next(a for a in required["accepts"] if a["network"] == ARC)
    print(f"   HTTP {challenge.status_code}: pay {int(arc['amount']) / 1e6} USDC on Arc "
          f"(asset {arc['asset']}) to {arc['payTo']}")

    from eth_account import Account
    from x402.client import x402ClientSync
    from x402.http.clients.requests import x402_requests
    from x402.mechanisms.evm.exact import register_exact_evm_client
    from x402.mechanisms.evm.signers import EthAccountSigner

    key = json.loads(boto3.client("secretsmanager", region_name="us-east-1").get_secret_value(
        SecretId="risk-investigator/acp-pulse-client")["SecretString"])["ACP_AGENT_PRIVATE_KEY"]
    account = Account.from_key(key)
    client = x402ClientSync()
    register_exact_evm_client(client, EthAccountSigner(account), networks=ARC)  # Arc only

    print(f"2. Sign a USDC authorization as {account.address} and resend")
    paid = x402_requests(client).post(f"{API}/v1/screen", json=body, timeout=60)
    settlement = json.loads(base64.b64decode(paid.headers["payment-response"]))
    print(f"   HTTP {paid.status_code}, settled by Circle on {settlement['network']}")
    print(f"   {EXPLORER}{settlement['transaction']}")

    result = paid.json()
    print(f"3. {wallet}: {result['recommendation']} (sanctioned: {result['sanctions_match']}, "
          f"lists: {', '.join(result['sanctioned_lists']) or 'none'}, risk {result['risk_score']}/100)")


if __name__ == "__main__":
    main()
