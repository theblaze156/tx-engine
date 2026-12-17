import re

with open("evm_adapters.py", "r") as f:
    content = f.read()

new_signer = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]
    rpc_url = tx.get("rpc_url", os.environ.get("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com"))

    cmd = [
        "cast", "mktx",
        tx["to"],
        tx.get("data", "0x"),
        "--value", str(tx.get("value", 0)),
        "--nonce", str(tx["nonce"]),
        "--gas-limit", str(tx["gas"]),
        "--chain", str(chain_id),
        "--rpc-url", rpc_url,
        "--private-key", pk,
    ]

    if "maxFeePerGas" in tx:
        cmd += [
            "--gas-price", str(tx["maxFeePerGas"]),
            "--priority-gas-price", str(tx["maxPriorityFeePerGas"]),
        ]
    else:
        cmd += ["--legacy", "--gas-price", str(tx["gasPrice"])]

    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"cast mktx failed: {p.stderr.strip()}")
    return p.stdout.strip().splitlines()[-1]'''

pattern = r'def cast_signer\(tx: dict, chain_id: int\) -> str:.*?return subprocess\.check_output\(cmd, text=True\)\.strip\(\)'
content = re.sub(pattern, new_signer, content, flags=re.DOTALL)

# Добавить rpc_url в submit()
old_submit_line = 'signed = await asyncio.to_thread(\n            self.signer_fn, raw_tx, int(self.profile.chain_id)\n        )'
new_submit_line = 'raw_tx["rpc_url"] = self.profile.rpc_url\n        signed = await asyncio.to_thread(\n            self.signer_fn, raw_tx, int(self.profile.chain_id)\n        )'
content = content.replace(old_submit_line, new_submit_line)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
