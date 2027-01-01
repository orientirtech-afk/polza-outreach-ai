# inspect_csv.py — разбираемся, что не так с 21 неудачными строками

import pandas as pd

df = pd.read_csv("output/task2_personalized.csv")

print(f"Всего строк: {len(df)}")
print(f"С персонализацией: {df['personalization'].notna().sum()}")
print(f"С ошибкой: {df['error'].notna().sum()}")
print()

# Что в колонке error?
print("=== Распределение error ===")
print(df["error"].fillna("(пусто)").value_counts())
print()

# 21 неудачная строка — выведем подробно
print("=== 21 неудачная строка ===")
failed = df[df["personalization"].isna() | (df["personalization"] == "") | df["error"].notna()]
for _, row in failed.iterrows():
    company = row.get("company", "?")
    website = row.get("website", "?")
    error = row.get("error", "")
    personalization = row.get("personalization", "")
    print(f"  {company:30s} | {website:25s} | error={repr(error):30s} | pers={repr(personalization)[:50]}")