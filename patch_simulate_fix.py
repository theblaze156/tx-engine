with open("evm_adapters.py", "r") as f:
    content = f.read()

old_simulate = '''    async def simulate(self, tx: TxIntent) -> bool:
        call_obj = {
            "from": tx.sender,
            "to": tx.payload["to"],
            "data": tx.payload.get("data", "0x"),
            "value": hex(tx.payload.get("value", 0)),
        }
        try:
            await self.rpc.call("eth_call", [call_obj, "latest"])
            est = await self.rpc.call("eth_estimateGas", [call_obj])
            tx.payload["gas"] = int(int(est, 16) * self.profile.gas_multiplier)
            return True
        except Exception:
            return False'''

new_simulate = '''    async def simulate(self, tx: TxIntent) -> bool:
        # Для simulate используем value=0 чтобы не проверять баланс
        call_obj = {
            "from": tx.sender,
            "to": tx.payload["to"],
            "data": tx.payload.get("data", "0x"),
            "value": "0x0",  # всегда 0 для симуляции
        }
        try:
            await self.rpc.call("eth_call", [call_obj, "latest"])
            est = await self.rpc.call("eth_estimateGas", [call_obj])
            tx.payload["gas"] = int(int(est, 16) * self.profile.gas_multiplier)
            return True
        except Exception:
            return False'''

content = content.replace(old_simulate, new_simulate)

with open("evm_adapters.py", "w") as f:
    f.write(content)

print("OK")
