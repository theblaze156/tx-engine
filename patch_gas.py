with open("evm_adapters.py", "r") as f:
    content = f.read()

old = '''    if "maxFeePerGas" in tx:
        cmd += [
            "--gas-price", str(tx["maxFeePerGas"]),
            "--priority-gas-price", str(tx["maxPriorityFeePerGas"]),
        ]
    else:
        cmd += ["--legacy", "--gas-price", str(tx["gasPrice"])]'''

new = '''    if "maxFeePerGas" in tx:
        cmd += [
            "--gas-price", str(tx["maxFeePerGas"]),
            "--priority-gas-price", str(tx["maxPriorityFeePerGas"]),
        ]
    elif "gasPrice" in tx:
        cmd += ["--legacy", "--gas-price", str(tx["gasPrice"])]
    else:
        cmd += ["--gas-price", str(int(1e9))]'''

content = content.replace(old, new)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
