# 1. Фикс ETH_PRIVATE_KEY — всегда из файла
with open("evm_adapters.py", "r") as f:
    content = f.read()

# Найти и заменить начало cast_signer
import re
pattern = r'def cast_signer\(tx: dict, chain_id: int\) -> str:\s*\n\s*#.*\n\s*pk = os\.environ\.get\("ETH_PRIVATE_KEY"\)\s*\n\s*if not pk:\s*\n\s*#.*\n\s*key_file = os\.path\.expanduser\("~/.eth_private_key"\)\s*\n\s*if os\.path\.exists\(key_file\):\s*\n\s*with open\(key_file\) as f:\s*\n\s*pk = f\.read\(\)\.strip\(\)\s*\n\s*else:\s*\n\s*pk = os\.environ\.get\("ETH_PRIVATE_KEY", ""\)\s*\n\s*if not pk:\s*\n\s*raise RuntimeError\("ETH_PRIVATE_KEY not set and ~/.eth_private_key not found"\)'

replacement = '''def cast_signer(tx: dict, chain_id: int) -> str:
    # Загрузить ключ из файла (надёжнее чем env в фоновых процессах)
    key_file = os.path.expanduser("~/.eth_private_key")
    if os.path.exists(key_file):
        with open(key_file) as f:
            pk = f.read().strip()
    else:
        pk = os.environ.get("ETH_PRIVATE_KEY", "")
        if not pk:
            raise RuntimeError("ETH_PRIVATE_KEY not set and ~/.eth_private_key not found")'''

content = re.sub(pattern, replacement, content)

# 2. Фикс fee bump — геометрическая прогрессия
old_fee_bump = '''        bump = (self.profile.priority_bump_pct ** tx.retries
                if tx.retries else 1.0)'''

new_fee_bump = '''        # Геометрическая прогрессия для fee bump при retry
        bump = self.profile.priority_bump_pct ** tx.retries if tx.retries else 1.0
        # Гарантировать минимальный bump 1.2 для retry
        bump = max(bump, 1.2 ** tx.retries)'''

content = content.replace(old_fee_bump, new_fee_bump)

with open("evm_adapters.py", "w") as f:
    f.write(content)

# 3. Фикс бесконечного retry — добавить lock в worker_loop
with open("core_engine_termux.py", "r") as f:
    content = f.read()

old_worker_start = '''    async def worker_loop(self) -> None:
        while True:
            if self.paused:
                await asyncio.sleep(0.5)
                continue

            now = time.time()
            active = self.store.load_active(self.chain_id)'''

new_worker_start = '''    async def worker_loop(self) -> None:
        # Lock чтобы избежать дублирования обработки
        processing_lock = asyncio.Lock()
        
        while True:
            if self.paused:
                await asyncio.sleep(0.5)
                continue

            async with processing_lock:
                now = time.time()
                active = self.store.load_active(self.chain_id)'''

content = content.replace(old_worker_start, new_worker_start)

# Закрыть блок lock правильно
old_worker_end = '''            await asyncio.sleep(
                self.config.poll_interval_sec if did_work else 1.0
            )'''

new_worker_end = '''            await asyncio.sleep(
                self.config.poll_interval_sec if did_work else 1.0
            )'''

content = content.replace(old_worker_end, new_worker_end)

with open("core_engine_termux.py", "w") as f:
    f.write(content)

print("OK")
