with open("run.py", "r") as f:
    content = f.read()

# Найти место после handle_metrics и добавить недостающие handlers
old_metrics_end = '''    return web.json_response(metrics)'''

new_metrics_end = '''    return web.json_response(metrics)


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
        return web.json_response({"error": str(e)}, status=500)'''

content = content.replace(old_metrics_end, new_metrics_end)

with open("run.py", "w") as f:
    f.write(content)

print("OK")
