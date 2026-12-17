with open("evm_adapters.py", "r") as f:
    content = f.read()

# 1. В submit() всегда брать nonce из payload или получать on-chain
old_submit = '''    async def submit(self, tx: TxIntent) -> str:
        nonce = tx.payload.get("nonce")
        if nonce is None:
            nonce = await self.nonces.acquire_with_retry(tx.sender)
            tx.payload["nonce"] = nonce'''

new_submit = '''    async def submit(self, tx: TxIntent) -> str:
        # Всегда получать свежий nonce from chain для smart accounts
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

# 2. В cast_signer убедиться что nonce передаётся из tx
old_signer_call = '''        raw_tx = {
            "chainId": int(self.profile.chain_id),
            "nonce": nonce,
            "to": tx.payload["to"],'''

new_signer_call = '''        raw_tx = {
            "chainId": int(self.profile.chain_id),
            "nonce": tx.payload["nonce"],  # Явно из payload
            "to": tx.payload["to"],'''

content = content.replace(old_signer_call, new_signer_call)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
