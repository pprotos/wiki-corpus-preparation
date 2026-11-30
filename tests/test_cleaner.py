import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cleaner import clean
from prepare import build


class CleanerTests(unittest.TestCase):
    def test_inflected_link_and_nested_reference(self):
        raw = "В [[Аргентина|Аргентине]]<ref>{{Книга|автор=[[Имя]]}}</ref> есть крепость."
        self.assertEqual(clean(raw), "В Аргентине есть крепость.")

    def test_service_section_boundaries(self):
        raw = "Введение\n== Ссылки ==\nURL\n=== Прочее ===\nМусор\n== Биография ==\nТекст"
        self.assertEqual(clean(raw), "Введение\n\nБиография\n\nТекст")

    def test_number_and_nested_field(self):
        raw = "{{НП|население={{nts|1234}}|год переписи=2001|герб=Flag.svg}}"
        self.assertEqual(clean(raw), "Население: 1234\nГод переписи: 2001")

    def test_list_and_language(self):
        raw = "* {{iw|Книга|Книгу|en|Book}}\n* {{lang-fr|Paris}}\n[[Категория:Темы]]"
        self.assertEqual(clean(raw), "• Книгу\n• Paris")

    def test_table_and_superscript(self):
        raw = '{| class="wikitable"\n! Год !! Площадь\n|-\n| 2010 || 15 км<sup>2</sup>\n|}'
        self.assertEqual(clean(raw), "Год · Площадь\n2010 · 15 км²")

    def test_group_of_settlements(self):
        raw = "{{Автонумерация|Столбцов=3|%|[[Село А]]|село| |[[Хутор Б]]|хутор}}"
        self.assertEqual(clean(raw), "Село А · село\nХутор Б · хутор")

    def test_math(self):
        self.assertEqual(clean(r"<math>\frac{{x}}{y}</math>"), r"\frac{{x}}{y}")

    def test_atomic_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / "raw", Path(temp) / "clean"
            row = dict(page_id="1", title="А", revision_timestamp="2020-01-01T00:00:00Z", text="А")
            source.write_text((json.dumps(row) + "\n") * 2, encoding="utf-8")
            dest.write_text("previous", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "повтор"):
                build(source, dest)
            self.assertEqual(dest.read_text(encoding="utf-8"), "previous")
