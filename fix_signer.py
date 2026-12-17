# Быстрый патч для evm_adapters.py

old = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]
    cmd = [
        "cast", "mktx",
        tx["to"],
        "--data", tx.get("data", "0x"),
        "--value", str(tx.get("value", 0)),
        "--nonce", str(tx["nonce"]),
        "--gas-limit", str(tx["gas"]),
        "--chain", str(chain_id),
        "--private-key", pk,
    ]
    if "maxFeePerGas" in tx:
        cmd += [
            "--gas-price", str(tx["maxFeePerGas"]),
            "--priority-gas-price", str(tx["maxPriorityFeePerGas"]),
        ]
    else:
        cmd += ["--legacy", "--gas-price", str(tx["gasPrice"])]

    result = subprocess.check_output(
        cmd, text=True, stderr=subprocess.PIPE
    )
    return result.strip()'''

new = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]
    
    # Новый синтаксис cast mktx для Foundry 2024+
    cmd = [
        "cast", "mktx",
        tx["to"],  # позиционный TO
        "--value", str(tx.get("value", 0)),
        "--nonce", str(tx["nonce"]),
        "--gas-limit", str(tx["gas"]),
        "--chain", str(chain_id),
        "--private-key", pk,
    ]
    
    # Данные передаём через -- с явным указанием
    data = tx.get("data", "0x")
    if data and data != "0x":
        cmd += ["--", data]
    
    # Fees
    if "maxFeePerGas" in tx:
        cmd += [
            "--gas-price", str(tx["maxFeePerGas"]),
            "--priority-gas-price", str(tx["maxPriorityFeePerGas"]),
        ]
    else:
        cmd += ["--legacy", "--gas-price", str(tx["gasPrice"])]

    result = subprocess.check_output(
        cmd, text=True, stderr=subprocess.PIPE
    )
    return result.strip()'''

with open("evm_adapters.py", "r") as f:
    content = f.read()

content = content.replace(old, new)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("✓ cast_signer обновлён")
