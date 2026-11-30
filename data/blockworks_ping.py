"""Check that the Blockworks key works, using the /query/ping endpoint (1 request).

Run:
    python data/blockworks_ping.py          -> DRY RUN
    python data/blockworks_ping.py --real   -> one real call
"""

import os
import sys

from dotenv import load_dotenv

from api_helper import ApiClient

load_dotenv()

key = os.getenv("BLOCKWORKS_API_KEY")
if not key:
    raise SystemExit("BLOCKWORKS_API_KEY is empty in .env")

client = ApiClient(source="blockworks", max_calls=1, dry_run="--real" not in sys.argv)
# Header name from docs.blockworks.com/getting-started/authentication
data = client.get("https://api.blockworks.com/query/ping", headers={"X-Blockworks-API-Key": key})
if data is not None:
    print("Response:", data)  # expect {'error': None, 'data': {'message': 'pong'}}
client.summary()
