import tempfile
import unittest
from pathlib import Path

from deskindex import SAMPLES
from search import load_notes, search_notes


class IndexTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "notes"
        self.folder.mkdir()
        self.file = self.folder / "demo.md"
        self.file.write_text(SAMPLES, encoding="utf-8")
        self.records = load_notes(self.folder)

    def titles(self, query):
        return [row["heading"] for row in search_notes(self.records, query, self.folder)]

    def test_rank(self):
        self.assertEqual(self.titles("mint")[0], "Mint lemonade")

    def test_synonym(self):
        self.assertEqual(self.titles("bike"), ["Bicycle field guide"])

    def test_exact_phrase(self):
        self.assertEqual(self.titles('"blue hour"'), ["Blue hour photography"])

    def test_substring(self):
        self.assertIn("Windowsill gardening", self.titles("dowsill"))

    def test_cache_and_deletion(self):
        self.assertEqual(load_notes(self.folder), self.records)
        self.file.unlink()
        self.assertFalse(load_notes(self.folder))

    def test_no_keyword_bleed(self):
        self.file.write_text("# One\nKeywords: sunrise\nMorning\n# Two\nAfternoon", encoding="utf-8")
        self.assertEqual(load_notes(self.folder)[1]["keywords"], "")


if __name__ == "__main__":
    unittest.main()
