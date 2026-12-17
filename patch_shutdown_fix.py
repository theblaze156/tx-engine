with open("run.py", "r") as f:
    content = f.read()

old_shutdown = '''async def shutdown(engine: CoreEngine, store: StateStore):
    print("\\nShutting down...")
    for adapter in engine.adapters.values():
        adapter.paused = True
    await asyncio.sleep(2)
    print("Done.")
    sys.exit(0)'''

new_shutdown = '''async def shutdown(engine: CoreEngine, store: StateStore):
    print("\\nShutting down...")
    for adapter in engine.adapters.values():
        adapter.paused = True
    await asyncio.sleep(2)
    print("Done.")
    # Не вызываем sys.exit — даём asyncio завершиться корректно'''

content = content.replace(old_shutdown, new_shutdown)

with open("run.py", "w") as f:
    f.write(content)

print("OK")
