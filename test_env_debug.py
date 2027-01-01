# test_env_debug.py — точное сравнение ключа из .env и ручного

import os
from dotenv import load_dotenv

load_dotenv()
env_key = os.getenv("ZAI_API_KEY") or ""

print("=== Ключ из .env (через dotenv) ===")
print(f"  repr: {repr(env_key)}")
print(f"  длина: {len(env_key)}")
print(f"  первые байты: {env_key[:8].encode('utf-8')}")
print(f"  последние байты: {env_key[-8:].encode('utf-8')}")
print()

# Прочитаем .env руками, чтобы сравнить
with open(".env", "rb") as f:
    raw = f.read()
print("=== Сырые байты .env ===")
print(f"  repr: {repr(raw)}")
print(f"  есть BOM (\\xef\\xbb\\xbf): {raw.startswith(b'\\xef\\xbb\\xbf')}")
print()

manual_key = input("Вставь ключ вручную (как в прошлый раз):\n> ").strip()
print()
print("=== Сравнение ===")
print(f"  env == manual: {env_key == manual_key}")
print(f"  env repr:  {repr(env_key)}")
print(f"  manu repr: {repr(manual_key)}")
print()

# Тест glm-4.7-flash с обоими ключами
from openai import OpenAI

for label, key in [(".env", env_key), ("manual", manual_key)]:
    client = OpenAI(api_key=key, base_url="https://api.z.ai/api/paas/v4/")
    try:
        r = client.chat.completions.create(
            model="glm-4.7-flash",
            messages=[{"role": "user", "content": "say OK"}],
            max_tokens=10,
        )
        print(f"✅ glm-4.7-flash с ключом {label}: {r.choices[0].message.content}")
    except Exception as e:
        print(f"❌ glm-4.7-flash с ключом {label}: {str(e)[:120]}")