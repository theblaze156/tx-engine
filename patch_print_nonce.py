with open("evm_adapters.py", "r") as f:
    content = f.read()

# Найти cast_signer и добавить print
old = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]
    rpc = tx.get("rpc_url", "https://ethereum-rpc.publicnode.com")

    nonce = tx.get("nonce", 0)'''

new = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]
    rpc = tx.get("rpc_url", "https://ethereum-rpc.publicnode.com")

    nonce = tx.get("nonce", 0)
    print(f"    [cast_signer] chain={chain_id} nonce={nonce} rpc={rpc[:30]}...")'''

content = content.replace(old, new)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
