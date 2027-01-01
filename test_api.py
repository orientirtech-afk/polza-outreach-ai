from dotenv import load_dotenv
load_dotenv()
import os
from openai import OpenAI

API_KEY = os.getenv("ZAI_API_KEY")
BASE_URL = "https://api.z.ai/api/paas/v4/"

# Список моделей для проверки
MODELS = [
    "glm-4.7-flash",
    "glm-4.6-flash",
    "glm-4.5-flash",
    "glm-4.5-air",
    "glm-4.5",
    "glm-4-plus",
]

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

for m in MODELS:
    try:
        r = client.chat.completions.create(
            model=m,
            temperature=0,
            messages=[
                {"role": "system", "content": "Return JSON."},
                {"role": "user", "content": 'Return {"ok": true}'},
            ],
            response_format={"type": "json_object"},
        )
        print(f"OK  {m}: {r.choices[0].message.content}")
    except Exception as e:
        msg = str(e)[:120]
        print(f"ERR {m}: {msg}")