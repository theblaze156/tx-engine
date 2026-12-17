import asyncio, os, subprocess
from dataclasses import dataclass
from typing import Callable, Dict
from core_engine_termux import (
    KeepAliveRPC, NetworkAdapter, PoolConfig,
    StateStore, TxIntent, TxStatus
)


@dataclass(slots=True)
class EVMChainProfile:
    name: str
    chain_id: str
    rpc_url: str
    confirmations: int = 1
    gas_multiplier: float = 1.2
    priority_bump_pct: float = 1.2
    supports_eip1559: bool = True


class NonceManager:
    def __init__(self, rpc: KeepAliveRPC):
        self.rpc = rpc
        self._local: Dict[str, int] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, sender: str) -> int:
        async with self._lock:
            k = sender.lower()
            chain_n = int(
                await self.rpc.call(
                    "eth_getTransactionCount", [sender, "pending"]
                ), 16
            )
            n = max(chain_n, self._local.get(k, 0))
            self._local[k] = n + 1
            return n

    async def release(self, sender: str, nonce: int) -> None:
        async with self._lock:
            k = sender.lower()
            if self._local.get(k, 0) <= nonce + 1:
                self._local[k] = nonce

    async def resync(self, sender: str) -> int:
        async with self._lock:
            n = int(
                await self.rpc.call(
                    "eth_getTransactionCount", [sender, "pending"]
                ), 16
            )
            self._local[sender.lower()] = n
            return n


class FeeEstimator:
    def __init__(self, rpc: KeepAliveRPC, eip1559: bool = True, min_fee_wei: int = 0):
        self.rpc = rpc
        self.eip1559 = eip1559
        self.min_fee_wei = min_fee_wei

    async def estimate(self, bump: float = 1.0) -> Dict[str, int]:
        base = int(await self.rpc.call("eth_gasPrice", []), 16)
        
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
        
        min_prio = 10_000_000  # 0.01 gwei
        max_prio = max(max_prio, min_prio)
        
        return {
            "maxFeePerGas": int(base * 2 * bump) + max_prio,
            "maxPriorityFeePerGas": max_prio,
        }


class BaseEVMAdapter(NetworkAdapter):
    def __init__(
        self,
        profile: EVMChainProfile,
        config: PoolConfig,
        store: StateStore,
        signer_fn: Callable[[dict, int], str],
    ):
        super().__init__(profile.chain_id, profile.rpc_url, config, store)
        self.profile = profile
        self.signer_fn = signer_fn
        self.nonces = NonceManager(self.rpc)
        self.fees = FeeEstimator(self.rpc, profile.supports_eip1559)

    async def simulate(self, tx: TxIntent) -> bool:
        call_obj = {
            "from": tx.sender,
            "to": tx.payload["to"],
            "data": tx.payload.get("data", "0x"),
            "value": "0x0",
        }
        try:
            await self.rpc.call("eth_call", [call_obj, "latest"])
            est = await self.rpc.call("eth_estimateGas", [call_obj])
            tx.payload["gas"] = int(int(est, 16) * self.profile.gas_multiplier)
            return True
        except Exception:
            return False

    async def submit(self, tx: TxIntent) -> str:
        # Всегда получать свежий nonce с ончейна
        try:
            chain_n = int(
                await self.rpc.call(
                    "eth_getTransactionCount", [tx.sender, "pending"]
                ), 16
            )
            nonce = chain_n + 1
        except Exception:
            nonce = tx.payload.get("nonce", 0) + 1
        
        tx.payload["nonce"] = nonce
        
        # Fee bump с геометрической прогрессией
        bump = self.profile.priority_bump_pct ** tx.retries
        
        fees = await self.fees.estimate(bump)

        raw_tx = {
            "chainId": int(self.profile.chain_id),
            "nonce": nonce,
            "to": tx.payload["to"],
            "value": tx.payload.get("value", 0),
            "data": tx.payload.get("data", "0x"),
            "gas": tx.payload.get("gas", 250_000),
            "rpc_url": self.profile.rpc_url,
            **fees,
        }
        signed = await asyncio.to_thread(
            self.signer_fn, raw_tx, int(self.profile.chain_id)
        )
        return await self.rpc.call("eth_sendRawTransaction", [signed])

    async def poll_status(self, tx_hash: str) -> TxStatus:
        rec = await self.rpc.call(
            "eth_getTransactionReceipt", [tx_hash]
        )
        if not rec:
            return TxStatus.SUBMITTED
        if rec.get("status") != "0x1":
            return TxStatus.FAILED
        if self.profile.confirmations <= 1:
            return TxStatus.CONFIRMED

        block_num = rec.get("blockNumber")
        if not block_num or block_num == "0x0":
            return TxStatus.SUBMITTED

        latest = int(await self.rpc.call("eth_blockNumber", []), 16)
        tx_block = int(block_num, 16)
        confs = latest - tx_block + 1

        return (TxStatus.CONFIRMED
                if confs >= self.profile.confirmations
                else TxStatus.SUBMITTED)


def cast_signer(tx: dict, chain_id: int) -> str:
    # Загрузить ключ из файла
    key_file = os.path.expanduser("~/.eth_private_key")
    if os.path.exists(key_file):
        with open(key_file) as f:
            pk = f.read().strip()
    else:
        pk = os.environ.get("ETH_PRIVATE_KEY", "")
        if not pk:
            raise RuntimeError("ETH_PRIVATE_KEY not set and ~/.eth_private_key not found")
    
    rpc = tx.get("rpc_url", "https://ethereum-rpc.publicnode.com")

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
    ]

    if "maxFeePerGas" in tx:
        cmd += [
            "--gas-price", str(tx["maxFeePerGas"]),
            "--priority-gas-price", str(tx["maxPriorityFeePerGas"]),
        ]
    elif "gasPrice" in tx:
        cmd += ["--legacy", "--gas-price", str(tx["gasPrice"])]
    else:
        cmd += ["--gas-price", str(int(1e9))]

    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"cast mktx failed: {p.stderr.strip()}")
    return p.stdout.strip().splitlines()[-1]


class EthereumAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore,
                 signer=cast_signer):
        super().__init__(
            EVMChainProfile("Ethereum", "1", rpc_url, 2, 1.2),
            PoolConfig(256, 4, 1.5, 4.0),
            store, signer,
        )


class ArbitrumAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore,
                 signer=cast_signer):
        super().__init__(
            EVMChainProfile("Arbitrum", "42161", rpc_url, 1, 1.25),
            PoolConfig(512, 5, 1.0, 1.0),
            store, signer,
        )


class BaseAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore,
                 signer=cast_signer):
        super().__init__(
            EVMChainProfile("Base", "8453", rpc_url, 1, 1.2),
            PoolConfig(512, 4, 1.0, 1.5),
            store, signer,
        )
        self.fees.min_fee_wei = 10_000_000


class LocalForkAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, chain_id: str,
                 store: StateStore, signer=cast_signer):
        super().__init__(
            EVMChainProfile("LocalFork", chain_id, rpc_url, 1, 1.1),
            PoolConfig(128, 2, 0.5, 0.3),
            store, signer,
        )


class PolygonAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore, signer=cast_signer):
        super().__init__(
            EVMChainProfile("Polygon", "137", rpc_url, 3, 1.3),
            PoolConfig(512, 5, 1.0, 1.5),
            store, signer,
        )


class OptimismAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore, signer=cast_signer):
        super().__init__(
            EVMChainProfile("Optimism", "10", rpc_url, 1, 1.2),
            PoolConfig(512, 4, 1.0, 1.5),
            store, signer,
        )


class AvalancheAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore, signer=cast_signer):
        super().__init__(
            EVMChainProfile("Avalanche", "43114", rpc_url, 2, 1.3),
            PoolConfig(256, 4, 1.5, 2.0),
            store, signer,
        )


class BNBAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore, signer=cast_signer):
        super().__init__(
            EVMChainProfile("BNB", "56", rpc_url, 3, 1.2),
            PoolConfig(512, 5, 1.0, 2.0),
            store, signer,
        )


class FantomAdapter(BaseEVMAdapter):
    def __init__(self, rpc_url: str, store: StateStore, signer=cast_signer):
        super().__init__(
            EVMChainProfile("Fantom", "250", rpc_url, 1, 1.15),
            PoolConfig(256, 3, 1.0, 1.0),
            store, signer,
        )
