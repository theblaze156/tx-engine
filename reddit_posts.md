# Reddit Posts

## Post A — r/ethdev

**Flair:** Showcase

**Title:** I built an open-source multi-chain batch sender in Python (8 EVM chains, one API)

**Body:**
I got tired of writing one-off payout scripts per chain, so I built TX Engine: a small Python/aiohttp service that accepts one JSON batch and queues transactions across Ethereum, Base, Arbitrum, Polygon, Optimism, Avalanche, BNB and Fantom.

Under the hood it has per-chain nonce management, EIP-1559 fee estimation with legacy fallback, ProfitNet scoring (gas + L1 + MEV + retry cost), geometric fee bumps on retry, SQLite WAL persistence and backup/RPC-failure handling.

API: `POST /tx/batch`, `GET /status`, `GET /metrics`, `POST /backup`. MIT licensed, 5 unit tests, Dockerfile included.

Repo: https://github.com/theblaze156/tx-engine

What chain or retry feature would you add next? Feedback welcome.

## Post B — r/ethereum

**Title:** Open-sourced a simple way to batch payouts across 8 EVM chains

**Body:**
Multi-chain payouts still break in the boring places: nonces, gas spikes, RPC rate limits and confirmation tracking. I built TX Engine to make that last mile simpler.

You send one JSON batch to one HTTP endpoint. TX Engine routes it across Ethereum, Base, Arbitrum, Polygon, Optimism, Avalanche, BNB and Fantom, with fee scoring, capped retry bumps, per-transfer tx hashes, metrics and backups.

It is open source (MIT), runs with Docker, and includes a live request/response demo. No token, no platform fee — just gas and your RPC.

GitHub: https://github.com/theblaze156/tx-engine

If you run contributor payouts, rewards or airdrops, try the demo and tell me what is missing.

## Post C — r/webdev

**Title:** One HTTP API for multi-chain crypto payouts (open-source side project)

**Body:**
I built TX Engine as a backend service for teams that need to send crypto payouts without integrating a separate wallet/RPC stack for every chain.

It exposes simple JSON endpoints: `POST /tx/batch` to queue transfers, `GET /status` and `GET /metrics` to inspect the queue, plus backup endpoints. It is Python + aiohttp, stores state in SQLite WAL, supports 8 EVM networks, and ships with Docker and a static demo page.

The frontend angle: you can wire a payout dashboard or internal tool to one API instead of eight chain-specific scripts.

Repo: https://github.com/theblaze156/tx-engine

What would you want in the API before using it in production?
