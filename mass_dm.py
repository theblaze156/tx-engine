#!/usr/bin/env python3
"""Generate personalized multi-chain DM messages from accounts.txt.

Usage:
    python3 mass_dm.py
    python3 mass_dm.py --accounts accounts.txt --output output/dm_queue.json

accounts.txt format (pipe-separated, comments with # allowed):
    handle|name|protocol|chains|hook|channel|profile_url
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_ACCOUNTS = BASE_DIR / "accounts.txt"
DEFAULT_OUTPUT = BASE_DIR / "output" / "dm_queue.json"


def parse_accounts(path: Path) -> list[dict[str, str]]:
    accounts: list[dict[str, str]] = []
    if not path.exists():
        raise FileNotFoundError(f"accounts file not found: {path}")

    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split("|", 6)]
        if len(parts) != 7:
            raise ValueError(
                f"{path.name}:{line_no}: expected 7 pipe-separated fields, got {len(parts)}"
            )
        handle, name, protocol, chains, hook, channel, profile_url = parts
        if not handle or not protocol:
            raise ValueError(f"{path.name}:{line_no}: handle and protocol are required")
        accounts.append(
            {
                "handle": handle,
                "name": name or handle,
                "protocol": protocol,
                "chains": chains or "multiple EVM chains",
                "hook": hook,
                "channel": channel or "X",
                "profile_url": profile_url,
            }
        )
    return accounts


def build_message(account: dict[str, str]) -> str:
    hook = account["hook"].strip().rstrip(".")
    protocol = account["protocol"]
    chains = account["chains"]
    # Always exactly 3 sentences: hook, diagnostic question, clear CTA.
    return (
        f"Saw {hook}. "
        f"When {protocol} runs payouts or reward batches across {chains}, "
        f"is your team still handling one network at a time? "
        f"I built TX Engine, an open-source API that sends one JSON batch across "
        f"8 EVM chains with per-transfer tx hashes and automatic RPC failover, "
        f"and I can run a 3-transfer test for {protocol} today."
    )


def generate_queue(accounts: list[dict[str, str]]) -> dict:
    items = []
    for idx, acc in enumerate(accounts, 1):
        items.append(
            {
                "id": idx,
                "handle": acc["handle"],
                "name": acc["name"],
                "protocol": acc["protocol"],
                "chains": acc["chains"],
                "channel": acc["channel"],
                "profile_url": acc["profile_url"],
                "message": build_message(acc),
                "status": "queued",
            }
        )
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(items),
        "messages": items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build personalized DM queue for TX Engine outreach.")
    parser.add_argument("--accounts", type=Path, default=DEFAULT_ACCOUNTS, help="pipe-separated accounts file")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="output JSON path")
    args = parser.parse_args()

    accounts = parse_accounts(args.accounts)
    queue = generate_queue(accounts)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(queue, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Queued {queue['count']} personalized DMs -> {args.output}")


if __name__ == "__main__":
    main()
