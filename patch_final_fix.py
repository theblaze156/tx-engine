# 1. Фикс ETH_PRIVATE_KEY — загружать из файла если не в env
with open("evm_adapters.py", "r") as f:
    content = f.read()

old_signer_start = '''def cast_signer(tx: dict, chain_id: int) -> str:
    pk = os.environ["ETH_PRIVATE_KEY"]'''

new_signer_start = '''def cast_signer(tx: dict, chain_id: int) -> str:
    # Загрузить ключ из env или файла
    pk = os.environ.get("ETH_PRIVATE_KEY")
    if not pk:
        # Попробовать загрузить из файла
        key_file = os.path.expanduser("~/.eth_private_key")
        if os.path.exists(key_file):
            with open(key_file) as f:
                pk = f.read().strip()
        else:
            raise RuntimeError("ETH_PRIVATE_KEY not set and ~/.eth_private_key not found")'''

content = content.replace(old_signer_start, new_signer_start)

with open("evm_adapters.py", "w") as f:
    f.write(content)

# 2. Фикс бесконечного retry — обновлять статус после успешной отправки
with open("core_engine_termux.py", "r") as f:
    content = f.read()

# Найти место где статус обновляется на SUBMITTED и добавить CONFIRMED polling
old_poll = '''                if tx.status == TxStatus.SUBMITTED and tx.tx_hash:
                    try:
                        st = await self.poll_status(tx.tx_hash)
                        if st != tx.status:
                            tx.status = st
                            self.store.save(tx)
                    except Exception:
                        pass
                    did_work = True'''

new_poll = '''                if tx.status == TxStatus.SUBMITTED and tx.tx_hash:
                    try:
                        st = await self.poll_status(tx.tx_hash)
                        if st != tx.status:
                            tx.status = st
                            self.store.save(tx)
                            print(f"  [{self.chain_id}] {tx.tx_id}: {st.value}")
                    except Exception:
                        pass
                    did_work = True
                elif tx.status in (TxStatus.CONFIRMED, TxStatus.FAILED, TxStatus.COMPENSATED):
                    # Уже завершена — не обрабатывать
                    pass'''

content = content.replace(old_poll, new_poll)

with open("core_engine_termux.py", "w") as f:
    f.write(content)

print("OK")
