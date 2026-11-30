"""Проверка корпуса и подсчёт статистики."""
import hashlib
import json
import re
import statistics
from itertools import zip_longest
from collections import Counter

from prepare import CLEAN, RAW, FIELDS

MARKERS = {
    "Внутренние ссылки": r"\[\[",
    "Шаблоны": r"\{\{",
    "Сноски": r"<ref\b",
    "Категории": r"\[\[\s*(?:категория|category)\s*:",
    "Медиа": r"\[\[\s*(?:файл|file|image|изображение)\s*:",
    "Таблицы": r"^\s*\{\|",
    "Заголовки": r"^\s*={2,6}[^=\n]",
    "HTML-комментарии": r"<!--",
    "Адреса HTTP(S)": r"https?://",
}
PATTERNS = {k: re.compile(v, re.I | re.M) for k, v in MARKERS.items()}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit():
    seen, texts = set(), [set(), set()]
    lengths, counts = [[], []], [Counter(), Counter()]
    with RAW.open(encoding="utf-8") as src, CLEAN.open(encoding="utf-8") as dst:
        for i, pair in enumerate(zip_longest(src, dst), 1):
            if None in pair:
                raise ValueError(f"Разное число строк, начиная со строки {i}")
            raw, clean = map(json.loads, pair)
            if set(clean) != FIELDS or any(clean[k] != raw[k] for k in FIELDS - {"text"}):
                raise ValueError(f"Расхождение метаданных в строке {i}")
            if clean["page_id"] in seen or not clean["text"].strip():
                raise ValueError(f"Повтор идентификатора или пустая статья в строке {i}")
            seen.add(clean["page_id"])
            for j, record in enumerate((raw, clean)):
                body = record["text"]
                lengths[j].append(len(body))
                texts[j].add(body)
                counts[j].update(k for k, regex in PATTERNS.items() if regex.search(body))
    if len(seen) != 1000:
        raise ValueError(f"В поставке ожидается 1000 статей, получено {len(seen)}")
    print("Статей:", len(seen))
    for i, path in enumerate((RAW, CLEAN)):
        data = lengths[i]
        print(path.name, "sha256:", digest(path))
        print("Символов (всего / минимум / медиана / максимум):",
              sum(data), min(data), statistics.median(data), max(data))
        print("Повторных текстов:", len(data) - len(texts[i]))
    for k in PATTERNS:
        print(f"{k}: {counts[0][k]} → {counts[1][k]}")


if __name__ == "__main__":
    audit()
