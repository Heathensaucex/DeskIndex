import tempfile
import unittest
from pathlib import Path

from deskindex import SAMPLES
from search import Documents, fingerprint, library_root, Index, load_notes, local_answer, search_notes
from unittest.mock import patch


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

    def test_library_boundaries(self):
        home = self.folder.parent
        self.assertEqual(home, library_root(home, "Default"))
        for name in ("..", "a/b", "a\\b", "", "default", "a "):
            with self.assertRaises(ValueError):
                library_root(home, name)
        other = library_root(home, "Night sky") / "notes"
        other.mkdir(parents=True)
        (other / self.file.name).write_text("# Planets\nNeptune", encoding="utf-8")
        rows = load_notes(other)
        self.assertTrue(search_notes(rows, "Neptune", other))
        self.assertFalse(search_notes(rows, "mint", other))
        self.assertFalse(self.titles("Neptune"))
        self.assertTrue(self.titles("mint"))

    def test_reuse_and_removal(self):
        docs = Documents(self.folder)
        original = docs.read(fingerprint(self.folder))
        extra = self.folder / "extra.txt"
        extra.write_text("Saffron", encoding="utf-8")
        rows = docs.read(fingerprint(self.folder))
        self.assertIs(rows[0], original[0])
        index = Index(self.folder.parent / "passages.sqlite")
        self.assertEqual(index.sync(rows), (1, 0))
        extra.unlink()
        self.assertEqual(index.sync(docs.read(fingerprint(self.folder))), (0, 1))
        self.assertFalse(index.search("Saffron"))

    def test_categories(self):
        from search import group_topics
        def note(title, text="", keywords=""):
            return dict(source="field.md", heading=title, content=text, keywords=keywords)
        rows = [note("Winter garden"), note("Summer garden"), note("Sky", "Category: Night sky"),
                note("Stars", "Category: night sky"), note("123", "!!!"), note("Lake", keywords="Fishing")]
        groups = group_topics(rows)
        self.assertEqual(groups["Garden"], rows[:2])
        self.assertEqual(groups["Night sky"], rows[2:4])
        self.assertEqual(groups["Uncategorized"], [rows[4]])
        self.assertEqual(groups["Fishing"], [rows[5]])
        self.assertEqual(sum(map(len, groups.values())), len(rows))
        self.assertEqual(group_topics([]), {})
        self.assertNotIn("Garden", group_topics(rows[2:]))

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


    def test_typo_and_unrelated_query(self):
        self.assertEqual(self.titles("windowsil gardning")[0], "Windowsill gardening")
        self.assertEqual(self.titles("mint spacecraft"), [])
        self.assertEqual(self.titles('"lemon blue"'), [])

    def test_incremental_index(self):
        index = Index(self.folder.parent / "passages.sqlite")
        self.assertEqual(index.sync(self.records), (0, 0))
        self.records[0]["content"] = "Bring a folding stool."
        self.assertEqual(index.sync(self.records), (1, 1))
        self.assertFalse(index.search("tripod"))
        self.assertTrue(index.search("stool"))
        self.assertEqual(index.sync([]), (0, 4))
        self.assertFalse(index.search("stool"))

    def test_deep_passage(self):
        index = Index(self.folder.parent / "passages.sqlite")
        index.sync([dict(source="book.md", heading="Journal",
                         content="background " * 800 + "water lilies")])
        matches = index.search("water lilies", evidence=True)
        self.assertEqual(len(matches), 1)
        self.assertLessEqual(len(matches[0]["content"]), 1400)
        self.assertIn("water lilies", matches[0]["content"])

    @patch("http.client.HTTPConnection")
    def test_local_model(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"choices":[{"message":{"content":"Take a tripod [1]"}}]}'
        self.assertEqual(local_answer("What to pack?", self.records), "Take a tripod [1]")
        connection.assert_called_once_with("127.0.0.1", 8080, timeout=90)
        response.read.return_value = b'{"choices":[{"message":{"content":"Wrong [99]"}}]}'
        self.assertIn("invalid references", local_answer("What to pack?", self.records))


if __name__ == "__main__":
    unittest.main()
