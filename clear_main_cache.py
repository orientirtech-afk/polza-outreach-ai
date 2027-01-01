# clear_main_cache.py — удаляет кэш main_*, оставляя collect_* и verify_*

import os
import json
import hashlib
from pathlib import Path

import pandas as pd

CACHE_DIR = "cache"

# 1. Соберём список всех возможных ключей main_<website>_emails/noemails
df = pd.read_csv("output/task1_companies.csv")
websites = df["website"].dropna().tolist()

# 2. Список ключей, которые надо удалить
keys_to_delete = []
for w in websites:
    keys_to_delete.append(f"main_{w}_emails")
    keys_to_delete.append(f"main_{w}_noemails")

# 3. Преобразуем в md5-имена файлов и удаляем
deleted = 0
for key in keys_to_delete:
    h = hashlib.md5(key.encode("utf-8")).hexdigest()
    path = Path(CACHE_DIR) / f"{h}.json"
    if path.exists():
        path.unlink()
        deleted += 1

print(f"✅ Deleted {deleted} main-cache files")