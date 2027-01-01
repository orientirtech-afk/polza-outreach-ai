# test_key_direct.py — обходим .env, тестируем ключ напрямую

key = input("Вставь сюда ключ СО СТРАНИЦЫ https://z.ai/manage-apikey/apikey-list\n> ").strip()

print(f"\n=== Анализ ключа ===")
print(f"Длина: {len(key)}")
print(f"Содержит точку: {'.' in key}")
print(f"Содержит пробел: {' ' in key}")
print(f"Содержит перенос строки: {chr(10) in key or chr(13) in key}")
print(f"Первые 8 символов: {key[:8]}")
print(f"Последние 8 символов: {key[-8:]}")
print()

from openai import OpenAI
client = OpenAI(api_key=key, base_url="https://api.z.ai/api/paas/v4/")

models_to_try = ["glm-4.5-flash", "glm-4.5-air", "glm-4.5"]
for m in models_to_try:
    try:
        r = client.chat.completions.create(
            model=m,
            messages=[{"role": "user", "content": "say OK"}],
            max_tokens=5
        )
        print(f"✅ {m}: {r.choices[0].message.content}")
        break
    except Exception as e:
        print(f"❌ {m}: {str(e)[:100]}")