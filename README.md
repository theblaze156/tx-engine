# TX Engine

One API call. 8 EVM chains. Automatic routing.

Send batch transactions across Ethereum, Base, Arbitrum, Polygon, Optimism, Avalanche, BNB, and Fantom through a single HTTP endpoint.

## Quick Start

```bash
pip install aiohttp
export ETH_PRIVATE_KEY=your_key_here
python3 run.py &

curl -X POST http://localhost:8080/tx/batch \
  -H "Content-Type: application/json" \
  -d '[{"chain_id": "8453", "to": "0x...", "value": 1000000000000000}]'
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| /tx | POST | Single transaction |
| /tx/batch | POST | Batch across chains |
| /status | GET | Engine status |
| /metrics | GET | Per-chain metrics |
| /health | GET | Health check |
| /backup | POST | Manual backup |
| /backups | GET | List backups |

## Features

- 8 EVM chains out of the box
- ProfitNet scoring (gas + L1 cost + MEV risk + retry cost)
- Geometric fee progression on retry
- Exponential backoff with jitter
- SQLite WAL database with indexing
- Automatic hourly backup
- EIP-1559 fee estimation with legacy fallback
- EIP-7702 smart account nonce handling

## Requirements

- Python 3.11+
- aiohttp
- Foundry (cast) for transaction signing

## License

MIT
