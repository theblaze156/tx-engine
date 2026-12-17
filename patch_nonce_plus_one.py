with open("evm_adapters.py", "r") as f:
    content = f.read()

old = '''    async def submit(self, tx: TxIntent) -> str:
        # ВСЕГДА получать свежий nonce с ончейна для smart accounts
        try:
            chain_n = int(
                await self.rpc.call(
                    "eth_getTransactionCount", [tx.sender, "pending"]
                ), 16
            )
            nonce = chain_n
            print(f"  [{self.chain_id}] submit: on-chain nonce={nonce}")
        except Exception as e:
            # Fallback к локальному менеджеру
            nonce = tx.payload.get("nonce", 0)
            print(f"  [{self.chain_id}] submit: fallback nonce={nonce} (error: {e})")
        
        tx.payload["nonce"] = nonce'''

new = '''    async def submit(self, tx: TxIntent) -> str:
        # Для EIP-7702 smart accounts: on-chain nonce + 1
        try:
            chain_n = int(
                await self.rpc.call(
                    "eth_getTransactionCount", [tx.sender, "pending"]
                ), 16
            )
            nonce = chain_n + 1  # +1 для delegated accounts
            print(f"  [{self.chain_id}] submit: on-chain nonce={chain_n}, using={nonce}")
        except Exception as e:
            # Fallback к локальному менеджеру
            nonce = tx.payload.get("nonce", 0) + 1
            print(f"  [{self.chain_id}] submit: fallback nonce={nonce} (error: {e})")
        
        tx.payload["nonce"] = nonce'''

content = content.replace(old, new)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
