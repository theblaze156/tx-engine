with open("evm_adapters.py", "r") as f:
    content = f.read()

old_signer = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]
    rpc = tx.get("rpc_url", "https://ethereum-rpc.publicnode.com")

    cmd = [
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

new_signer = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]
    rpc = tx.get("rpc_url", "https://ethereum-rpc.publicnode.com")
    
    # Debug: показать какой nonce приходит
    print(f"  [cast_signer] chain={chain_id} nonce={tx.get('nonce')} to={tx['to'][:10]}...")

    cmd = [
        "cast", "mktx",
        tx["to"],
        tx.get("data", "0x"),
        "--value", str(tx.get("value", 0)),
        "--nonce", str(tx.get("nonce", 0)),
        "--gas-limit", str(tx["gas"]),
        "--chain", str(chain_id),
        "--rpc-url", rpc,
        "--private-key", pk,
    ]'''

content = content.replace(old_signer, new_signer)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
