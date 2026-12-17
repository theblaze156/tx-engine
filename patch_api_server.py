with open("run.py", "r") as f:
    content = f.read()

# Добавить импорт aiohttp и API handler
old_import = '''import asyncio
import json
import os
import signal
import sys
from core_engine_termux import CoreEngine, StateStore, TxIntent, TxStatus
from evm_adapters import (
    EthereumAdapter, ArbitrumAdapter, BaseAdapter, LocalForkAdapter
)'''

new_import = '''import asyncio
import json
import os
import signal
import sys
import uuid
from aiohttp import web
from core_engine_termux import CoreEngine, StateStore, TxIntent, TxStatus
from evm_adapters import (
    EthereumAdapter, ArbitrumAdapter, BaseAdapter, LocalForkAdapter
)'''

content = content.replace(old_import, new_import)

# Добавить API handler перед main()
old_main = '''async def main():'''

new_main = '''async def handle_submit_tx(request):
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
        
        # Добавить в очередь через engine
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


def create_api_app(engine: CoreEngine) -> web.Application:
    """Создать API приложение"""
    app = web.Application()
    app["engine"] = engine
    app.router.add_post("/tx", handle_submit_tx)
    app.router.add_get("/status", handle_status)
    app.router.add_get("/health", handle_health)
    return app


async def start_api_server(engine: CoreEngine, host: str = "0.0.0.0", port: int = 8080):
    """Запустить API сервер"""
    app = create_api_app(engine)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    await site.start()
    print(f"API server listening on http://{host}:{port}")


async def main():'''

content = content.replace(old_main, new_main)

# Запустить API сервер вместе с engine
old_run = '''    print(f"\\nRunning {len(engine.adapters)} adapters...")
    print("Press Ctrl+C to stop\\n")

    try:
        await engine.run()'''

new_run = '''    print(f"\\nRunning {len(engine.adapters)} adapters...")
    
    # Запустить API сервер в фоне
    api_task = asyncio.create_task(start_api_server(engine))
    
    print("Press Ctrl+C to stop\\n")

    try:
        await engine.run()'''

content = content.replace(old_run, new_run)

with open("run.py", "w") as f:
    f.write(content)

print("OK")
