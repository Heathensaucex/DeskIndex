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

    def test_answer_history_locks_and_examples(self):
        from search import Relevance
        profile = Relevance(self.folder)
        q = "When to water basil seedlings"
        key = profile.query_key(q)
        first = profile.journal.save(key, "Check soil first", 0, locked=True, example=q)
        self.assertEqual(profile.curate(q.upper(), [{}])[0]["content"], "Check soil first")
        self.assertEqual(len(profile.curate(q, [{}])), 1)
        self.assertEqual(profile.assisted("water basil seedlings", [])[0]["source"], "Personal example")
        self.assertEqual(profile.assisted("never water basil seedlings", []), [])
        self.assertFalse(Relevance(self.folder.parent).curate(q, []))
        with self.assertRaises(ValueError):
            profile.journal.save(key, "Overwrite", first, origin="Cloud")
        with self.assertRaises(ValueError):
            profile.journal.save(key, "Rewrite", first, unlock=True)
        unlocked = profile.journal.save(key, "Check soil first", first, unlock=True)
        with self.assertRaises(ValueError):
            profile.journal.save(key, "Stale", first)
        profile.journal.save(key, "", unlocked)
        self.assertEqual(profile.curate(q, [{}]), [{}])
        self.assertEqual(len(profile.journal.history(key)), 3)
        self.assertFalse(profile.journal.examples())

    def test_source_history_and_monitor(self):
        import json
        from search import FolderEngines, Journal
        cache = self.folder.parent / "cache"
        engine = FolderEngines(self.folder, cache).refresh()
        self.assertTrue(engine.unchanged())
        self.file.write_text("# Potting\nWater every 3 days.", encoding="utf8")
        self.assertFalse(engine.unchanged())
        engine.refresh()
        journal = Journal(engine.indexes[self.folder].path)
        key = "raw:" + self.file.name
        original = journal.latest(key)
        edited = json.loads(original["body"])
        edited[0]["keywords"] = "terracotta"
        item = "edit:" + self.file.name
        saved = journal.save(item, json.dumps(edited), 0)
        engine.refresh()
        self.assertTrue(engine.search(self.folder, "terracotta"))
        self.file.write_text("# Potting\nNever water on the first day.", encoding="utf8")
        engine.refresh()
        self.assertTrue(engine.warnings)
        self.assertTrue(engine.search(self.folder, "terracotta"))
        self.assertEqual(len(journal.history(key)), 3)
        journal.save(item, "", saved)
        engine.refresh()
        self.assertFalse(engine.search(self.folder, "terracotta"))
        self.assertIn("Never", engine.search(self.folder, "potting")[0]["content"])

    def test_connections_and_conflicts(self):
        from search import connections, changes
        current = dict(number="0421", heading="Orchid care",
                       content="Read Article 412 first.\nException in ref 538.")
        prior = dict(number="00412", heading="Soil", content="Check drainage.")
        other = dict(number="521", heading="Light", content="See article 421")
        linked, missing = connections(current, [current, prior, other])
        self.assertEqual([r[1] for r in linked], ["Possible prerequisite", "References this entry"])
        self.assertEqual(missing, ["538"])
        self.assertIn("Possible conflict", changes("Use 2 pots", "Never use 3 pots"))

    def test_cleanup_protects_steps(self):
        from search import compile_extraction
        rows = [dict(content="Toolbar\nNever trim roots\nUse 3 pots\nSoil", heading="Garden")]
        with patch("search.run_chatgpt", return_value='{"remove":[0,1,2],"keywords":["garden"]}'):
            cleaned = compile_extraction(rows)
        self.assertEqual(cleaned[0]["content"], "Never trim roots\nUse 3 pots\nSoil")
        self.assertIn("Toolbar", rows[0]["content"])
        with patch("search.run_chatgpt", return_value='{"remove":[10],"keywords":[]}'):
            with self.assertRaises(ValueError):
                compile_extraction(rows)


    def test_reference_search(self):
        from search import reference_query
        index = Index(self.folder.parent / "garden.sqlite")
        rows = [dict(source="List.md", heading="Garden directory",
                     content="00412 | Orchid pots — Reuse clay containers\n00913 | Bulbs — Winter storage"),
                dict(source="Article 07321.md", heading="Orchid watering", content="Check dry roots."),
                dict(source="Journal", heading="Orchid", content="Orchid notes")]
        index.sync(rows)
        for query in ("orchid article", "Wiki orchid", "orchid references", "document ID for orchid"):
            hits = index.lookup(query)
            self.assertEqual({r["reference_number"] for r in hits[:2]}, {"00412", "07321"})
            self.assertNotIn("reference_number", hits[2])
        self.assertEqual(index.lookup("article 412")[0]["reference_number"], "00412")
        self.assertEqual(index.lookup("winter wikipedias")[0]["reference_number"], "00913")
        self.assertIn("Possible", index.lookup("orchdi article")[0]["reference_label"])
        self.assertFalse(any("reference_number" in r for r in index.lookup("article 413")))
        self.assertIsNone(reference_query('"orchid article"'))
        self.assertIsNone(reference_query("article index"))
        self.assertIsNone(reference_query("water orchids"))
        index.sync(rows[1:])
        self.assertFalse(any("reference_number" in r for r in index.lookup("412")))

    def test_preferences_respect_reference_tiers(self):
        from search import Relevance
        profile = Relevance(self.folder)
        rows = [dict(source="Plants", heading="Catalog", content="Herbs",
                     reference_number=str(410+i), reference_rank=rank)
                for i, rank in enumerate([(0, 0), (1, -11), (1, -10)])]
        note = dict(source="Diary", heading="Herbs", content="Mint")
        profile.reward("herbs article", rows[-1], 8)
        profile.reward("herbs article", note, 12)
        self.assertEqual(profile.rank("herbs article", [note] + rows), [rows[0], rows[2], rows[1], note])

    def test_folder_references_stay_in_scope(self):
        from search import FolderEngines, new_child
        child = new_child(self.folder, "Plants")
        (child / "Catalog.md").write_text("# Herbs\n01234 | Tarragon\n01234 | Tarragon", encoding="utf8")
        engines = FolderEngines(self.folder, self.folder.parent / "cache").refresh()
        self.assertFalse(engines.search(self.folder, "tarragon article", False))
        hits = engines.search(self.folder, "tarragon article", True)
        self.assertEqual([r["reference_number"] for r in hits if "reference_number" in r], ["01234"])

    def test_insights_opt_in_gaps_and_choices(self):
        from search import Relevance
        profile = Relevance(self.folder)
        question = "Marigold article"
        profile.record(question, [], reference=True)
        self.assertEqual(profile.insights(), (False, []))
        profile.set_insights(True)
        rows = [dict(source="Guide", heading=str(i), content="Marigold") for i in range(4)]
        profile.record(question, rows, reference=True)
        self.assertEqual(profile.insights()[1][0][3], "Missing reference")
        rows[0]["reference_number"] = "02147"
        profile.record(question, rows, reference=True)
        profile.reward(question, rows[3], 3)
        profile.reward(question, rows[3], 1)
        self.assertEqual(profile.insights()[1], [(question, 2, 1, "", 1, 1)])
        profile.set_insights(False, clear=True)
        self.assertEqual(profile.insights(), (False, []))


    def test_scoped_learning_and_changing_preferences(self):
        from search import FolderEngines, new_child
        root = self.folder
        child = new_child(root, "Garden")
        for directory in (root, child):
            (directory / "Plants.md").write_text("# Herbs\nAngelica " + directory.name, encoding="utf-8")
        engines = FolderEngines(root, root.parent / "cache").refresh()
        first, second = engines.search(root, "angelica", True)
        for _ in range(3):
            engines.profile(root, True).reward("angelica", second, 3)
        engines = FolderEngines(root, root.parent / "cache").refresh()
        self.assertEqual(engines.search(root, "angelica", True)[0]["folder"], child)
        self.assertEqual(engines.profile(root, False).rank("angelica", [first, second], folder_order=True)[0], first)
        for _ in range(4):
            engines.profile(root, True).reward("angelica", first, 3)
        self.assertEqual(engines.search(root, "angelica", True)[0]["folder"], root)

    def test_training_scope_and_fallback(self):
        from search import training_data
        index = Index(self.folder.parent / "data.sqlite")
        row = dict(source="Seeds", heading="Planting", content="Plant basil in spring.")
        index.sync([row, dict(row, heading="Directory", kind="Index"),
                    dict(row, heading="Sample", kind="Template")])
        initial, rows = training_data([index])
        self.assertEqual([r[1] for r in rows], ["Planting"])
        self.assertEqual(initial, training_data([index], signature_only=True)[0])
        index.sync([dict(row, content="Plant mint in spring.")])
        self.assertNotEqual(initial, training_data([index])[0])
        with patch("search.generate_local", return_value="Guess [9]"):
            answer = local_answer("When?", [row], indexes=[index], adapter_path=index.path)
            self.assertIn("[1] Planting", answer)
            self.assertIn(row["content"], answer)
            self.assertNotIn("Guess", answer)
        self.assertIn("Scan report", local_answer("Missing seeds", []))

    def test_question_heading(self):
        index = Index(self.folder.parent / "plants.sqlite")
        index.sync([dict(source="Garden", heading="Seedling identification for spring planting",
                         content="Look at the leaves."),
                    dict(source="Calendar", heading="Festival",
                         content="Spring planting activities and seedling crafts.")])
        rows = index.search("How do I properly identify a seedling for spring planting?")
        self.assertIn("identification", rows[0]["heading"])
        from search import Relevance
        passages = Relevance(self.folder).evidence("How to identify a seedling in spring?",
                    lambda q: list(reversed(rows)), offline=True)
        self.assertIn("identification", passages[0]["heading"])

    def test_folder_scope_and_refresh(self):
        from search import FolderEngines, new_child, copy_source
        root = self.folder
        first = new_child(root, "Seeds")
        second = new_child(root, "Tools")
        nested = new_child(first, "Notes")
        for directory in (root, first, second, nested):
            (directory / "Guide.md").write_text("# Garden\nOrchard " + directory.name, encoding="utf-8")
        engines = FolderEngines(root, root.parent / "cache").refresh()
        hits = engines.search(root, "orchard")
        self.assertEqual([h["depth"] for h in hits], [0, 1, 1, 2])
        self.assertEqual([h["folder"] for h in engines.search(first, "orchard")], [first])
        self.assertEqual([h["folder"] for h in engines.search(first, "orchard", True)], [first, nested])
        self.assertEqual(engines.refresh().processed, 0)
        with self.assertRaises(FileExistsError):
            copy_source(first / "Guide.md", second)
        with self.assertRaises(ValueError):
            new_child(first, "..")
        (nested / "Guide.md").unlink()
        (first / "Guide.md").write_text("# Meadow\nWildflowers", encoding="utf-8")
        engines.refresh()
        self.assertEqual(engines.processed, 1)
        self.assertFalse(engines.search(first, "orchard", True))
        self.assertEqual(engines.search(first, "wildflowers")[0]["heading"], "Meadow")

    def test_folder_references_and_cycles(self):
        from search import FolderEngines, new_child
        root = self.folder
        a = new_child(root, "Garden")
        b = new_child(root, "Orchard")
        outside = new_child(root.parent, "Photographs")
        hidden = new_child(root, "Hidden")
        (hidden / ".no-import").touch()
        for folder in (a, b, outside, hidden):
            (folder / "list.txt").write_text("Seeds", encoding="utf-8")
        links = {a / "Trees.lnk": b, b / "Plants.lnk": a, a / "Pictures.lnk": outside}
        for link in links:
            link.touch()
        with patch("search.folder_shortcut", side_effect=links.get):
            engines = FolderEngines(root, root.parent / "cache").refresh()
        self.assertEqual(engines.scope(a, False), {a: (0, False), b: (1, True), outside: (1, True)})
        self.assertEqual(engines.scope(root, True)[b], (1, False))
        self.assertNotIn(hidden, engines.counts)
        self.assertEqual(len(engines.search(a, "seeds")), 3)
        self.assertEqual(len(engines.search(outside, "seeds")), 1)
        for link in links:
            link.unlink()
        engines.refresh()
        self.assertEqual(len(engines.search(a, "seeds")), 1)

    def test_folder_screenshot(self):
        from search import FolderEngines, copy_source, new_child
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Install Pillow for image import")
        folder = new_child(self.folder, "Pictures")
        picture = folder / "Flower.png"
        Image.new("RGB", (80, 30), "white").save(picture)
        engines = FolderEngines(self.folder, self.folder.parent / "cache")
        with patch("search.recognize_image", return_value="Crocus planting") as read:
            engines.refresh()
            engines.refresh()
            read.assert_called_once()
        hit = engines.search(folder, "crocus")[0]
        self.assertTrue(engines.picture(hit))
        self.assertEqual(copy_source(picture, self.folder).read_bytes(), picture.read_bytes())

    def test_picture_snapshot(self):
        from search import read_visual, save_organized, transcribe_image
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Install Pillow for image import")
        capture = self.folder.parent / "Garden.png"
        Image.new("RGB", (64, 40), "white").save(capture)
        with patch("search.recognize_image", return_value="Plant seeds\nKeep dry."):
            rows = read_visual(capture)
        self.assertEqual(rows[0]["heading"], "Plant seeds")
        with patch("search.run_chatgpt", return_value="{}"):
            with self.assertRaises(ValueError):
                transcribe_image(rows[0]["_image"])
        with patch("search.recognize_image", side_effect=ImportError):
            self.assertIn("review", read_visual(capture)[0])
        save_organized(self.folder, capture, rows)
        self.assertEqual((self.folder / "originals" / rows[0]["original"]).read_bytes(), capture.read_bytes())
        self.records = load_notes(self.folder)
        self.assertIn("Plant seeds", self.titles("keep dry"))
        with self.assertRaises(FileExistsError):
            save_organized(self.folder, capture, rows)

    def test_document_exports(self):
        import zipfile
        from search import read_visual
        try:
            import docx
            from PIL import Image
        except ImportError:
            self.skipTest("Install document dependencies")
        picture = self.folder.parent / "jar.png"
        Image.new("RGB", (60, 30), "white").save(picture)
        document = docx.Document()
        document.add_heading("Spring garden", 1)
        document.add_paragraph("Wash tools.")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Beans"
        table.cell(0, 1).text = "March"
        document.add_picture(str(picture))
        word = picture.with_suffix(".docx")
        document.save(word)
        web = picture.with_suffix(".zip")
        with zipfile.ZipFile(web, "w") as out:
            out.writestr("garden.html", '<h1>Spring garden</h1><p>Wash tools.</p><img src="jar.png">')
            out.write(picture, "jar.png")
        with patch("search.recognize_image", return_value="Seed packets"):
            for path in (word, web):
                text, image = read_visual(path)
                self.assertEqual(text["heading"], "Spring garden")
                self.assertIn("Wash tools.", text["content"])
                self.assertIn("Seed packets", image["content"])
                if path == word:
                    self.assertIn("Beans | March", text["content"])

    def test_scanned_document(self):
        from search import read_visual
        try:
            import pypdfium2
            from PIL import Image
        except ImportError:
            self.skipTest("Install PDF dependencies")
        path = self.folder.parent / "journal.pdf"
        page = Image.new("RGB", (100, 80), "white")
        page.save(path, save_all=True, append_images=[page])
        with patch("search.recognize_image", return_value="Seed inventory"):
            rows = read_visual(path)
        self.assertEqual(len(rows), 2)
        self.assertIn("Page 2", rows[1]["heading"])
        self.assertIn("Seed inventory", rows[0]["content"])

    def test_folder_review_keeps_whole_documents(self):
        import tkinter as tk
        from tkinter import ttk
        from deskindex import review_sections
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        rows = [dict(source=name, heading=heading, content=heading, review=flag)
                for name, heading, flag in [("first.md", "Seeds", "Check"),
                                            ("first.md", "Water", ""),
                                            ("second.md", "Pots", "Check")]]
        saved = []

        def save(selected):
            saved.extend(selected)
            return {r["source"] for r in selected}

        review_sections(root, rows, save, batch=True)
        window = root.winfo_children()[0]
        buttons = {b.cget("text"): b for frame in window.winfo_children()
                   for b in frame.winfo_children() if isinstance(b, ttk.Button)}
        buttons["Save ready files"].invoke()
        self.assertFalse(saved)
        buttons["Approve section"].invoke()
        buttons["Save ready files"].invoke()
        self.assertEqual([r["heading"] for r in saved], ["Seeds", "Water"])
        self.assertEqual([r["source"] for r in rows], ["second.md"])


    def test_folder_scan(self):
        from search import scan_folder, save_organized
        incoming = self.folder.parent / "incoming"
        sub = incoming / "nested"
        sub.mkdir(parents=True)
        (incoming / "Seed procedure.md").write_text("# Jar\nKeep dry.", encoding="utf-8")
        (sub / "Seed procedure.md").write_text("Different", encoding="utf-8")
        (sub / "demo.md").write_text("Existing", encoding="utf-8")
        (sub / "tools.csv").write_text("Item,Size\nSpade,Small", encoding="utf-8")
        (sub / "empty.txt").touch()
        excluded = incoming / "excluded"
        excluded.mkdir()
        (excluded / ".no-import").touch()
        (excluded / "hidden.txt").write_text("Hidden", encoding="utf-8")
        paths, rows, issues = scan_folder(incoming, self.folder)
        self.assertEqual(set(paths), {"Seed procedure.md", "tools.csv"})
        self.assertEqual(len(issues), 4)
        self.assertEqual(rows[0]["kind"], "Procedure")
        for row in rows:
            save_organized(self.folder, paths[row["source"]], [row])
        self.assertFalse(scan_folder(incoming, self.folder)[1])
        self.records = load_notes(self.folder)
        self.assertEqual(self.titles("seed procedure")[0], "Jar")
        self.assertIn("Spade", self.titles("spade")[0])

    def test_reviewed_batch_boundaries(self):
        import json
        from search import classify_batch
        rows = [dict(content="Original", heading="Plant") for _ in range(42)]
        outgoing = [dict(id=i+1, text="Edited") for i in range(len(rows))]
        sizes = []

        def classify(prompt):
            self.assertNotIn("Original", prompt)
            items = json.loads(prompt.splitlines()[-1])
            sizes.append(len(items))
            return json.dumps([dict(id=item["id"], category="Garden", kind="Training",
                                    priority="Normal") for item in items])

        result = classify_batch(rows, json.dumps(outgoing), classify)
        self.assertEqual(sizes, [40, 2])
        self.assertEqual([r["content"] for r in result], ["Original"] * 42)
        with self.assertRaises(ValueError):
            classify_batch(rows, json.dumps(outgoing[::-1]), classify)
        self.assertEqual(sizes, [40, 2])


    def test_reviewed_labels_and_coverage(self):
        from contextlib import closing
        import json
        import sqlite3
        from search import (apply_labels, save_organized, coverage, Relevance,
                            group_topics, Document, import_file)
        source = self.folder.parent / "Seed storage.md"
        source.write_text("# Dry seeds\n1. Wait five days.\n2. Seal the jar.\nImage: assets/jar.png",
                          encoding="utf-8")
        images = source.parent / "assets"
        images.mkdir()
        (images / "jar.png").write_bytes(b"sample")
        rows = Document.read(source).sections
        label = dict(id=1, category="Garden", kind="Procedure", priority="High",
                     content="Replace the original instructions.")
        for invalid in ([], [dict(label, id=4)], [dict(label, priority="Unknown")]):
            with self.assertRaises(ValueError):
                apply_labels(rows, json.dumps(invalid))
        selected = apply_labels(rows, json.dumps([label]))
        self.assertEqual(selected[0]["content"], rows[0]["content"])
        self.assertEqual(save_organized(self.folder, source, selected), [])
        with self.assertRaises(FileExistsError):
            import_file(source, self.folder)
        docs = Documents(self.folder)
        records = docs.read(fingerprint(self.folder))
        self.assertIn(selected[0], group_topics(records)["Garden"])
        index = Index(self.folder.parent / "passages.sqlite")
        index.sync(records)
        hit = index.search("seed storage")[0]
        self.assertEqual(hit["priority"], "High")
        self.assertEqual(hit["content"], rows[0]["content"])
        self.assertIn("1/1 linked images", coverage(index, docs))
        low = dict(hit, priority="Low")
        self.assertEqual(Relevance(self.folder.parent).rank("seeds", [low, hit])[0], hit)
        (self.folder / "assets" / "jar.png").unlink()
        with closing(sqlite3.connect(index.path)) as db, db:
            db.execute("DELETE FROM terms WHERE source=?", (source.name,))
        report = coverage(index, docs)
        self.assertIn("Missing image", report)
        self.assertIn("Missing: Dry seeds", report)

    def test_image_boundaries(self):
        from search import asset_path, copy_assets
        self.assertIsNone(asset_path(self.folder, "../other.png"))
        self.assertIsNone(asset_path(self.folder, "notes.txt"))
        (self.folder / "leaf.png").write_bytes(b"first")
        (self.folder.parent / "leaf.png").write_bytes(b"second")
        errors = copy_assets(self.folder.parent / "field.md", self.folder, [dict(content="Image: leaf.png")])
        self.assertTrue(errors)
        self.assertEqual((self.folder / "leaf.png").read_bytes(), b"first")


    def test_reviewed_compilation(self):
        from search import compilation_source, save_compilation
        table = self.folder.parent / "inventory.csv"
        table.write_text("Object,Location\nPot,Shed", encoding="utf-8")
        source = compilation_source([self.file, table])
        self.assertIn("Location: Shed", source)
        self.assertNotIn(table.name, source)
        with self.assertRaises(ValueError):
            save_compilation(self.folder, source, "No guide")
        guide = "## Pot returns\nKeywords: ceramic\nLeave pots in the shed."
        saved = save_compilation(self.folder, source, guide)
        with self.assertRaises(FileExistsError):
            save_compilation(self.folder, source, guide)
        self.assertEqual(saved.read_text(encoding="utf-8"), guide)
        self.records = load_notes(self.folder)
        self.assertIn("Pot returns", self.titles("ceramic"))
        (self.folder / ".no-import").touch()
        with self.assertRaises(ValueError):
            compilation_source([self.file])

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

    def test_file_topics_and_direct_search(self):
        from search import group_topics, import_file, Relevance
        path = self.folder.parent / "07_seed-saving_guide.md"
        path.write_text("# Preparation\nCollect ripe pods.\n## Storage\nKeep dry.", encoding="utf-8")
        import_file(path, self.folder)
        rows = load_notes(self.folder)
        sections = group_topics(rows)["Seed Saving Guide"]
        self.assertEqual([r["heading"] for r in sections], ["Preparation", "Storage"])
        self.assertIn("Plants", group_topics([dict(sections[0], category="Plants")]))
        noise = [dict(source="misc.txt", heading=str(i), content="Seed saving guide")
                 for i in range(100)]
        index = Index(self.folder.parent / "passages.sqlite")
        index.sync(noise + rows)
        model = Relevance(self.folder.parent)
        for query in ("Seed Saving", "seed saving guide"):
            hits = index.search(query, limit=2)
            self.assertEqual([hit["content"] for hit in hits], ["Collect ripe pods.", "Keep dry."])
            model.reward(query, noise[0], 4)
            self.assertEqual(model.rank(query, [noise[0], *hits])[0], hits[0])
            self.assertFalse(any("name_priority" in hit for hit in index.search(query, evidence=True)))

    def test_compact_filename(self):
        path = self.folder / "SeedSavingGuide.txt"
        path.write_text("Collect pods.", encoding="utf-8")
        self.records = load_notes(self.folder)
        self.assertEqual(self.titles("seed saving")[0], path.name)

    def test_title_before_subheading(self):
        self.file.write_text("# Seed Saving Guide\n## First steps\nCollect pods.", encoding="utf-8")
        self.records = load_notes(self.folder)
        self.assertEqual(self.titles("seed saving"), ["Seed Saving Guide / First steps"])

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

    def test_table_snapshot(self):
        from search import import_file, group_topics
        path = self.folder.parent / "seeds.csv"
        path.write_text('Plant,Category,,Color,Color\n"Mint, wild",Herbs,0,Green,Blue\n', encoding="utf-8-sig")
        snapshot = import_file(path, self.folder)
        with self.assertRaises(FileExistsError):
            import_file(path, self.folder)
        path.unlink()
        records = load_notes(self.folder)
        row = group_topics(records)["Herbs"][0]
        self.assertIn("Row 2", row["heading"])
        self.assertIn("Plant: Mint, wild", row["content"])
        self.assertIn("Column 3: 0", row["content"])
        self.assertIn("Color (5): Blue", row["content"])
        self.assertEqual(search_notes(records, "wild", self.folder)[0]["source"], "seeds.csv")
        snapshot.unlink()
        self.assertFalse(search_notes(load_notes(self.folder), "wild", self.folder))

    def test_empty_and_invalid(self):
        from search import import_file
        import csv
        path = self.folder.parent / "plants.tsv"
        for text in ("Plant\tCount", 'Plant\tCount\nMint\t4\n"broken'):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises((ValueError, csv.Error)):
                import_file(path, self.folder)
            self.assertEqual(list(self.folder.iterdir()), [self.file])
        path.write_text("Plant\tCount\nMint\t4", encoding="utf-8")
        import_file(path, self.folder)
        self.assertIn("Count: 4", load_notes(self.folder)[-1]["content"])

    def test_excel(self):
        from search import import_file
        try:
            import openpyxl
            import defusedxml
        except ImportError:
            self.skipTest("Optional Excel readers unavailable")
        path = self.folder.parent / "garden.xlsx"
        book = openpyxl.Workbook()
        book.active.title = "Seeds"
        book.active.append(["Plant", "Count"])
        book.active.append(["Clover", "=2+3"])
        second = book.create_sheet("Flowers")
        second.append(["Plant"])
        second.append([])
        second.append(["Dahlia"])
        book.create_sheet("Draft").sheet_state = "hidden"
        book["Draft"].append(["Plant"])
        book["Draft"].append(["Tulip"])
        book.save(path)
        book.close()
        import_file(path, self.folder)
        rows = [r for r in load_notes(self.folder) if r["source"] == path.name]
        self.assertEqual(len(rows), 2)
        self.assertIn("Count: =2+3", rows[0]["content"])
        self.assertIn("Flowers / Row 3", rows[1]["heading"])

    def test_online_request(self):
        from search import online_answer
        def simulate(args, **options):
            self.assertIn("Mint", options["input"].decode())
            self.assertNotIn("Mint", " ".join(args))
            self.assertIn("--ephemeral", args)
            self.assertEqual(args[args.index("--model")+1], "gpt-6.1-terra")
            self.assertIn('model_reasoning_effort="low"', args)
            Path(args[args.index("-o")+1]).write_text("Mint [1]", encoding="utf-8")
        with patch("shutil.which", return_value="codex"), patch("subprocess.run", side_effect=simulate) as run:
            self.assertEqual(online_answer("Mint?", []), "Mint [1]")
            self.assertIn("No library evidence matched", run.call_args.kwargs["input"].decode())
            run.reset_mock()
            self.assertEqual(online_answer("Mint?", self.records), "Mint [1]")
            run.assert_called_once()

    def test_multi_part_evidence(self):
        from search import echo_options, echo_prompt, gather_evidence
        question = "Compare mint and basil"
        mint, basil = [{"content": name, "source": "Garden", "heading": name}
                       for name in ("Mint", "Basil")]
        rows = gather_evidence(question, lambda q: [basil] if q == "basil" else [mint, mint])
        self.assertEqual(rows, [mint, basil])
        self.assertIn('model_reasoning_effort="medium"', echo_options(question))
        self.assertIn("Best estimate", echo_prompt(question, rows))
        self.assertEqual(gather_evidence(question, lambda q: []), [])

    def test_neural_search_opt_in_and_reuse(self):
        import json
        folder = self.folder.parent / "model"
        folder.mkdir()
        (folder / "config.json").write_text("{}", encoding="utf-8")
        config = self.folder.parent / "neural.json"
        index = Index(self.folder.parent / "neural-test.sqlite", synonyms={})
        rows = [dict(source="Rain notes", heading="Rain", content="Rain falls at night."),
                dict(source="Stars", heading="Stars", content="Stars shine at night.")]
        index.sync(rows)

        class Encoder:
            def __init__(self):
                self.batches = 0
            def encode(self, texts):
                self.batches += 1
                return [self.query(text) for text in texts]
            def query(self, text):
                return [1.0, 0.0] if any(t in text.lower() for t in
                    ("rain", "precipitation")) else [0.0, 1.0]

        encoder = Encoder()
        factory = lambda path, signature: encoder
        self.assertFalse(index.search("precipitation"))
        index.neural.prepare(factory)
        self.assertFalse(index.search("precipitation"))
        config.write_text(json.dumps({"model": str(folder)}), encoding="utf-8")
        index.neural.prepare(factory)
        hits = index.search("precipitation", evidence=True)
        self.assertEqual(hits[0]["source"], "Rain notes")
        self.assertEqual(hits[0]["match_type"], "neural")
        self.assertGreater(hits[0]["neural_similarity"], 0.99)
        self.assertFalse(index.search('"precipitation"'))
        self.assertFalse(index.search("precipitation", neural=False))
        self.assertFalse(index.search("precipitation", source="Stars"))
        batches = encoder.batches
        index.neural.invalidate()
        index.neural.prepare(factory)
        self.assertEqual(encoder.batches, batches)
        index.sync(rows[:1])
        index.neural.prepare(factory)
        self.assertEqual(len(index.search("precipitation")), 1)
        config.write_text('{"model": null}', encoding="utf-8")
        self.assertFalse(index.search("precipitation"))

    def test_local_encoder_never_requests_remote_models(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import Mock
        from search import LocalEncoder
        model = Mock()
        module = SimpleNamespace(SentenceTransformer=Mock(return_value=model))
        with patch.dict(sys.modules, {"sentence_transformers": module}):
            LocalEncoder(self.folder)
        module.SentenceTransformer.assert_called_once_with(
            str(self.folder), device="cpu", local_files_only=True, trust_remote_code=False)

    def test_neural_model_change_rebuilds_vectors(self):
        import json
        folder = self.folder.parent / "model"
        folder.mkdir()
        settings = folder / "config.json"
        settings.write_text("{}", encoding="utf-8")
        (self.folder.parent / "neural.json").write_text(
            json.dumps({"model": str(folder)}), encoding="utf-8")
        index = Index(self.folder.parent / "changed.sqlite")
        index.sync(self.records)

        class Encoder:
            def __init__(self):
                self.calls = 0
            def encode(self, texts):
                self.calls += 1
                return [[1.0, 0.0] for _ in texts]

        encoder = Encoder()
        factory = lambda path, signature: encoder
        index.neural.prepare(factory)
        calls = encoder.calls
        settings.write_text('{"revision": 2}', encoding="utf-8")
        index.neural.prepare(factory)
        self.assertGreater(encoder.calls, calls)

    def test_hybrid_search_learns_local_context(self):
        index = Index(self.folder.parent / "hybrid.sqlite")
        rows = []
        for term in ("automobile", "car"):
            for n in range(4):
                rows.append(dict(source=f"{term} {n}", heading=term,
                                 content="Engine highway fuel transmission."))
        for n in range(8):
            rows.append(dict(source=f"Garden {n}", heading="Garden",
                             content="Seed compost soil watering."))
        index.sync(rows)
        hits = index.search("automobile", 20)
        self.assertTrue(any(row["heading"] == "car" and row.get("semantic_similarity", 0) > 0
                            for row in hits))
        self.assertEqual(hits[0]["heading"], "automobile")
        self.assertTrue(all(row["heading"] == "automobile" for row in index.search('"automobile"')))
        scoped = index.search("automobile", 20, source="car 0")
        self.assertEqual([row["source"] for row in scoped], ["car 0"])
        index.sync([row for row in rows if row["heading"] != "car"])
        self.assertFalse(any(row["heading"] == "car" for row in index.search("automobile", 20)))

    def test_hybrid_index_migrates_on_unchanged_snapshot(self):
        import sqlite3
        from contextlib import closing
        index = Index(self.folder.parent / "migration.sqlite")
        index.sync(self.records)
        with closing(sqlite3.connect(index.path)) as db, db:
            db.execute("DELETE FROM semantic_version")
            db.execute("DELETE FROM semantic_vectors")
        self.assertEqual(index.sync(self.records), (0, 0))
        with closing(sqlite3.connect(index.path)) as db:
            self.assertEqual(db.execute("SELECT version FROM semantic_version").fetchone()[0], 1)

    def test_subquestion_coverage_survives_ranking(self):
        from search import Relevance, question_parts
        index = Index(self.folder.parent / "coverage.sqlite")
        rows = [dict(source=f"Mint {n}", heading="Mint care",
                     content=f"Mint needs water in pot {n}.") for n in range(8)]
        rows.append(dict(source="Basil", heading="Basil care", content="Basil needs sunlight."))
        index.sync(rows)
        model = Relevance(self.folder)
        question = "Compare mint and basil"
        self.assertEqual(question_parts(question), ["mint", "basil"])
        lookup = lambda q: index.search(q, 20, evidence=True, pool=True)
        hits = model.evidence(question, lookup, limit=2)
        self.assertEqual({row["heading"] for row in hits}, {"Mint care", "Basil care"})

    def test_question_boundaries(self):
        from search import question_parts
        self.assertEqual(question_parts("Where is mint? How much basil?"),
                         ["Where is mint", "How much basil"])
        self.assertEqual(question_parts("How do I grow mint and basil?"),
                         ["How do I grow mint and basil"])
        self.assertEqual(question_parts('"mint and basil"'), ['"mint and basil"'])

    def test_compilation_review_window(self):
        import tkinter as tk
        from deskindex import DeskIndex, compile_files
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Desktop unavailable")
        self.addCleanup(root.destroy)
        root.withdraw()
        app = DeskIndex(root, self.folder)
        (self.folder.parent / ".private").touch()
        with patch("deskindex.filedialog.askopenfilenames", return_value=[str(self.file)]), patch(
                "deskindex.messagebox.askyesno", return_value=False) as consent, patch(
                "search.run_chatgpt", return_value="## First draft\nPlant tulips.") as provider:
            compile_files(root, self.folder, app.reload)
            window = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))
            action = next(w for w in window.winfo_children() if isinstance(w, tk.Button))
            editor = next(w for w in window.winfo_children() if isinstance(w, tk.Frame)).winfo_children()[-1]
            action.invoke()
            provider.assert_not_called()
            editor.delete("1.0", "end")
            editor.insert("1.0", "Plant tulips.")
            consent.return_value = True
            action.invoke()
            root.after(400, root.quit)
            root.mainloop()
            self.assertTrue(provider.call_args.args[0].endswith("Plant tulips."))
            self.assertNotIn(SAMPLES, provider.call_args.args[0])
            self.assertFalse(list(self.folder.glob("guide-*.md")))
            self.assertEqual(action["text"], "Save and index guide")
            editor.insert("end", " Use compost.")
            action.invoke()
            self.assertEqual(app.index.search("compost")[0]["heading"], "First draft")
            app.query.set("compost")
            consent.return_value = False
            with patch("deskindex.answer_in_tab") as answer:
                app.ask()
                answer.assert_not_called()

    def test_toolbar_and_navigation(self):
        import tkinter as tk
        from deskindex import DeskIndex
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Desktop unavailable")
        root.withdraw()
        self.addCleanup(root.destroy)
        app = DeskIndex(root, self.folder)
        toolbar = app.toolbar
        for category in ("File", "Edit", "View", "Search", "AI", "Options", "Help"):
            self.assertIn(category, toolbar.menus)
        toolbar.replace("tripod")
        toolbar.replace("bicycle")
        toolbar.back.invoke()
        self.assertEqual(app.query.get(), "tripod")
        toolbar.forward.invoke()
        self.assertEqual(app.query.get(), "bicycle")
        toolbar.back.invoke()
        toolbar.transform(True)
        self.assertEqual(app.query.get(), '"tripod"')
        self.assertEqual(toolbar.forward["state"], "disabled")
        app.results.close()
        self.assertEqual(app.query.get(), "tripod")
        toolbar.transform(False)
        self.assertEqual(app.query.get(), "article tripod")
        with patch.object(root, "clipboard_get", return_value="mint leaves"):
            toolbar.paste_search()
        self.assertEqual(app.query.get(), "mint leaves")

    def test_tray_uses_and_releases_application_icon(self):
        from unittest.mock import MagicMock
        from deskindex import NotificationIcon, set_application_icon
        root = MagicMock()
        set_application_icon(root, self.folder / "garden.ico")
        root.iconbitmap.assert_called_once_with(default=root.tray_icon_path)
        gui, api, constants = MagicMock(), MagicMock(), MagicMock()
        gui.LoadImage.return_value = 101
        api.GetSystemMetrics.return_value = 20
        with patch.dict("sys.modules", win32gui=gui, win32api=api, win32con=constants):
            tray = NotificationIcon("Garden", 202, root.tray_icon_path)
            tray.loop()
            self.assertIsNone(tray.error)
            gui.LoadImage.assert_called_once_with(0, root.tray_icon_path, constants.IMAGE_ICON,
                                                  20, 20, constants.LR_LOADFROMFILE)
            self.assertEqual(tray.data[4], 101)
            gui.DestroyIcon.assert_called_once_with(101)
            fallback = NotificationIcon("Garden", 202)
            fallback.loop()
            self.assertEqual(fallback.data[4], 202)
            gui.DestroyIcon.assert_called_once_with(101)

    def test_tray_defaults_and_failure(self):
        import tkinter as tk
        from deskindex import TrayControl
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Desktop unavailable")
        root.withdraw()
        self.addCleanup(root.destroy)
        tray = TrayControl(root, self.folder, lambda: None)
        self.assertFalse(any(v.get() for v in tray.options.values()))
        tray.options["close"].set(True)
        with patch.object(tray, "register", side_effect=OSError("No tray")), patch.object(
                root, "deiconify") as restore, patch("deskindex.messagebox.showerror") as warning:
            tray.close()
            restore.assert_called_once()
            warning.assert_called_once()
        tray.options["close"].set(False)
        with patch.object(root, "destroy") as exit_app:
            tray.close()
            exit_app.assert_called_once()


    def test_background_tabs(self):
        import tkinter as tk
        from deskindex import DeskIndex
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Desktop unavailable")
        self.addCleanup(root.destroy)
        root.attributes("-alpha", 0)
        app = DeskIndex(root, self.folder)
        root.update()
        app.entry.focus_force()
        app.query.set("mint")
        pending = []
        with patch("deskindex.online_answer", return_value="Fresh herbs") as provider, patch(
                "threading.Thread") as thread:
            thread.return_value.start.side_effect = lambda: pending.append(thread.call_args.kwargs["target"])
            app.entry.event_generate("<Control-Return>")
            self.assertEqual(app.results.active, ("Echo", "mint"))
            self.assertFalse(any(isinstance(w, tk.Toplevel) for w in root.winfo_children()))
            app.query.set("bike")
            app.entry.event_generate("<Return>")
            pending.pop()()
            root.after(170, root.quit)
            root.mainloop()
            self.assertEqual(app.results.active, ("Search", "bike"))
            page = app.results.open(("Echo", "mint"))
            self.assertIn("Fresh herbs", page["box"].get("1.0", "end"))
            provider.assert_called_once()
            app.results.close()
            app.query.set("mint")
            app.ask()
            app.results.close()
            pending.pop()()
            self.assertNotIn(("Echo", "mint"), app.results.pages)

    def test_learned_order(self):
        from search import Relevance
        rows = [dict(source="Garden", heading=str(i), content=f"Mint {i}") for i in range(12)]
        model = Relevance(self.folder)
        for _ in range(10):
            model.reward("Mint leaves", rows[-1], 4)
        restored = Relevance(self.folder)
        self.assertEqual(restored.rank(" MINT  leaves ", rows).index(rows[-1]), 4)
        self.assertEqual(restored.rank("Mint", rows), rows)
        self.assertEqual(Relevance(self.folder.parent).rank("Mint leaves", rows), rows)
        rows[-1]["content"] = "Basil"
        self.assertEqual(restored.rank("Mint leaves", rows), rows)

    def test_related_queries(self):
        from search import Relevance
        model = Relevance(self.folder)
        rows = [dict(source="Guide", heading=str(i), content=f"Entry {i}") for i in range(6)]
        model.reward("bike tire repair", rows[-1], 8)
        self.assertEqual(model.rank("bike tire repair", rows).index(rows[-1]), 1)
        for query in ("repair bicycle tire", "How do I repair a bike tire?", "bike tire"):
            self.assertLess(model.rank(query, rows).index(rows[-1]), 5)
            self.assertGreater(model.rank(query, rows).index(rows[-1]), 1)
        for query in ("bike trip", "bike tire repair 8", "do not repair bike tire"):
            self.assertEqual(model.rank(query, rows), rows)

    def test_echo_prefers_learned_sections(self):
        from search import Relevance
        model = Relevance(self.folder)
        index = Index(self.folder.parent / "evidence.sqlite")
        rows = [dict(source=f"Plot {i}", heading="Mint garden",
                     content=f"Mint garden bed {i} " + "flower " * 220) for i in range(8)]
        index.sync(rows)
        def lookup(q):
            return index.search(q, 20, evidence=True, pool=True)
        question = "How do I find garden mint?"
        candidates = lookup(question)
        target = candidates[6]
        full = next(row for row in rows if row["source"] == target["source"])
        self.assertNotEqual(full["content"], target["content"])
        self.assertNotIn(target, model.evidence(question, lookup))
        model.reward("mint garden", full, 12)
        for offline in (True, False):
            selected = model.evidence(question, lookup, offline=offline)
            self.assertIn(target, selected)
            self.assertEqual(len(selected), 5)
        self.assertFalse(model.evidence("volcano", lookup))

    def test_result_gestures(self):
        import tkinter as tk
        from deskindex import DeskIndex
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Desktop unavailable")
        self.addCleanup(root.destroy)
        root.attributes("-alpha", 0)
        self.file.write_text("".join(f"# Plot {i}\nMint bed {i}\n" for i in range(6)), encoding="utf8")
        app = DeskIndex(root, self.folder)
        app.query.set("mint")
        app.submit()
        root.update()
        cards = app.cards.cards
        self.assertEqual([c["open"] for c in cards], [True]*2 + [False]*4)
        self.assertFalse(any(c["credit"] for c in cards))
        card = cards[4]
        box = app.box
        def click(index):
            box.see(index)
            root.update()
            x, y, w, h = box.bbox(index)
            for event in ("<Button-1>", "<ButtonRelease-1>"):
                box.event_generate(event, x=x+1, y=y+h//2)
            root.update()
        click(card["start"])
        self.assertTrue(card["open"])
        self.assertEqual(card["credit"], 2)
        click(card["body"])
        box.tag_add("sel", card["body"], card["end"])
        with patch.object(box, "clipboard_clear"), patch.object(box, "clipboard_append") as copy:
            box.event_generate("<<Copy>>")
            copy.assert_called_once()
        self.assertEqual(card["credit"], 4)
        winner = card["row"]["heading"]
        app.submit()
        self.assertEqual(cards[2]["row"]["heading"], winner)

    def test_core_without_models(self):
        from deskindex import echo_provider
        from search import EchoCore
        name, answer = echo_provider(True, False, None)
        self.assertEqual(name, "Echo Core")
        with patch("subprocess.run") as process, patch("http.client.HTTPConnection") as server:
            reply = answer("How do I make mint lemonade?", self.records)
            self.assertIn("combine the juice", reply)
            self.assertIn("[4]", reply)
            self.assertIn("no direct match", answer("Volcano?", self.records))
            process.assert_not_called()
            server.assert_not_called()
        rows = [dict(heading="Water pump", content="1. Disconnect power.\n2. Remove the cover.")]
        self.assertIn("1. Disconnect power.\n2. Remove the cover. [1]",
                      EchoCore.answer("How do I service the water pump?", rows))

    def test_core_scope_and_coverage(self):
        from search import EchoCore
        rows = [dict(heading="Garden", content="Plot 8 has ten herbs. Plot 9 has six herbs.")]
        self.assertNotIn("ten herbs", EchoCore.answer("Plot 9 herbs?", rows))
        self.assertIn("no direct match", EchoCore.answer("Plot 2 herbs?", rows))
        rows = [dict(heading="Mint", content="Price: 12"), dict(heading="Basil", content="Price: 15")]
        result = EchoCore.answer("Compare mint versus basil", rows)
        self.assertIn("Price: 12 [1]", result)
        self.assertIn("Price: 15 [2]", result)
        self.assertIn("Partial match", EchoCore.answer("Mint yield?", rows))
        self.assertIn("Quantity", EchoCore.answer("How much is mint?", rows))

    def test_learned_alias_and_links(self):
        from search import EchoCore, Relevance
        model = Relevance(self.folder)
        rows = [dict(source="A", heading="Tire repair", content="Patch the puncture."),
                dict(source="B", heading="Tire pressure", content="Check before a trip.")]
        model.relate(rows)
        index = Index(self.folder / "sample.sqlite")
        index.learning = model
        index.sync(rows)
        model.reward("puncture repair", rows[0], 4)
        self.assertFalse(model.aliases(["puncture"]))
        model.reward("puncture repair", rows[0], 2)
        self.assertEqual(model.aliases(["puncture"]), {"puncture": ["tire"]})
        self.assertFalse(Relevance(self.folder.parent).aliases(["puncture"]))
        self.assertIn("pressure", model.related("tire"))
        self.assertEqual(len(index.search("puncture")), 2)
        self.assertEqual(len(index.search('"puncture"')), 1)
        passages = model.evidence("puncture", lambda q: index.search(q, evidence=True, pool=True), offline=True)
        self.assertIn("puncture ~ tire", EchoCore.answer("puncture", passages))
        model.relate([])
        self.assertFalse(model.aliases(["puncture"]))

    def test_conflicting_evidence(self):
        from search import EchoCore
        rows = [dict(heading="Tool rental", content=f"Limit: {days} days") for days in (4, 7)]
        reply = EchoCore.answer("Tool rental limit?", rows)
        self.assertIn("Possible conflict", reply)
        self.assertIn("4 days [1]", reply)
        self.assertIn("7 days [2]", reply)
        rows[1]["heading"] = "Boat rental"
        self.assertNotIn("Possible conflict", EchoCore.answer("rental limit", rows))
        rules = [dict(heading="Pool", content=f"Swimming is {word}allowed.") for word in ("", "not ")]
        self.assertIn("Possible conflict", EchoCore.answer("Swimming allowed?", rules))

    def test_conditional_paths(self):
        from search import EchoCore
        instructions = ["If light is on, check paper.", "If light is not on:",
                        "1. Check power.", "2. Restart."]
        rows = [dict(heading="Printer", content="\n".join(instructions))]
        reply = EchoCore.answer("What if the light is not on?", rows)
        self.assertNotIn("check paper", reply)
        self.assertIn("2. Restart.", reply)
        self.assertIn("Which condition", EchoCore.answer("How do I fix the printer?", rows))

    def test_followup_scope(self):
        from search import EchoCore
        self.assertIn("pump", EchoCore.follow_up("Where is it?", "pump"))
        self.assertEqual(EchoCore.follow_up("Where is it?", None), "Where is it?")
        self.assertEqual(EchoCore.follow_up("How much is mint?", "pump"), "How much is mint?")

    def test_spelling_keeps_evidence_identity(self):
        index = Index(self.folder.parent / "passages.sqlite")
        rows = index.search("lemonadex", evidence=True, pool=True)
        self.assertTrue(rows[0]["result_id"])

    def test_links_and_scope(self):
        from search import Relevance
        model = Relevance(self.folder)
        first = dict(source="A", heading="Irrigation pump", content="Install the filter.")
        second = dict(source="B", heading="Pump maintenance", content="Check irrigation weekly.")
        model.relate([first, second])
        def lookup(query):
            return [second] if query == "pump" else [first]
        rows = model.evidence("irrigation", lookup, offline=True)
        self.assertEqual([r["source"] for r in rows], ["A", "B"])
        self.assertEqual(model.evidence("irrigation", lookup, scoped=True, offline=True), [first])
        self.assertEqual(model.evidence("irrigation", lookup), [first])

    def test_sentence_proximity(self):
        from search import EchoCore
        rows = [dict(heading="Plants", content="Mint grows near the side of the garden. Mint garden care.")]
        self.assertIn("Mint garden care. [1]", EchoCore.answer("Mint garden", rows))

    def test_switch_states(self):
        from search import EchoCore
        rows = [dict(heading="Lamp", content="If switch is on, check bulb.\nIf switch is off, press switch.")]
        result = EchoCore.answer("What if the switch is off?", rows)
        self.assertIn("press switch", result)
        self.assertNotIn("check bulb", result)

    def test_excluded_subtree(self):
        from search import import_file
        archive = self.folder.parent / "excluded"
        nested = archive / "drafts"
        nested.mkdir(parents=True)
        (archive / ".no-import").touch()
        note = nested / "example.md"
        note.write_text("Fictional draft", encoding="utf-8")
        with self.assertRaises(ValueError):
            import_file(note, self.folder)
        with self.assertRaises(ValueError):
            fingerprint(nested)
        self.assertFalse((self.folder / note.name).exists())

    def test_evidence_metadata_and_word_forms(self):
        from search import EchoCore
        index = Index(self.folder.parent / "examples.sqlite")
        index.sync([dict(source="Notebook", heading="Paper models",
                         keywords="craft design", content="Fold the corners inward."),
                    dict(source="Journal", heading="Design", content="A sketch.")])
        hits = index.search("craft folding method", evidence=True, pool=True)
        self.assertEqual([row["source"] for row in hits], ["Notebook"])
        self.assertIn("Fold the corners inward. [1]", EchoCore.answer("craft folding method", hits))
        self.assertFalse(index.search("craft spacecraft"))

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
