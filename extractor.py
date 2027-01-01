"""
Экстрактор email-контактов.

Логика:
1. Найти все email на странице (regex).
2. Отфильтровать невалидные по формату (email-validator).
3. Проверить MX-запись домена (dnspython).
4. Выбрать «лучший» email по приоритету (см. config.EMAIL_PRIORITY).
"""

import re
import logging
from urllib.parse import urlparse

import dns.resolver
from email_validator import validate_email, EmailNotValidError

from config import EMAIL_PRIORITY

logger = logging.getLogger(__name__)

# =========================
# PATTERNS
# =========================

# Email + «заглушки», которые мы выкидываем (картинки, example.com).
EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
)

# Обфускация («pr [at] 1c-bitrix [dot] ru», «sale (at) fbk (dot) ru»,
# «info at mindbox dot ru»): сайты защищают адреса от спам-сборов.
# Собираем обратно в обычный вид (диагностика 01.01: bitrix24, kamaz —
# почта компании была в HTML, но в обычном regex не ловилась).
OBFUSCATED_EMAIL_PATTERN = re.compile(
    r"([a-zA-Z0-9._%+\-]+)\s*(?:\[at\]|\(at\)|\s+at\s+)\s*"
    r"([a-zA-Z0-9\-]+(?:\.[a-zA-Z0-9\-]+)*)\s*(?:\[dot\]|\(dot\)|\s+dot\s+)\s*"
    r"([a-zA-Z]{2,})",
    re.IGNORECASE,
)

JUNK_DOMAINS = {
    "example.com", "example.ru", "domain.com", "yourdomain.com",
    "sentry.io", "sentry-next.wixpress.com", "wixpress.com",
    "sentry.io", "github.com", "your-email.com",
}

JUNK_LOCAL = {"your", "you", "email", "example", "name", "nobody"}


# =========================
# EXTRACT
# =========================


def extract_emails(text: str) -> list[str]:
    """Все уникальные валидные по формату email-ы (включая обфусцированные).

    Порядок детерминирован: сначала plain-совпадения, затем обфусцированные,
    каждый в порядке появления в тексте. Дедуп через set не годился —
    итерация по множеству не детерминирована (рандомизация хэшей строк),
    а порядок важен для стабильного выхода и блока контактов краулера.
    """
    if not text:
        return []

    raw = EMAIL_PATTERN.findall(text)
    obfuscated = [
        f"{m.group(1)}@{m.group(2)}.{m.group(3)}"
        for m in OBFUSCATED_EMAIL_PATTERN.finditer(text)
    ]
    # Дедупликация с сохранением порядка вставки (dict упорядочен).
    seen: dict[str, None] = {}
    for email in raw + obfuscated:
        seen.setdefault(email.lower())
    unique = list(seen.keys())

    valid = []
    for email in unique:
        try:
            validate_email(email, check_deliverability=False)
        except EmailNotValidError:
            continue

        local, _, domain = email.partition("@")
        if domain in JUNK_DOMAINS:
            continue
        if local in JUNK_LOCAL:
            continue
        # выкидываем email-ы, у которых local part — это id картинки или hash
        if re.fullmatch(r"[a-f0-9]{16,}", local):
            continue

        valid.append(email)
    return valid


def choose_best_email(emails: list[str]) -> str | None:
    """Выбираем email по приоритету: чем выше в EMAIL_PRIORITY — тем лучше."""
    if not emails:
        return None

    for priority in EMAIL_PRIORITY:
        for email in emails:
            local_part = email.split("@")[0].lower()
            # содержит ли local part ключевое слово (как подстроку)
            if priority in local_part:
                return email

    return emails[0]


# =========================
# MX CHECK
# =========================


def check_mx(email: str) -> bool:
    """True если у домена email есть MX-запись."""
    if not email or "@" not in email:
        return False
    domain = email.split("@")[1]
    try:
        dns.resolver.resolve(domain, "MX", lifetime=10)
        return True
    except Exception as e:
        logger.warning(f"MX check failed {email}: {e}")
        return False


# =========================
# FULL
# =========================


def extract_contacts(text: str, hint_domain: str | None = None) -> dict:
    """
    Полный анализ контактов.

    hint_domain — если указан, предпочтение отдаётся email-ам на этом домене.
    Возвращает:
        {
            'emails_found': [...],
            'email': 'best@example.com' or None,
            'mx_valid': True/False,
        }
    """
    emails = extract_emails(text)

    # Если есть подсказка домена — сначала ищем лучший email только среди
    # email-ов на этом домене. Если их нет — берём из общего списка.
    if hint_domain:
        hint_domain = hint_domain.lower().lstrip("/")
        hint_domain = hint_domain.replace("www.", "")
        if "://" in hint_domain:
            from urllib.parse import urlparse
            hint_domain = urlparse(hint_domain).netloc

        same_domain = [e for e in emails if e.split("@")[1] == hint_domain]
        if same_domain:
            best_email = choose_best_email(same_domain)
        else:
            best_email = choose_best_email(emails)
    else:
        best_email = choose_best_email(emails)

    return {
        "emails_found": emails,
        "email": best_email,
        "mx_valid": check_mx(best_email) if best_email else False,
    }


# =========================
# UTILS ДЛЯ TASK 4
# =========================


def email_matches_domain(email: str, domain: str) -> bool:
    """'sales@foo.com' + 'foo.com' -> True; 'sales@foo.com' + 'bar.ru' -> False."""
    if not email or not domain:
        return False
    email_domain = email.split("@")[-1].lower()
    domain = domain.lower().lstrip("/").replace("www.", "")
    # удаляем протокол
    if "://" in domain:
        domain = urlparse(domain).netloc
    return email_domain == domain
