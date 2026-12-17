# Fiverr Gig — TX Engine

## Gig Title (max 80 chars)

**Variant A (live):** `I will batch send crypto payouts across 8 EVM chains via API`  
**Variant B:** `I will build a multi chain batch sender for EVM token payouts`  
**Variant C:** `I will automate multi chain crypto payouts with one API`

## Category and Subcategory

- **Category:** Programming & Tech
- **Subcategory:** Blockchain Development

## Pricing

| Tier | Price | What's included | Delivery | Revisions |
|---|---:|---|---:|---:|
| **Basic** | **$50** | 1 EVM chain, up to 20 transfers, TX Engine API setup, dry-run, 1 live batch, tx hash report | 2 days | 1 |
| **Standard** | **$150** | Up to 3 EVM chains, up to 100 transfers, deployment, RPC failover config, 2 live batches, tx hash report, handover notes | 4 days | 2 |
| **Premium** | **$300** | All 8 EVM chains, up to 500 transfers, Docker/server deployment, metrics + backup setup, 3 live batches, full handover, 7 days support | 7 days | 3 |

## Gig Description (max 1200 chars)

Need to send tokens or ETH to many wallets across several EVM chains without juggling 8 dashboards, RPCs and nonces? I will set up TX Engine for your project and run your first multi-chain batch.

TX Engine is my open-source Python API (MIT) that sends one JSON batch to Ethereum, Base, Arbitrum, Polygon, Optimism, Avalanche, BNB and Fantom, with EIP-1559 fee estimation, retry logic, automatic RPC failover, SQLite logging and per-transfer tx hashes.

You get:
- TX Engine deployed locally or on your server
- Wallet/RPC configuration and dry-run
- First live batch executed and verified on-chain
- Tx hash report and short handover doc

Built for DAOs, DeFi teams, NFT launches, payment gateways and Web3 agencies. Source: github.com/theblaze156/tx-engine

Message me with your chains and number of recipients.

## FAQ

1. **Do I need to share my private key?**  
   Best practice is a dedicated hot wallet with only the gas/payout budget. The key goes into `.env` or `.eth_private_key` on your machine; never paste it into chat.

2. **Which chains are supported?**  
   Ethereum, Base, Arbitrum, Polygon, Optimism, Avalanche, BNB and Fantom. A custom EVM chain can be added as a paid extra.

3. **Can TX Engine send ERC-20 tokens as well as native ETH?**  
   Yes. Native transfers work out of the box; ERC-20 payouts use the token contract and transfer calldata in the batch payload.

4. **What happens if a transaction fails or an RPC goes down?**  
   TX Engine retries with backoff, bumps fees geometrically, falls back to a backup RPC and keeps a tx hash/status log for every transfer.

5. **Can you integrate it into my app or dashboard?**  
   Yes. The API is HTTP/JSON and ships with Docker. Basic endpoint integration is included in Premium; custom frontend/app work is quoted as a custom offer.

## Requirements From Client

To start, please send:

1. Project name and payout use case.
2. Target chain(s).
3. Token contract address (or native ETH) and amount per recipient.
4. Recipient list in CSV/JSON: `address,amount`.
5. Dedicated hot wallet address and small gas budget.
6. Preferred RPC endpoints or API keys (optional; public RPCs work for testing).
7. Whether you want dry-run first and your preferred time window.

## Tags (5)

`multichain`, `batch transfer`, `crypto payout`, `evm`, `web3 api`
