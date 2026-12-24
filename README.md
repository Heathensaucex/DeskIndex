# DeskIndex

A local desktop search engine for Markdown and plain text. Type a few letters to search across files, star useful sections, or revisit entries you clicked in Recent. The app runs offline with Python's standard library.

## Try it

Use Python 3.10+ with Tkinter and SQLite FTS5 including the trigram tokenizer. From this folder run:

```sh
python deskindex.py
```

The first launch creates a small fictional field notebook. Try these queries:

| Search | What it demonstrates |
| --- | --- |
| `"blue hour"` | Phrase matching |
| `bike` | Synonym expansion to bicycle and cycling |
| `dowsill` | Substring matching inside windowsill |
| `mint` | A title match outranks a passing mention |

Press **Ctrl+L** to select the search and **Esc** to clear it. Click a section to add it to Recent. **A−** and **A+** change the reading size.

## Index your own files

Place UTF-8 `.md` or `.txt` files directly in `~/.deskindex/notes/` and click **Reload**. Headings with one to three hash marks divide files into searchable sections. An optional `Keywords:` line adds search terms without cluttering the reading view. Use distinct headings in each file because favorites use the filename and heading as their key.

## How the engine works

1. A fingerprint of filenames, sizes and modification times tells the loader when to rebuild the SQLite index.
2. A Porter-tokenized FTS5 table handles stems and prefixes. BM25 weights headings six times and keywords four times as heavily as body text.
3. A second trigram index catches partial words. A broader query adds synonyms. Results are merged in that order, with duplicate sections removed.
4. A 160 ms typing delay limits repeated searches. The desktop view renders the top 60 sections.

The index and reading history live in local SQLite files under `~/.deskindex/`. The index includes a plaintext copy of indexed content. Reload after removing a document to refresh search results.

## Tests

```sh
python -m unittest -v
```

The tests use temporary folders and fictional examples.
