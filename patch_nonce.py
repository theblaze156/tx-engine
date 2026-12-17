import re

with open("evm_adapters.py", "r") as f:
    content = f.read()

old_nonce = '''class NonceManager:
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
            return n'''

new_nonce = '''class NonceManager:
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

    async def acquire_with_retry(self, sender: str) -> int:
        """Для smart accounts с EIP-7702 — retry с увеличенным nonce"""
        nonce = await self.acquire(sender)
        for _ in range(3):
            try:
                await self.rpc.call(
                    "eth_call",
                    [{"from": sender, "to": sender, "value": "0x0"}, "latest"]
                )
                return nonce
            except Exception:
                async with self._lock:
                    k = sender.lower()
                    self._local[k] = self._local.get(k, 0) + 1
                    nonce = self._local[k]
                await asyncio.sleep(0.5)
        return nonce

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
            return n'''

content = content.replace(old_nonce, new_nonce)

# Заменить вызов acquire на acquire_with_retry в submit
content = content.replace(
    "nonce = await self.nonces.acquire(tx.sender)",
    "nonce = await self.nonces.acquire_with_retry(tx.sender)"
)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
