"""
Применяет ручную персонализацию к сгенерированному CSV.

Используется как fallback, если LLM (ни обычный анализ сайта, ни web-search)
не дал персонализации для каких-то компаний.

CSV с ручными фактами: manual_personalization.csv (колонки company, personalization).

Использование:
    python apply_manual_pers.py -i output/task2_personalized.csv -m manual_personalization.csv -o output/task2_personalized_final.csv

После применения автоматически:
1. Заменяет {{персонализация}} в телах писем на реальное значение.
2. Меняет подпись «Имя SDR, Polza» / «Алексей, Polza Agency» на «Константин, Polza Agency».
3. Проставляет confidence=1.0 для ручных строк, очищает error.
"""

import argparse
import pandas as pd


def main():
    parser = argparse.ArgumentParser(
        description="Apply manual personalization to generated CSV (fallback)"
    )
    parser.add_argument("--input", "-i", required=True, help="сгенерированный CSV")
    parser.add_argument("--manual", "-m", required=True, help="CSV с ручной персонализацией")
    parser.add_argument("--output", "-o", required=True, help="выходной CSV")
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    manual = pd.read_csv(args.manual)

    # Сливаем по колонке company
    df = df.merge(
        manual.rename(columns={"personalization": "manual_pers"}),
        on="company",
        how="left",
    )

    # Если manual_pers есть — заменяем personalization и очищаем error
    mask = df["manual_pers"].notna()
    df.loc[mask, "personalization"] = df.loc[mask, "manual_pers"]
    df.loc[mask, "error"] = ""
    df.loc[mask, "confidence"] = 1.0
    df.loc[mask, "llm_source"] = "manual"
    df = df.drop(columns=["manual_pers"])

    # Подставляем {{персонализация}} в тело писем
    placeholder = "{{персонализация}}"
    for col in ["email_1_body", "email_2_body", "email_3_body"]:
        if col in df.columns:
            df[col] = df.apply(
                lambda r: r[col].replace(placeholder, str(r["personalization"]))
                if pd.notna(r[col]) and pd.notna(r["personalization"])
                else r[col],
                axis=1,
            )

    # Заменяем подписи в письмах
    sign_replacements = [
        ("Алексей, Polza Agency", "Константин, Polza Agency"),
        ("Имя SDR, Polza", "Константин, Polza Agency"),
        ("SDR, Polza Agency", "Константин, Polza Agency"),
    ]
    for col in ["email_1_body", "email_2_body", "email_3_body"]:
        if col in df.columns:
            df[col] = df[col].astype(str)
            for old, new in sign_replacements:
                df[col] = df[col].str.replace(old, new, regex=False)

    df.to_csv(args.output, index=False, encoding="utf-8-sig")

    total = len(df)
    with_pers = df["personalization"].notna().sum()
    via_manual = (df["llm_source"] == "manual").sum() if "llm_source" in df.columns else 0

    print(f"✅ Saved: {args.output}")
    print(f"   total: {total}, with_pers: {with_pers}, via_manual: {via_manual}")


if __name__ == "__main__":
    main()
