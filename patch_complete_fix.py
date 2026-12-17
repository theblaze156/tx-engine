# 1. Фикс ETH_PRIVATE_KEY — всегда из файла
with open("evm_adapters.py", "r") as f:
    content = f.read()

old_key_load = '''def cast_signer(tx: dict, chain_id: int) -> str:
    # Загрузить ключ из env или файла
    pk = os.environ.get("ETH_PRIVATE_KEY")
    if not pk:
        # Попробовать загрузить из файла
        key_file = os.path.expanduser("~/.eth_private_key")
        if os.path.exists(key_file):
            with open(key_file) as f:
                pk = f.read().strip()
        else:
            raise RuntimeError("ETH_PRIVATE_KEY not set and ~/.eth_private_key not found")'''

new_key_load = '''def cast_signer(tx: dict, chain_id: int) -> str:
    # Загрузить ключ из файла (надёжнее чем env в фоновых процессах)
    key_file = os.path.expanduser("~/.eth_private_key")
    if os.path.exists(key_file):
        with open(key_file) as f:
            pk = f.read().strip()
    else:
        pk = os.environ.get("ETH_PRIVATE_KEY", "")
        if not pk:
            raise RuntimeError("ETH_PRIVATE_KEY not set and ~/.eth_private_key not found")'''

content = content.replace(old_key_load, new_key_load)

# 2. Фикс fee — увеличить базовую цену для Base
old_fee = '''class FeeEstimator:
    def __init__(self, rpc: KeepAliveRPC, eip1559: bool = True):
        self.rpc = rpc
        self.eip1559 = eip1559

    async def estimate(self, bump: float = 1.0) -> Dict[str, int]:
        base = int(await self.rpc.call("eth_gasPrice", []), 16)
        if not self.eip1559:
            return {"gasPrice": int(base * bump)}
        try:
            prio = int(
                await self.rpc.call("eth_maxPriorityFeePerGas", []), 16
            )
        except Exception:
            prio = 1_000_000_000
        max_prio = int(prio * bump)
        return {
            "maxFeePerGas": int(base * 2 * bump) + max_prio,
            "maxPriorityFeePerGas": max_prio,
        }'''

new_fee = '''class FeeEstimator:
    def __init__(self, rpc: KeepAliveRPC, eip1559: bool = True, min_fee_wei: int = 0):
        self.rpc = rpc
        self.eip1559 = eip1559
        self.min_fee_wei = min_fee_wei

    async def estimate(self, bump: float = 1.0) -> Dict[str, int]:
        base = int(await self.rpc.call("eth_gasPrice", []), 16)
        
        # Гарантировать минимальную цену если задана
        if self.min_fee_wei > 0:
            base = max(base, self.min_fee_wei)
        
        if not self.eip1559:
            return {"gasPrice": int(base * bump)}
        try:
            prio = int(
                await self.rpc.call("eth_maxPriorityFeePerGas", []), 16
            )
        except Exception:
            prio = 1_000_000_000
        max_prio = int(prio * bump)
        
        # Для Base и других L2 использовать минимальную цену 0.01 gwei
        min_prio = 10_000_000  # 0.01 gwei
        max_prio = max(max_prio, min_prio)
        
        return {
            "maxFeePerGas": int(base * 2 * bump) + max_prio,
            "maxPriorityFeePerGas": max_prio,
        }'''

content = content.replace(old_fee, new_fee)

# 3. Увеличить min_fee для Base адаптера
old_base_init = '''class BaseAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore,
                 signer=cast_signer):
        super().__init__(
            EVMChainProfile("Base", "8453", rpc_url, 1, 1.2),
            PoolConfig(512, 4, 1.0, 1.5),
            store, signer,
        )'''

new_base_init = '''class BaseAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore,
                 signer=cast_signer):
        super().__init__(
            EVMChainProfile("Base", "8453", rpc_url, 1, 1.2),
            PoolConfig(512, 4, 1.0, 1.5),
            store, signer,
        )
        # Установить минимальную цену для Base (L2)
        self.fees.min_fee_wei = 10_000_000  # 0.01 gwei'''

content = content.replace(old_base_init, new_base_init)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
