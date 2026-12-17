"""
Production запуск TX Engine с API сервером.
"""
import asyncio
import json
import os
import signal
import sys
import uuid
from aiohttp import web
from core_engine_termux import CoreEngine, StateStore, TxIntent, TxStatus
from evm_adapters import (
    EthereumAdapter, ArbitrumAdapter, BaseAdapter, LocalForkAdapter,
    PolygonAdapter, OptimismAdapter, AvalancheAdapter, BNBAdapter, FantomAdapter
)


def load_config() -> dict:
    """Загружает конфиг из env или файла"""
    config_path = os.environ.get("TX_ENGINE_CONFIG", "config.json")
    if os.path.exists(config_path):
        with open(config_path) as f:
            return json.load(f)
    return {
        "networks": [
            {"type": "ethereum", "rpc": os.environ.get("ETH_RPC", "https://ethereum-rpc.publicnode.com")},
            {"type": "base", "rpc": os.environ.get("BASE_RPC", "https://base-rpc.publicnode.com")},
            {"type": "arbitrum", "rpc": os.environ.get("ARB_RPC", "https://arb1.arbitrum.io/rpc")},
        ],
        "cleanup_interval_sec": 3600,
        "max_active_txs": 1000,
    }


def create_adapter(network: dict, store: StateStore):
    ntype = network["type"].lower()
    rpc = network["rpc"]
    if ntype == "ethereum":
        return EthereumAdapter(rpc, store)
    elif ntype == "base":
        return BaseAdapter(rpc, store)
    elif ntype == "arbitrum":
        return ArbitrumAdapter(rpc, store)
    elif ntype == "polygon":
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
        raise ValueError(f"Unknown network type: {ntype}")


async def cleanup_loop(store: StateStore, interval: int):
    """Периодическая очистка старых записей"""
    import time
    while True:
        await asyncio.sleep(interval)
        cutoff = time.time() - 86400
        deleted = store.cleanup_confirmed(cutoff)
        if deleted:
            print(f"[cleanup] Removed {deleted} old records")


# === API Handlers ===

async def handle_submit_tx(request):
    """POST /tx — принять транзакцию"""
    try:
        data = await request.json()
        
        tx_id = data.get("tx_id", str(uuid.uuid4())[:8])
        chain_id = str(data.get("chain_id", "1"))
        sender = data.get("sender", "0x7e3141Ff10DA06d90Cef4DB27b4D024d202bda15")
        to = data.get("to", sender)
        value = int(data.get("value", 0))
        gas = int(data.get("gas", 21000))
        data_hex = data.get("data", "0x")
        
        tx = TxIntent(
            tx_id=tx_id,
            chain_id=chain_id,
            sender=sender,
            payload={"to": to, "value": value, "data": data_hex, "gas": gas}
        )
        
        engine = request.app["engine"]
        if chain_id in engine.adapters:
            engine.adapters[chain_id].enqueue(tx)
            return web.json_response({
                "status": "queued",
                "tx_id": tx_id,
                "chain_id": chain_id
            })
        else:
            return web.json_response({
                "error": f"Unknown chain_id: {chain_id}"
            }, status=400)
            
    except Exception as e:
        return web.json_response({
            "error": str(e)
        }, status=500)


async def handle_status(request):
    """GET /status — статус движка"""
    engine = request.app["engine"]
    return web.json_response({
        "adapters": list(engine.adapters.keys()),
        "active_txs": sum(len(a.store.load_active(cid)) for cid, a in engine.adapters.items()),
        "status": "running"
    })


async def handle_health(request):
    """GET /health — health check"""
    return web.json_response({"status": "ok"})


async def handle_batch_tx(request):
    """POST /tx/batch — пакетная отправка транзакций"""
    try:
        data = await request.json()
        if not isinstance(data, list):
            return web.json_response({"error": "Expected array"}, status=400)

        engine = request.app["engine"]
        results = []

        for item in data:
            tx_id = item.get("tx_id", str(uuid.uuid4())[:8])
            chain_id = str(item.get("chain_id", "1"))
            sender = item.get("sender", "0x7e3141Ff10DA06d90Cef4DB27b4D024d202bda15")
            to = item.get("to", sender)
            value = int(item.get("value", 0))
            gas = int(item.get("gas", 21000))
            data_hex = item.get("data", "0x")

            tx = TxIntent(
                tx_id=tx_id,
                chain_id=chain_id,
                sender=sender,
                payload={"to": to, "value": value, "data": data_hex, "gas": gas}
            )

            if chain_id in engine.adapters:
                engine.adapters[chain_id].enqueue(tx)
                results.append({"tx_id": tx_id, "status": "queued", "chain_id": chain_id})
            else:
                results.append({"tx_id": tx_id, "status": "error", "error": f"Unknown chain {chain_id}"})

        return web.json_response({"queued": len(results), "results": results})

    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


async def handle_metrics(request):
    """GET /metrics — метрики движка"""
    engine = request.app["engine"]
    store = engine.store

    metrics = {
        "adapters": list(engine.adapters.keys()),
        "total_adapters": len(engine.adapters),
    }

    for chain_id, adapter in engine.adapters.items():
        active = store.load_active(chain_id)
        metrics[f"chain_{chain_id}"] = {
            "active_txs": len(active),
            "statuses": {}
        }
        for tx in active:
            s = tx.status.value
            metrics[f"chain_{chain_id}"]["statuses"][s] =                 metrics[f"chain_{chain_id}"]["statuses"].get(s, 0) + 1

    if engine.pool_metrics:
        metrics["pool_efficiency"] = {
            pid: engine.efficiency_tracker.efficiency(pid)
            for pid in engine.pool_metrics
        } if engine.efficiency_tracker else {}

    return web.json_response(metrics)


async def handle_backup(request):
    """POST /backup — запустить бэкап вручную"""
    try:
        bm = request.app.get("backup_manager")
        if not bm:
            from backup import BackupManager
            bm = BackupManager()
            request.app["backup_manager"] = bm
        result = bm.full_backup()
        return web.json_response({"status": "ok", "backup": result})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


async def handle_backups_list(request):
    """GET /backups — список бэкапов"""
    try:
        from backup import BackupManager
        bm = request.app.get("backup_manager", BackupManager())
        backups = bm.list_backups()
        return web.json_response({"backups": backups})
    except Exception as e:
        return web.json_response({"error": str(e)}, status=500)


def create_api_app(engine: CoreEngine) -> web.Application:
    """Создать API приложение"""
    app = web.Application()
    app["engine"] = engine
    app.router.add_post("/tx", handle_submit_tx)
    app.router.add_get("/status", handle_status)
    app.router.add_get("/health", handle_health)
    app.router.add_post("/tx/batch", handle_batch_tx)
    app.router.add_get("/metrics", handle_metrics)
    app.router.add_post("/backup", handle_backup)
    app.router.add_get("/backups", handle_backups_list)
    return app


async def start_api_server(engine: CoreEngine, host: str = "0.0.0.0", port: int = 8080):
    """Запустить API сервер"""
    app = create_api_app(engine)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    await site.start()
    print(f"API server listening on http://{host}:{port}")


async def main():
    config = load_config()
    store = StateStore()
    engine = CoreEngine(store)

    print("=== TX Engine Production ===")
    print(f"Networks: {len(config['networks'])}")

    for net in config["networks"]:
        try:
            adapter = create_adapter(net, store)
            engine.register(adapter)
            print(f"  + {net['type']:12s} -> chain {adapter.chain_id}")
        except Exception as e:
            print(f"  ! {net['type']:12s} FAILED: {e}")

    # Cleanup фоновая задача
    cleanup_task = asyncio.create_task(
        cleanup_loop(store, config.get("cleanup_interval_sec", 3600))
    )

    # Запустить API сервер в фоне
    api_task = asyncio.create_task(start_api_server(engine))

    # Graceful shutdown
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(
            sig, lambda: asyncio.create_task(shutdown(engine, store))
        )

    print(f"\nRunning {len(engine.adapters)} adapters...")
    print("API: http://localhost:8080")
    print("Press Ctrl+C to stop\n")

    try:
        await engine.run()
    except asyncio.CancelledError:
        pass
    finally:
        cleanup_task.cancel()
        api_task.cancel()


async def shutdown(engine: CoreEngine, store: StateStore):
    print("\nShutting down...")
    for adapter in engine.adapters.values():
        adapter.paused = True
    await asyncio.sleep(2)
    print("Done.")
    # Не вызываем sys.exit — даём asyncio завершиться корректно


if __name__ == "__main__":
    asyncio.run(main())
