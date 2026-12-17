# Contributing to TX Engine

Thanks for improving TX Engine. Bug reports, docs fixes and focused pull requests are welcome.

## Development setup

```bash
git clone https://github.com/theblaze156/tx-engine.git
cd tx-engine
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest
```

Copy `.env.example` to `.env` and add a test private key plus RPC endpoints. Never commit `.env`, private keys or database files.

## Running tests

```bash
pytest -q tests
```

CI runs the same command on every push and pull request. Keep unit tests offline; live RPC checks belong in a separate manual script.

## Pull request checklist

- Keep changes small and focused on one problem.
- Add or update a test for behavior changes.
- Run `pytest -q tests` locally before opening the PR.
- Update `README.md` when you add or change an API endpoint.
- Never log private keys, signed raw transactions or auth headers.
- Use clear commit messages, for example `feat: add bridge route adapter` or `fix: retry on RPC timeout`.

## Adding a new EVM chain

1. Add the chain profile in `evm_adapters.py`.
2. Register it in `run.py` (`create_adapter`) and `config.json`.
3. Add the default RPC variable to `.env.example`.
4. Update the endpoint/feature table in `README.md`.

## Reporting issues

Open a GitHub issue with the chain, endpoint, request payload (redact keys), expected result and actual response.
