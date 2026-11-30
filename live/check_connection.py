"""Read-only check of the Coinbase Advanced API key. Places NO orders and moves no money.

Run it yourself after putting the key in .env:
    .\\.venv\\Scripts\\python.exe live\\check_connection.py

It makes two authenticated calls, both read-only:
  1. key permissions  -> must be: view yes, trade yes, transfer NO
  2. account balances -> shows what the live script would start from

The key and secret are never printed or logged.
"""

import os
import sys
from pathlib import Path

from coinbase.rest import RESTClient  # official Coinbase SDK (signs each request for us)
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent  # project root
load_dotenv(ROOT / ".env")  # read .env into environment variables


def make_client():
    """Build the Coinbase client from .env. Shared by every live script."""
    key = os.getenv("COINBASE_API_KEY")
    secret = os.getenv("COINBASE_API_SECRET")
    if not key or not secret:
        sys.exit("COINBASE_API_KEY or COINBASE_API_SECRET is empty in .env")
    # The secret is several lines long. If .env stored the line breaks as the two
    # characters "\n", turn them back into real line breaks so the signing works.
    secret = secret.replace("\\n", "\n")
    return RESTClient(api_key=key, api_secret=secret, timeout=30)


def diagnose():
    """Describe the SHAPE of the key and secret without showing them, and check the PC clock.

    Makes one public call (Coinbase server time). No authenticated call, no orders.
    """
    import time
    import requests

    key = os.getenv("COINBASE_API_KEY") or ""
    secret = (os.getenv("COINBASE_API_SECRET") or "").replace("\\n", "\n")
    # Only facts about the shape are printed below: lengths and yes/no answers, never the values.
    print(f"Key:    {len(key)} characters | starts with 'organizations/': {key.startswith('organizations/')} | "
          f"contains '/apiKeys/': {'/apiKeys/' in key} | looks like a bare ID (36 chars with dashes): "
          f"{len(key) == 36 and key.count('-') == 4}")
    print(f"Key:    spaces or quotes left inside: {key != key.strip() or chr(34) in key or chr(39) in key}")
    is_pem = secret.lstrip().startswith("-----BEGIN")
    print(f"Secret: {len(secret)} characters | {secret.count(chr(10)) + 1} lines | PEM format: {is_pem} | "
          f"ends with an END line: {secret.strip().endswith('-----')}")
    if is_pem:
        print(f"Secret: header is 'EC PRIVATE KEY': {'BEGIN EC PRIVATE KEY' in secret}")
    # Coinbase rejects a signed request whose timestamp is in its future, so a fast PC clock gives a 401
    server = int(requests.get("https://api.coinbase.com/api/v3/brokerage/time", timeout=30).json()["epochSeconds"])
    skew = int(time.time()) - server
    print(f"Clock:  this PC is {skew:+d} seconds from Coinbase's clock (should be within a few seconds)")


def main():
    if "--diagnose" in sys.argv:  # shape check only; see diagnose() above
        diagnose()
        return
    client = make_client()

    # ---- call 1: what is this key allowed to do? ----
    perms = client.get_api_key_permissions()
    print(f"Key permissions: view={perms.can_view} | trade={perms.can_trade} | transfer={perms.can_transfer}")
    if perms.can_transfer:
        # A key that can transfer could move money out of the account if it ever leaked
        sys.exit("STOP: this key can transfer funds. Delete it on Coinbase and make a new one "
                 "with View and Trade only.")
    if not perms.can_view:
        sys.exit("STOP: this key cannot view balances. Make a new key with View and Trade.")
    if not perms.can_trade:
        print("Note: this key cannot trade. That is fine for this check, but the live script will need Trade.")

    # ---- call 2: balances (only the non-zero ones are shown) ----
    accounts = client.get_accounts(limit=250).to_dict().get("accounts", [])
    print("Balances available to trade:")
    shown = 0
    for acc in accounts:
        amount = float(acc["available_balance"]["value"])
        if amount > 0:
            print(f"  {acc['currency']:<8} {amount:.8f}")
            shown += 1
    if shown == 0:
        print("  (none: the account is empty)")
    print("CONNECTION OK. No orders were placed.")


if __name__ == "__main__":
    main()
