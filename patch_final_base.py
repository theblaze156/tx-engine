with open("evm_adapters.py", "r") as f:
    content = f.read()

old_submit = '''    async def submit(self, tx: TxIntent) -> str:
        nonce = tx.payload.get("nonce")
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

new_submit = '''    async def submit(self, tx: TxIntent) -> str:
        # ВСЕГДА получать свежий nonce с ончейна для smart accounts
        try:
            chain_n = int(
                await self.rpc.call(
                    "eth_getTransactionCount", [tx.sender, "pending"]
                ), 16
            )
            nonce = chain_n
        except Exception:
            # Fallback к локальному менеджеру
            nonce = tx.payload.get("nonce", 0)
        
        tx.payload["nonce"] = nonce'''

content = content.replace(old_submit, new_submit)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
