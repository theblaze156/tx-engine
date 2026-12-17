with open("evm_adapters.py", "r") as f:
    content = f.read()

# 1. cast_signer должен использовать nonce из tx, а не 0
old_signer = '''    cmd = [
        "cast", "mktx",
        tx["to"],
        tx.get("data", "0x"),
        "--value", str(tx.get("value", 0)),
        "--nonce", str(tx["nonce"]),
        "--gas-limit", str(tx["gas"]),
        "--chain", str(chain_id),
        "--rpc-url", rpc,
        "--private-key", pk,
    ]'''

new_signer = '''    nonce = tx.get("nonce", 0)
    cmd = [
        "cast", "mktx",
        tx["to"],
        tx.get("data", "0x"),
        "--value", str(tx.get("value", 0)),
        "--nonce", str(nonce),
        "--gas-limit", str(tx["gas"]),
        "--chain", str(chain_id),
        "--rpc-url", rpc,
        "--private-key", pk,
    ]'''

content = content.replace(old_signer, new_signer)

# 2. В submit() добавить fallback на on-chain nonce если acquire вернул 0
old_submit = '''        nonce = tx.payload.get("nonce")
        if nonce is None:
            nonce = await self.nonces.acquire_with_retry(tx.sender)
            tx.payload["nonce"] = nonce'''

new_submit = '''        nonce = tx.payload.get("nonce")
        if nonce is None:
            try:
                nonce = await self.nonces.acquire_with_retry(tx.sender)
            except Exception:
                # Fallback: прямой запрос к RPC
                chain_n = int(
                    await self.rpc.call(
                        "eth_getTransactionCount", [tx.sender, "pending"]
                    ), 16
                )
                nonce = chain_n if chain_n > 0 else 1
            tx.payload["nonce"] = nonce'''

content = content.replace(old_submit, new_submit)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
