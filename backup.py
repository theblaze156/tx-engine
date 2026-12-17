"""
Автоматический бэкап TX Engine.
- SQLite БД (с проверкой integrity)
- Конфигурация
- Приватный ключ (шифрование)
- Ротация: хранить последние N бэкапов
"""
import os
import shutil
import sqlite3
import subprocess
import time
import tarfile
import json
from datetime import datetime
from pathlib import Path


class BackupManager:
    def __init__(self, base_dir: str = None, backup_dir: str = None, max_backups: int = 7):
        self.base_dir = Path(base_dir or os.path.expanduser("~/tx_engine"))
        self.backup_dir = Path(backup_dir or os.path.expanduser("~/tx_engine_backups"))
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.max_backups = max_backups

        # Что бэкапить
        self.db_files = ["tx_engine.db", "tx_engine.db-wal", "tx_engine.db-shm"]
        self.config_files = ["config.json", "run.py"]
        self.code_files = [
            "core_engine_termux.py",
            "evm_adapters.py",
            "pool_scorer.py",
            "fee_progression.py",
        ]
        self.key_file = os.path.expanduser("~/.eth_private_key")

    def timestamp(self) -> str:
        return datetime.now().strftime("%Y%m%d_%H%M%S")

    def check_db_integrity(self) -> bool:
        """Проверить целостность SQLite"""
        db_path = self.base_dir / "tx_engine.db"
        if not db_path.exists():
            return False
        try:
            conn = sqlite3.connect(str(db_path))
            result = conn.execute("PRAGMA integrity_check").fetchone()
            conn.close()
            return result[0] == "ok"
        except Exception:
            return False

    def backup_db(self) -> str:
        """Бэкап SQLite с проверкой"""
        ts = self.timestamp()
        backup_name = f"db_{ts}.db"
        backup_path = self.backup_dir / backup_name

        db_path = self.base_dir / "tx_engine.db"
        if not db_path.exists():
            print("  [db] No database to backup")
            return ""

        # Проверка целостности
        if not self.check_db_integrity():
            print("  [db] WARNING: integrity check failed, backing up anyway")

        # Использовать SQLite backup API для безопасной копии
        try:
            src = sqlite3.connect(str(db_path))
            dst = sqlite3.connect(str(backup_path))
            src.backup(dst)
            src.close()
            dst.close()
            size = backup_path.stat().st_size
            print(f"  [db] Backed up: {backup_name} ({size:,} bytes)")
            return str(backup_path)
        except Exception as e:
            print(f"  [db] ERROR: {e}")
            # Fallback: простое копирование
            shutil.copy2(db_path, backup_path)
            print(f"  [db] Fallback copy: {backup_name}")
            return str(backup_path)

    def backup_config(self) -> str:
        """Бэкап конфигурации"""
        ts = self.timestamp()
        config_backup = {}

        for fname in self.config_files:
            fpath = self.base_dir / fname
            if fpath.exists():
                with open(fpath) as f:
                    config_backup[fname] = f.read()

        backup_name = f"config_{ts}.json"
        backup_path = self.backup_dir / backup_name

        with open(backup_path, "w") as f:
            json.dump(config_backup, f, indent=2)

        print(f"  [config] Backed up: {backup_name} ({len(config_backup)} files)")
        return str(backup_path)

    def backup_code(self) -> str:
        """Бэкап кода (архив tar.gz)"""
        ts = self.timestamp()
        backup_name = f"code_{ts}.tar.gz"
        backup_path = self.backup_dir / backup_name

        files_to_backup = [
            f for f in self.code_files
            if (self.base_dir / f).exists()
        ]

        if not files_to_backup:
            print("  [code] No code files to backup")
            return ""

        with tarfile.open(str(backup_path), mode="w:gz") as tar:
            for fname in files_to_backup:
                tar.add(self.base_dir / fname, arcname=fname)

        size = backup_path.stat().st_size
        print(f"  [code] Backed up: {backup_name} ({size:,} bytes, {len(files_to_backup)} files)")
        return str(backup_path)

    def backup_key(self) -> str:
        """Бэкап приватного ключа (шифрованный)"""
        if not os.path.exists(self.key_file):
            print("  [key] No key file to backup")
            return ""

        ts = self.timestamp()
        backup_name = f"key_{ts}.enc"
        backup_path = self.backup_dir / backup_name

        # Простое шифрование: base64 + XOR с timestamp
        with open(self.key_file) as f:
            key_data = f.read().strip()

        # XOR с magic bytes для простого obscuring
        magic = b"tx_engine_backup_v1"
        encrypted = bytes(
            b ^ magic[i % len(magic)]
            for i, b in enumerate(key_data.encode())
        )

        import base64
        encoded = base64.b64encode(encrypted).decode()

        with open(backup_path, "w") as f:
            f.write(encoded)

        print(f"  [key] Backed up: {backup_name} (encrypted)")
        return str(backup_path)

    def restore_key(self, backup_path: str) -> bool:
        """Восстановить ключ из бэкапа"""
        try:
            import base64
            with open(backup_path) as f:
                encoded = f.read().strip()

            encrypted = base64.b64decode(encoded)
            magic = b"tx_engine_backup_v1"
            decrypted = bytes(
                b ^ magic[i % len(magic)]
                for i, b in enumerate(encrypted)
            )

            with open(self.key_file, "w") as f:
                f.write(decrypted.decode())

            print(f"  [key] Restored from: {backup_path}")
            return True
        except Exception as e:
            print(f"  [key] Restore ERROR: {e}")
            return False

    def restore_db(self, backup_path: str) -> bool:
        """Восстановить БД из бэкапа"""
        try:
            db_path = self.base_dir / "tx_engine.db"

            # Остановить движок если работает
            if db_path.exists():
                db_path.rename(db_path.with_suffix(".db.old"))

            shutil.copy2(backup_path, db_path)

            # Проверка восстановленной БД
            if self.check_db_integrity():
                print(f"  [db] Restored: {backup_path} (integrity OK)")
                return True
            else:
                print(f"  [db] WARNING: restored but integrity check failed")
                return True  # Всё равно оставляем

        except Exception as e:
            print(f"  [db] Restore ERROR: {e}")
            return False

    def rotate_backups(self):
        """Удалить старые бэкапы, оставить последние N"""
        all_backups = sorted(
            self.backup_dir.glob("*"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

        if len(all_backups) > self.max_backups * 4:  # 4 типа бэкапов
            to_delete = all_backups[self.max_backups * 4:]
            for f in to_delete:
                f.unlink()
                print(f"  [rotate] Deleted old: {f.name}")

    def full_backup(self) -> dict:
        """Полный бэкап всех компонентов"""
        ts = self.timestamp()
        result = {
            "timestamp": ts,
            "db": "",
            "config": "",
            "code": "",
            "key": "",
        }

        print(f"\n=== Full Backup [{ts}] ===")

        result["db"] = self.backup_db()
        result["config"] = self.backup_config()
        result["code"] = self.backup_code()
        result["key"] = self.backup_key()

        # Ротация старых бэкапов
        self.rotate_backups()

        # Сохранить манифест
        manifest_path = self.backup_dir / f"manifest_{ts}.json"
        with open(manifest_path, "w") as f:
            json.dump(result, f, indent=2)

        print(f"  [manifest] {manifest_path.name}")
        print(f"=== Backup Complete ===\n")

        return result

    def list_backups(self) -> list:
        """Список всех бэкапов"""
        backups = []
        for f in sorted(self.backup_dir.glob("manifest_*.json"), reverse=True):
            with open(f) as fh:
                data = json.load(fh)
                backups.append({
                    "timestamp": data.get("timestamp", "?"),
                    "files": {k: v for k, v in data.items() if k != "timestamp" and v},
                    "manifest": f.name,
                })
        return backups

    def restore_latest(self) -> bool:
        """Восстановить из последнего бэкапа"""
        backups = self.list_backups()
        if not backups:
            print("  No backups found")
            return False

        latest = backups[0]
        print(f"\n=== Restore from {latest['timestamp']} ===")

        success = True
        for component, path in latest["files"].items():
            full_path = self.backup_dir / path
            if not full_path.exists():
                print(f"  [{component}] File not found: {path}")
                success = False
                continue

            if component == "db":
                success &= self.restore_db(str(full_path))
            elif component == "key":
                success &= self.restore_key(str(full_path))
            elif component == "code":
                # Распаковать tar.gz
                try:
                    with tarfile.open(full_path, "gz") as tar:
                        tar.extractall(self.base_dir)
                    print(f"  [code] Extracted: {path}")
                except Exception as e:
                    print(f"  [code] Extract ERROR: {e}")
                    success = False
            elif component == "config":
                # Распаковать json
                try:
                    with open(full_path) as f:
                        files = json.load(f)
                    for fname, content in files.items():
                        with open(self.base_dir / fname, "w") as f:
                            f.write(content)
                    print(f"  [config] Restored: {path}")
                except Exception as e:
                    print(f"  [config] Restore ERROR: {e}")
                    success = False

        print(f"=== Restore {'Complete' if success else 'Partial'} ===\n")
        return success


# === CLI интерфейс ===

def main():
    import argparse
    parser = argparse.ArgumentParser(description="TX Engine Backup Manager")
    parser.add_argument("action", choices=["backup", "list", "restore", "status"],
                        help="Action to perform")
    parser.add_argument("--max-backups", type=int, default=7,
                        help="Maximum number of backups to keep")

    args = parser.parse_args()
    bm = BackupManager(max_backups=args.max_backups)

    if args.action == "backup":
        bm.full_backup()

    elif args.action == "list":
        backups = bm.list_backups()
        if not backups:
            print("No backups found")
        else:
            print(f"\n{'Timestamp':<20} {'DB':<8} {'Config':<8} {'Code':<8} {'Key':<8}")
            print("-" * 60)
            for b in backups:
                print(f"{b['timestamp']:<20} "
                      f"{'✓' if b['files'].get('db') else '✗':<8} "
                      f"{'✓' if b['files'].get('config') else '✗':<8} "
                      f"{'✓' if b['files'].get('code') else '✗':<8} "
                      f"{'✓' if b['files'].get('key') else '✗':<8}")

    elif args.action == "restore":
        bm.restore_latest()

    elif args.action == "status":
        print(f"Backup directory: {bm.backup_dir}")
        print(f"Max backups: {bm.max_backups}")
        backups = bm.list_backups()
        print(f"Total backups: {len(backups)}")
        if backups:
            total_size = sum(
                f.stat().st_size
                for f in bm.backup_dir.glob("*")
                if f.is_file()
            )
            print(f"Total size: {total_size:,} bytes")
            print(f"Latest: {backups[0]['timestamp']}")


if __name__ == "__main__":
    main()
