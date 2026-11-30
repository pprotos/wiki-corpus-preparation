"""Читает исходный JSONL и записывает очищенные статьи."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from cleaner import clean

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/articles/articles_raw_1000.jsonl"
CLEAN = ROOT / "data/processed/articles_cleaned.jsonl"
FIELDS = {"page_id", "title", "text", "revision_timestamp"}


def build(source=RAW, destination=CLEAN):
    if source.resolve() == destination.resolve():
        raise ValueError("Пути источника и результата совпадают")
    destination.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    tmp = None
    try:
        with source.open(encoding="utf-8") as src, NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=destination.parent,
            suffix=".tmp", delete=False,
        ) as out:
            tmp = Path(out.name)
            for number, line in enumerate(src, 1):
                record = json.loads(line)
                if set(record) != FIELDS or not all(isinstance(v, str) and v.strip() for v in record.values()):
                    raise ValueError(f"Строка {number}: проверьте поля исходной записи")
                page_id = record["page_id"]
                if page_id in seen:
                    raise ValueError(f"Строка {number}: повтор page_id={page_id}")
                seen.add(page_id)
                record["text"] = clean(record["text"])
                if not record["text"]:
                    raise ValueError(f"Пустой результат для page_id={page_id}")
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
        if not seen:
            raise ValueError("Исходный файл пуст")
        os.replace(tmp, destination)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
    return len(seen)


if __name__ == "__main__":
    print(f"Обработано статей: {build()}. Создан {CLEAN.relative_to(ROOT)}")
