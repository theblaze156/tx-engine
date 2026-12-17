with open("run.py", "r") as f:
    content = f.read()

# Добавить импорты
old_import = """from evm_adapters import (
    EthereumAdapter, ArbitrumAdapter, BaseAdapter, LocalForkAdapter
)"""

new_import = """from evm_adapters import (
    EthereumAdapter, ArbitrumAdapter, BaseAdapter, LocalForkAdapter,
    PolygonAdapter, OptimismAdapter, AvalancheAdapter, BNBAdapter, FantomAdapter
)"""

content = content.replace(old_import, new_import)

# Добавить в create_adapter
old_create = '''    elif ntype == "localfork":
        chain_id = network.get("chain_id", "31337")
        return LocalForkAdapter(rpc, chain_id, store)
    else:
        raise ValueError(f"Unknown network type: {ntype}")'''

new_create = '''    elif ntype == "polygon":
        return PolygonAdapter(rpc, store)
    elif ntype == "optimism":
        return OptimismAdapter(rpc, store)
    elif ntype == "avalanche":
        return AvalancheAdapter(rpc, store)
    elif ntype == "bnb":
        return BNBAdapter(rpc, store)
    elif ntype == "fantom":
        return FantomAdapter(rpc, store)
    elif ntype == "localfork":
        chain_id = network.get("chain_id", "31337")
        return LocalForkAdapter(rpc, chain_id, store)
    else:
        raise ValueError(f"Unknown network type: {ntype}")'''

content = content.replace(old_create, new_create)

with open("run.py", "w") as f:
    f.write(content)

print("OK")
