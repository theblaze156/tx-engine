with open("run.py", "r") as f:
    content = f.read()

# Добавить batch endpoint
old_health = '''async def handle_health(request):
    """GET /health — health check"""
    return web.json_response({"status": "ok"})'''

new_health = '''async def handle_health(request):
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
            metrics[f"chain_{chain_id}"]["statuses"][s] = \
                metrics[f"chain_{chain_id}"]["statuses"].get(s, 0) + 1

    if engine.pool_metrics:
        metrics["pool_efficiency"] = {
            pid: engine.efficiency_tracker.efficiency(pid)
            for pid in engine.pool_metrics
        } if engine.efficiency_tracker else {}

    return web.json_response(metrics)'''

content = content.replace(old_health, new_health)

# Зарегистрировать endpoints
old_routes = '''    app.router.add_post("/tx", handle_submit_tx)
    app.router.add_get("/status", handle_status)
    app.router.add_get("/health", handle_health)
    app.router.add_post("/backup", handle_backup)
    app.router.add_get("/backups", handle_backups_list)'''

new_routes = '''    app.router.add_post("/tx", handle_submit_tx)
    app.router.add_post("/tx/batch", handle_batch_tx)
    app.router.add_get("/status", handle_status)
    app.router.add_get("/health", handle_health)
    app.router.add_get("/metrics", handle_metrics)
    app.router.add_post("/backup", handle_backup)
    app.router.add_get("/backups", handle_backups_list)'''

content = content.replace(old_routes, new_routes)

with open("run.py", "w") as f:
    f.write(content)

print("OK")
