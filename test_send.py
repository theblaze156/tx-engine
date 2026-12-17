import asyncio
import uuid
from core_engine_termux import CoreEngine, StateStore, TxIntent
from evm_adapters import EthereumAdapter, BaseAdapter

ETH_RPC = "https://ethereum-rpc.publicnode.com"
BASE_RPC = "https://base-rpc.publicnode.com"

async def main():
    print("1. Init")
    store = StateStore()
    engine = CoreEngine(store)
    engine.register(EthereumAdapter(ETH_RPC, store))
    engine.register(BaseAdapter(BASE_RPC, store))

    print("2. RPC check")
    b1 = await engine.adapters["1"].rpc.call("eth_blockNumber", [])
    b2 = await engine.adapters["8453"].rpc.call("eth_blockNumber", [])
    print(f"   ETH block: {int(b1, 16)}")
    print(f"   Base block: {int(b2, 16)}")

    # Твой реальный адрес
    addr = "0x7e3141Ff10DA06d90Cef4DB27b4D024d202bda15"

    tx1 = TxIntent(
        tx_id="eth-" + str(uuid.uuid4())[:6],
        chain_id="1", sender=addr,
        payload={"to": addr, "value": 0, "data": "0x"}
    )
    tx2 = TxIntent(
        tx_id="base-" + str(uuid.uuid4())[:6],
        chain_id="8453", sender=addr,
        payload={"to": addr, "value": 0, "data": "0x"}
    )

    print("3. submit_group")
    ok = await engine.submit_group("g1", [tx1, tx2])
    print(f"   result={ok}")

    print("4. Workers 20s")
    workers = [asyncio.create_task(a.worker_loop()) for a in engine.adapters.values()]
    await asyncio.sleep(20)
    for t in workers:
        t.cancel()
    await asyncio.sleep(0.5)

    print("5. DB")
    for tx in store.load_active("1") + store.load_active("8453"):
        h = tx.tx_hash[:20] + "..." if tx.tx_hash else "None"
        print(f"   [{tx.chain_id}] {tx.tx_id} | {tx.status.value} | {h}")

    print("Done.")

if __name__ == "__main__":
    asyncio.run(main())
