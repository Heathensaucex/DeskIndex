from pathlib import Path
import re
import sqlite3
from contextlib import closing

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "get", "how", "i", "in", "into", "is", "it", "me", "my",
    "of", "on", "or", "our", "s", "t", "that", "the", "their", "them", "they",
    "this", "to", "up", "what", "when", "where", "who", "why", "with", "you",
    "your",
}

SYNONYMS = {
    "bike": ["bicycle", "cycling"],
    "bicycle": ["bike", "cycling"],
    "garden": ["plants", "gardening"],
    "camera": ["photo", "photography"],
}
PREFIX_HINTS = {"guide": ["guide", "tutorial"], "recipe": ["recipe", "ingredients"]}


def _split_markdown_sections(text: str, source_name: str) -> list[dict[str, str]]:
    clean_text = text.replace("\ufeff", "")
    lines = clean_text.splitlines()
    sections: list[dict[str, str]] = []
    current_heading = source_name
    current_keywords = ""
    buffer: list[str] = []

    def flush() -> None:
        content = "\n".join(buffer).strip()
        if content:
            sections.append(
                {
                    "source": source_name,
                    "heading": current_heading,
                    "keywords": current_keywords,
                    "content": content,
                }
            )

    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("#") and not stripped.startswith("####"):
            flush()
            current_heading = stripped.lstrip("#").strip() or source_name
            buffer = []
            current_keywords = ""
        elif stripped.lower().startswith("keywords:"):
            current_keywords = stripped.split(":", 1)[1].strip()
        else:
            buffer.append(line)

    flush()
    return sections


def _notes_fingerprint(notes_dir: Path) -> str:
    parts: list[str] = []
    for path in sorted(notes_dir.glob("*")):
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in {".md", ".txt"}:
            stat = path.stat()
            parts.append(f"{path.name}:{stat.st_mtime_ns}:{stat.st_size}")
    return "|".join(parts)


def _connect_db(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def _rebuild_index(conn: sqlite3.Connection, notes_dir: Path, fingerprint: str) -> list[dict[str, str]]:
    conn.execute("DROP TABLE IF EXISTS notes_fts;")
    conn.execute("DROP TABLE IF EXISTS notes_trigram;")
    conn.execute("DROP TABLE IF EXISTS meta;")
    conn.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);")
    conn.execute(
        "CREATE VIRTUAL TABLE notes_fts USING fts5("
        "source, heading, keywords, content, "
        "tokenize='porter unicode61', "
        "prefix='2 3 4'"
        ");"
    )
    conn.execute(
        "CREATE VIRTUAL TABLE notes_trigram USING fts5("
        "source, heading, keywords, content, "
        "tokenize='trigram'"
        ");"
    )

    records: list[dict[str, str]] = []
    for path in sorted(notes_dir.glob("*")):
        if not path.is_file() or path.is_symlink() or path.suffix.lower() not in {".md", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8-sig", errors="replace").replace("\ufeff", "")
        for sec in _split_markdown_sections(text, path.name):
            records.append(sec)
            row = (sec["source"], sec["heading"], sec["keywords"], sec["content"])
            conn.execute(
                "INSERT INTO notes_fts (source, heading, keywords, content) VALUES (?, ?, ?, ?);",
                row,
            )
            conn.execute(
                "INSERT INTO notes_trigram (source, heading, keywords, content) VALUES (?, ?, ?, ?);",
                row,
            )

    conn.execute("INSERT INTO meta (k, v) VALUES ('fingerprint', ?);", (fingerprint,))
    conn.commit()
    return records


def load_notes(notes_dir: Path) -> list[dict[str, str]]:
    notes_dir.mkdir(parents=True, exist_ok=True)

    db_path = notes_dir.parent / "kb_index.sqlite"
    fingerprint = _notes_fingerprint(notes_dir)

    with closing(_connect_db(db_path)) as conn:
        try:
            row = conn.execute("SELECT v FROM meta WHERE k = 'fingerprint';").fetchone()
            cached_fp = row[0] if row else ""
            has_fts = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='notes_fts';"
            ).fetchone()
            has_tri = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='notes_trigram';"
            ).fetchone()
        except sqlite3.Error:
            cached_fp = ""
            has_fts = None
            has_tri = None

        if cached_fp != fingerprint or not has_fts or not has_tri:
            return _rebuild_index(conn, notes_dir, fingerprint)

        rows = conn.execute(
            "SELECT source, heading, keywords, content FROM notes_fts ORDER BY rowid;"
        ).fetchall()
        return [
            {"source": r[0], "heading": r[1], "keywords": r[2], "content": r[3]}
            for r in rows
        ]


def _parse_query_prefix(query: str) -> tuple[str | None, str]:
    match = re.match(r"^\s*(guide|recipe)\s*:\s*(.*)$", query, flags=re.IGNORECASE)
    if match:
        return match.group(1).lower(), match.group(2).strip()
    return None, query.strip()


def _extract_tokens(text: str, keep_stopwords: bool = False) -> list[str]:
    raw = re.findall(r"[a-z0-9]+", text.lower())
    tokens = [t for t in raw if len(t) >= 2 or t.isdigit()]
    if keep_stopwords:
        return tokens
    filtered = [t for t in tokens if t not in STOPWORDS]
    return filtered or tokens


def _build_fts_queries(query: str) -> tuple[str, str, str, list[str]]:
    prefix, cleaned = _parse_query_prefix(query)

    # Extract quoted exact phrases first (e.g. "blue hour")
    phrases = [p.strip() for p in re.findall(r'"([^"]+)"', cleaned) if p.strip()]
    remainder = re.sub(r'"[^"]+"', " ", cleaned)
    core_tokens = _extract_tokens(remainder, keep_stopwords=False)
    if not core_tokens and not phrases and not prefix:
        return "", "", "", []

    id_tokens = [t for t in core_tokens if re.fullmatch(r"\d{3,}", t)]

    strict_parts: list[str] = []
    if prefix in PREFIX_HINTS:
        hint_or = " OR ".join(f'"{h}"*' for h in PREFIX_HINTS[prefix])
        strict_parts.append(f"({hint_or})")
    for ph in phrases:
        strict_parts.append(f'"{ph}"')
    for tok in core_tokens[:6]:
        strict_parts.append(f'"{tok}"*')
    strict_query = " AND ".join(strict_parts) if strict_parts else ""

    expanded: list[str] = []
    seen: set[str] = set()
    for ph in phrases:
        expanded.append(f'"{ph}"')
    for tok in id_tokens + core_tokens:
        if tok not in seen:
            expanded.append(f'"{tok}"*')
            seen.add(tok)
        for syn in SYNONYMS.get(tok, []):
            if syn not in seen:
                expanded.append(f'"{syn}"*')
                seen.add(syn)

    if prefix in PREFIX_HINTS:
        for hint in PREFIX_HINTS[prefix]:
            if hint not in seen:
                expanded.append(f'"{hint}"*')
                seen.add(hint)

    broad_query = " OR ".join(expanded)
    trigram_terms = [t for t in id_tokens + core_tokens if len(t) >= 3]
    trigram_query = " OR ".join(f'"{t}"' for t in trigram_terms[:5])
    return strict_query, broad_query, trigram_query, core_tokens + phrases


def _run_fts(conn: sqlite3.Connection, table: str, fts_query: str, limit: int) -> list[dict[str, str]]:
    if not fts_query:
        return []
    rows = conn.execute(
        f"SELECT source, heading, keywords, content, "
        f"snippet({table}, 3, '[', ']', '...', 28) AS hit_snippet, "
        f"bm25({table}, 1.0, 6.0, 4.0, 1.0) AS score "
        f"FROM {table} "
        f"WHERE {table} MATCH ? "
        f"ORDER BY score "
        f"LIMIT ?;",
        (fts_query, limit),
    ).fetchall()
    return [
        {
            "source": r[0],
            "heading": r[1],
            "keywords": r[2],
            "content": r[3],
            "snippet": r[4],
        }
        for r in rows
    ]


def search_notes(records: list[dict[str, str]], query: str, notes_dir: Path, limit: int = 30) -> list[dict[str, str]]:
    if not records:
        return []

    strict_q, broad_q, trigram_q, tokens = _build_fts_queries(query)
    if not strict_q and not broad_q and not trigram_q:
        return records[:limit]

    db_path = notes_dir.parent / "kb_index.sqlite"
    merged: list[dict[str, str]] = []
    seen_keys: set[tuple[str, str, str]] = set()

    def add_hits(hits: list[dict[str, str]]) -> None:
        for h in hits:
            key = (h["source"], h["heading"], h["content"])
            if key not in seen_keys:
                seen_keys.add(key)
                merged.append(h)
                if len(merged) >= limit:
                    break

    try:
        with closing(_connect_db(db_path)) as conn:
            if strict_q:
                add_hits(_run_fts(conn, "notes_fts", strict_q, limit))
            if len(merged) < limit and trigram_q:
                add_hits(_run_fts(conn, "notes_trigram", trigram_q, limit))
            if len(merged) < limit and broad_q:
                add_hits(_run_fts(conn, "notes_fts", broad_q, limit * 2))
        if merged or not tokens:
            return merged[:limit]
    except sqlite3.Error:
        pass

    scored: list[tuple[int, dict[str, str]]] = []
    for rec in records:
        haystack = f"{rec['heading']} {rec.get('keywords', '')} {rec['content']}".lower()
        score = sum(1 for tok in tokens if tok.lower() in haystack)
        if score > 0:
            scored.append((score, rec))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored[:limit]]
