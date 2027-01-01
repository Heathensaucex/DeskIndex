# DeskIndex

**Working alpha** | Lightweight offline desktop search

When the answer you need could be in a note, a spreadsheet or a longer guide,
finding the right file can take more time than finding the answer itself.

DeskIndex lets you bring those sources into personal libraries and search them
entirely offline. Results take you to a specific section or spreadsheet row.
Echo Core can extract answers directly from your library. Local and online
language models are optional.

## Menus and navigation

The first icon lists your open tabs. The arrows and **Alt+Left / Right**
revisit searches without repeating online requests. **Ctrl+Tab** cycles
through open tabs. Use **Search** to paste a query for offline search,
quote an exact phrase, or find article references. **Ctrl+F** finds text
inside the current results, including collapsed sections.

**File** groups library and import actions. **Edit** includes clipboard
commands and custom answers. **View** contains text size and saved views.
**AI** contains neural search, training, document organization and answer
providers. **Help** includes the guide and keyboard shortcuts.

### Windows notification area

To use your own icon for the window and tray, place a multi-size
`deskindex.ico` beside `deskindex.py` before launching the application.

With `pywin32` installed, **Options** has two independent preferences per
library. **Minimize to system tray** hides the window on minimize.
**Keep running in tray when closed** hides it on close. Both start off.
Click the notification icon to restore, or right-click for Open, Quick
search or Exit. Check the hidden icon area if necessary. If registration
fails, DeskIndex keeps the window open.

Monitoring, active training and previously authorized cloud cleanup can
continue while hidden. Stop and save training before quitting. **Ctrl+Q**
or **File → Exit DeskIndex** quits regardless of these settings.

## Find a reference first

Search for **orchid article**, **orchid wiki** or **reference 412** to show
numbered references before ordinary notes. Click **Copy** beside the number
to use it in another catalog. Leading zeros survive copying. A direct
number lookup ignores zero padding and never guesses a different number.
Suggested matches use saved wording or spelling similarity. Verify the
original before relying on a suggestion.

Give a document a heading such as `Article 00412 Orchid pots` or add one
line per entry to a text catalog, such as `00412 | Orchid pots — Clay containers`.
Refresh after editing. Folder results respect the current scope. Quoted
phrases and index searches keep ordinary search behavior.

**Insights** is off by default. Enabling it stores up to 180 characters
of each submitted query in plain text in that scope's local database.
Avoid sensitive queries. Review frequent searches, first selections below
the top three and missing references. A repeat search that finds the
reference clears its gap while preserving past counts. These signals
measure search behavior and cannot establish answer accuracy.
Turning tracking off pauses collection. Clear history removes the Insights
records and leaves ranking preferences intact.

## Search Indexer

Open **Search Indexer** for offline folder search. Use **Open folder** to
arrange files manually or **Choose root** to select an existing tree.
The root combines all descendants. Each subfolder starts with its direct
files and any references. Toggle **Include subfolders** to widen a search.
Each directory has a separate SQLite index. Among direct matches, level
zero comes first. Each nested folder or reference adds one level.

On Windows, install `pywin32` for **Link folder**. You can also put a
local folder shortcut inside the tree manually. Refresh after moving files
or changing links. Only add trusted references. Shared targets appear once
per search and links inside external folders are ignored.

Use **Copy files to folder** for entire originals or **Save excerpt** to
edit selected text into a new note. Folder search keeps its local caches
separate from library chat. Removing a link changes the search scope but
does not erase cached data. **Help** opens a longer guide on demand.

### Quick search and overrides

On Windows, press **Ctrl+Shift+Space** while DeskIndex is running. If
another application owns the shortcut, use **Quick search** instead.
Start with the selected folder's direct files or the active library when
Search Indexer is closed. Press Enter, then **All folders** to search the
configured root, descendants and linked directories. Double-click a result
to copy its reference number or text. Escape closes the floating window.

**Edit search** saves an answer for the exact query, ignoring case and
repeated spaces. Each library and folder scope has separate versions.
Select a previous version and save to restore it. Save empty text to reset.
A locked answer replaces regular results and bypasses AI for that search.
Unlock it separately before changing it. **Use as local AI example** lets
offline answers draw on that correction for similar questions. Examples
can also be added manually to an online advice preview before confirmation.
This feature supplies context without retraining the model.

### Folder monitoring and recovery

With **Monitor** enabled, the app checks the active tree and links about
every seven seconds, even after closing the folder browser. Disable it to
refresh on opening Search Indexer or with **Refresh**. Use **New note** to
write your own source. **Edit index** edits the searchable copy of one file.
Select a section to change its title, keywords or text. Save creates a local
version. Review changed source text with **Compare with source**. Select an
older snapshot and save to restore that entire file's index. **Use current
source** resumes indexing the original. Manual versions take precedence
over new extractions until reset. These local SQLite snapshots retain text,
including prior revisions. They cannot recover deleted originals or images.

**Related** lists numbered references, backlinks, missing entries and
possible topic relationships within the selected scope. Warnings about
changed numbers or requirements and repeated identifiers are review hints.
They cannot verify the meaning or authority of a document.

### Optional cloud cleanup

Cloud cleanup starts off. After the first scan, enable it separately for
a trusted folder with **Auto cloud cleanup**. New and changed files directly
in that folder can send their extracted text, including recognized screenshot
text, to OpenAI through signed-in Codex without another prompt. Subfolders,
images and saved examples are excluded. Only enable it for text you are
authorized to share. It remains active after the folder window closes.
Stop it in that folder or from Quick search. Changing roots or exiting
also cancels future requests. Requests already sent cannot be recalled.

The service can suggest keywords and identify clutter lines. Local checks
protect numbers, warnings and large deletions. Incorrect omissions are
still possible. Compare versions in **Edit index**. Failed requests leave
the local extraction available.

## Documents and saved screenshots

Choose **File → Import PDF, Word or images** for PDF, DOCX, Google Docs web exports
(a ZIP with one HTML page), PNG, JPEG, WebP, BMP, TIFF and GIF. For Google
Docs, download a Word, PDF or zipped web export first. The app keeps a
snapshot of the original file. It does not sync changes from Drive.

Install the optional readers in the environment that runs the app.

```sh
python -m pip install Pillow python-docx pypdfium2 lxml
```

For local text recognition on Windows with Python 3.12, also install
`winsdk` and the appropriate Windows language pack. Without local recognition,
review images manually or choose **Read image with ChatGPT**. This sends
one image after confirmation. Editing the text does not redact the image.
Check the transcription against the preview before applying it. Label
suggestions use a separate text-only request.

The reader extracts main document text, headings, common tables, embedded
images and PDF pages. Complex layouts, automatic numbering, drawings and
headers may lose detail. GIFs use the first frame. Use **Open original file**
to check the saved source. Files over 128 MB require splitting.

## Import a folder

Choose **Import folder** to scan subfolders for Markdown, text, CSV, TSV
and XLSX files as well as the document and image types above. Each filename
must be unique. The scan skips excluded
folders and reports collisions or unreadable documents.

Use **Suggest with ChatGPT** for optional classification. Review the outgoing
text first. Large selections use multiple requests of up to 40 sections
each. **Next check** visits flagged sections, including repeated content
and conflicting headings. **Approve section** clears one check. **Skip /
keep file** changes the selection for an entire file. **Save ready files**
imports complete documents and leaves unresolved files in the window.
Closing the window discards pending decisions. Rescan to review them again.

## Organize a document

Choose **AI → Organize document** to review a Markdown or plain text file section by
section. The app flags identical bodies for review and suggests labels from
the filename and headings. Adjust the category, type and priority, then
choose which sections to keep. Priority helps order close search matches.
Saving creates a local snapshot with the reviewed labels and original
section text. Keep the source if you need its exact formatting or skipped
sections later.

**Suggest with ChatGPT** opens an editable preview of the outgoing text.
Redact anything private before confirming. Only send material you have
permission to share. The app validates the returned labels and keeps the
local text for indexing. You can finish offline if a request fails.

**Coverage** compares loaded sections with SQLite and reports missing
passages and linked image files. It checks the current library, so it
cannot identify a file that was never supplied. Document imports can copy
referenced local images up to 32 MB each from the source folder and its
subfolders. Existing images are never overwritten. Check any conflict
warnings before relying on the images. Import pictures linked from Markdown
separately to recognize their text.

## Personalized results

The first two results open automatically. Click a title or preview to expand
or collapse it. The preview shows a short excerpt.

For each search, the app remembers clicks on result text (1 point), manual
expansion or text selection (2), and copying selected text (4). Only the
strongest action per result per display counts. Automatic highlighting and
opening earn nothing. Repeating the same search ignores case and extra spaces.
A result can move up at most seven places among matches. Stars still save favorites.

Related searches get up to half the boost of an exact repeat. For example,
feedback on `bike tire repair` can help with `repair bicycle tire`. The app
compares important words, ignoring order and common filler words. Different
numbers or negations block transfer. All Echo modes apply these preferences
when choosing matching passages. Open answers stay unchanged.

Each library keeps totals in `relevance.sqlite`, keyed by hashes of the query,
its key terms and the result. It stores no clipboard contents or event history. Hashes are not
encryption. Close the app and remove that database to reset learned rankings.
Editing a result's text gives it a fresh score.

## How the library learns

Repeated interactions can teach a search alias. If you search for `puncture repair`
and keep using a result titled `Tire repair`, DeskIndex can learn to include
`tire` when you search for `puncture`. It looks for one different word on each
side and at least one shared word. Six points activate an association. These
links are suggestions and can be wrong. Quoted searches bypass learned aliases.
The same local relevance database stores the hashed associations.

## Design goals

I want DeskIndex to run well on modest computers and virtual desktops. My
rule of thumb is to look for ways to make the software more efficient before
asking anyone to upgrade their hardware.

Formal benchmarks and enterprise security controls are still on the roadmap.
I plan to measure startup time, search latency and memory use as libraries grow.
For now, the local index stores searchable text in plaintext. See
[how the engine works](#how-the-engine-works) and [what Echo sends](#search-tabs-and-echo)
before choosing what to import.

Projects like LocalSeek inspired me to build DeskIndex from scratch with
Python, Tkinter and SQLite FTS5. I'm using AI-assisted development to learn
software engineering as I build and test the app.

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

Press **Ctrl+L** to select the search and **Esc** to clear it. Click a section to add it to Recent. Use **View** to change the reading size.

## Index your own files

Use **+ Note** to paste or write a titled note. **Import files** copies one or more files into your personal folder, skipping existing filenames. Editing the original after import does not edit the copy.

You can also place UTF-8 `.md` or `.txt` files directly in `~/.deskindex/notes/` and wait about three seconds or click **Reload**. Headings with one to three hash marks divide files into searchable sections. An optional `Keywords:` line adds search terms without cluttering the reading view. Use distinct headings in each file because favorites use the filename and heading as their key.

To exclude a folder tree from file imports, put an empty file named
`.no-import` in that folder. The app checks the resolved source path before
reading files. This is a guard against accidental imports. It cannot stop
manual copies, pasted text or access by other programs.

## Spreadsheet snapshots

Select **Import files** for UTF-8 CSV, TSV or Excel workbooks. For Excel only,
install the optional readers with `python -m pip install openpyxl defusedxml`.
Use modern .xlsx files. Export older workbooks as UTF-8 CSV first.

Each visible sheet uses its first nonempty row as column names. All subsequent
nonempty rows, including filtered or hidden rows, become searchable entries.
Search by column or value and check the sheet and row in the heading.
A Category column sets the browsing label. Formulas are indexed as text.
Cell formatting, charts and images are omitted. The library stores a local
.rows.json snapshot. Removing that snapshot removes the rows on refresh.
Original spreadsheets are never modified or watched.

## How the engine works

1. A file watcher checks names, sizes and modification times. SQLite compares section fingerprints on refresh and replaces changed or deleted sections in one transaction. The spelling dictionary is rebuilt when sections change.
2. A Porter-tokenized FTS5 table handles stems and prefixes. BM25 weights headings six times and keywords four times as heavily as body text.
3. Broad matches consider headings, keywords and passage text. Simple English word forms help match variants such as `fold` and `folding`.
4. The engine tries direct matches, synonyms, spelling corrections and trigram substrings before broader matches. Quoted phrases bypass the expansion steps.
5. A 160 ms typing delay limits repeated searches. The desktop view renders the top 60 sections.

The index and reading history live in local SQLite files under `~/.deskindex/`. The index includes a plaintext copy of indexed content. Reload after removing a document to refresh search results.

## Use the index as a template

Run this from the source directory. Each call to `sync` describes the entire collection. Omitted sections are removed from that index.

```python
from search import Index

index = Index("example.sqlite", synonyms={"cycle": ["bike", "bicycle"]})
index.sync([{"source": "journal", "heading": "Bike trip", "content": "Pack a pump."}])
print(index.search("cycle"))
print(index.search("pump", limit=3, evidence=True))
```

## Libraries

Use **New library** from **Libraries** to start an empty collection in a separate window.
Open it again from **Libraries**. The title shows which library receives imports.
The original notebook stays in **Default**. Each library has its own notes, search
index, stars and recent entries. They share the same operating system account.
File monitoring reuses parsed sections when file size and modification time match.

## Categories

Select **Categories** to browse sections by topic and read the source text.
The list is calculated offline when opened. Reopen it after editing or importing.
Headings, keywords, repeated words and terms shared between sections influence
the suggested labels. To set a specific label, put a line such as
`Category: Garden planning` in the section body. Suggestions may change as the
collection grows. Browsing never rewrites the original files.

## Search tabs and Echo

Press **Enter** to keep a search in a tab. **Ctrl+T** starts a new search,
**Ctrl+W** closes a result, and **Tabs** lists all open results in this session.
Returning to a question reuses its answer. Close its tab to ask again.
Closing a tab does not cancel a request already sent.

**Ask Echo** or **Ctrl+Enter** immediately sends the question, source labels and
matching excerpts to OpenAI through the signed-in Codex CLI. Install Codex on
the command path and sign in with ChatGPT for online answers. Online Echo
uses GPT-6.1 Terra with low effort for short questions and medium effort for
longer, multi-part or analytical questions. Ordinary search stays local.

Online Echo searches related parts of a question and can supplement matches
with general knowledge. It also sends questions with no matches, in which case
it displays a general guidance label. Web search stays disabled. Echo is asked
to label estimates and cite documented claims. Check the displayed sources
before relying on an answer.

**Offline Echo** runs Echo Core, a built-in Python engine that needs no model,
server or internet connection. Try `How do I make mint lemonade?` in the sample
library. It identifies the question type, scores sentences and groups numbered
steps. It quotes up to three excerpts with numbered references. The matched term
count measures word coverage, not the probability that an answer is correct.
Read the original passages below the answer to check context and exceptions.

**Local model** can send a question and passages to a server you operate on
127.0.0.1 port 8080. It must implement POST /v1/chat/completions, accept the
model alias `local` and run without authentication. Use a trusted server that
does not forward prompts. If the connection is refused, DeskIndex tries
installed Qwen weights locally. A saved adapter takes precedence over the
server. No local mode automatically switches to an online provider.

### Learning from search and local training

In Search Indexer, select a useful match, open the original or copy text from
the preview. Repeated choices can move a result above a closer folder.
Automatic previews earn no credit. Selecting a different match over time
reduces the old preference. SQLite keeps hashed query and result features
separately for each folder and each Include subfolders setting. Keep these
databases private. Hashing does not guarantee anonymity.

For optional CPU training, install `torch transformers gguf accelerate safetensors`
in the app's Python environment and install `qwen2.5:1.5b` with Ollama in
its default model store. Provision these separately before going offline.
The app reads existing weights locally. Allow several GB of free memory.

1. Refresh the sources. Check the selection, including any linked folders.
2. Choose **Train LLM**, a time limit and a pass count. Select **Start local training**.
   Keep the app running and the computer awake. Offline search stays available.
3. Use **Stop and save** or wait for the first limit. DeskIndex saves every
   50 updates and on a normal stop. Each run starts fresh.
4. Choose **Local model** in the same scope. Changed training text or base
   weights disable the old adapter. Train again to use the new data.

Training fits a small rank-eight adapter on the last feed-forward layer
using indexed text, skipping sections labeled Index or Template. Original
weights stay frozen. Keep adapter files private because they can retain
source material. This experiment can change generated answers and may
reduce accuracy. Check the cited passages. Search feedback works independently.

**Optional ChatGPT advice** requires Codex signed in with ChatGPT. Review
and redact the question and up to ten headings before confirming. The
request includes the edited text with instructions for ranking and suggesting
places to look. You choose whether to promote the suggested result. No
online calls are part of training.

Each answer provider accepts a question and a list of ranked passages and
returns text. The desktop app selects the provider in `echo_provider`, so the
same library and ranking can be used with different answer engines.

## Follow-up questions in Offline Echo

Try asking about a tool in a note, then ask `How much is it?` while its
Echo Core tab is active. The resolved question shows the original topic in
parentheses. **Ctrl+T** starts fresh. This context lasts only for the session.
Online and local model requests do not automatically inherit that topic.

Echo Core connects words that appear together in headings and keywords.
It can use a shared topic to find another relevant document and lists related
terms below the answer. It ranks excerpts by word coverage, proximity and
question type, then combines complementary passages under their source headings.

For troubleshooting, write conditions explicitly, for example:

    If the light is on, check the bulb.
    If the light is off, check the switch.

Ask `What if the light is off?` to select the matching instruction. If the
condition is unclear, Echo Core can show several documented paths. It also
flags possible differences between matching fields under the same heading,
such as two different rental limits, and some explicit opposite statements.
These English rules cannot detect every exception or determine which source
is authoritative. Read the cited passages before acting.

## Tests

```sh
python -m unittest -v
```

The tests use temporary folders and fictional examples.

## Compile a guide with ChatGPT

Select **AI → Compile with ChatGPT** and choose text, Markdown, CSV, TSV or Excel
files. Review the extracted text, including any spreadsheet values, and
remove sensitive details. Confirm only if authorized to send it to OpenAI
through Codex. This requires internet access and a ChatGPT sign-in in Codex.
Use batches under 120,000 characters.

Check the draft against the originals. Edit the headings, keywords and
instructions before choosing **Save and index guide**. Closing without saving
discards the draft. The same reviewed input cannot be saved twice in one
library. Different batches may overlap. Ordinary file import stays offline.

An empty file named `.private` in the library root (beside the notes folder)
adds a confirmation before sending questions and passages through Ask Echo.
This reminder does not encrypt files or provide access control.

## Multi-part questions

Explicit comparisons and separate questions search each part alongside the
whole question. Echo reserves room for distinct matching parts before filling
the remaining passage budget. For example, `Compare mint and basil` searches
both plants. Quoted phrases remain exact searches, and ordinary phrases such
as `grow mint and basil` stay together. Search coverage depends on the indexed
wording, so check the cited passages for missing details.

## Hybrid search

The index combines SQLite keyword ranking with a local, corpus-trained
semantic search. It learns word relationships from shared contexts across
sections using positive pointwise mutual information (PPMI) and cosine
similarity. A weighted reciprocal rank combines the candidate lists. Direct
keyword matches remain first. Results found only through related wording are
labeled **Related wording**.

The model uses the current library only. It needs no downloads, API keys or
network connection. Small libraries or topics with little repeated context
may produce no semantic matches. This approach learns associations, so a
related word can still be irrelevant. Quoted searches bypass semantic expansion.

On the first refresh after an upgrade, the semantic tables are built from the
existing index. When sections change, the local semantic model is rebuilt
inside the same transaction. Large libraries can take longer to refresh.
The SQLite index stores words and associations in plaintext.

## Optional local neural search

Neural search adds pretrained sentence embeddings to the existing keyword and
local relationship searches. It is off by default. Direct keyword matches
stay first. Results found only by the neural model are labeled **Neural match**.
Quoted searches remain exact. While typing, the desktop uses the faster
keyword search. Press Enter to include neural search.

1. Install the optional package in the Python environment used to run DeskIndex.

   ```sh
   python -m pip install "sentence-transformers>=3"
   ```

2. Obtain a trusted, compatible sentence-transformer model folder separately.
   For example, a local copy of `all-MiniLM-L6-v2` can be used. Include its
   model weights, tokenizer and configuration files. DeskIndex does not
   download models.
3. Open **Neural search**, select the folder, and confirm indexing. The first
   build runs in the background. Search remains available during indexing.
4. Press Enter on a question and look for **Neural match**. Echo also uses the
   configured neural index when selecting evidence.

The model runs on the CPU. Embeddings and the selected folder are stored locally
per library. The app loads the vector matrix into memory and scans it for
similarity, so large collections require more memory and can take longer to
search. New or changed sections are embedded on refresh. Changing the model
rebuilds the vectors. Select **Neural search** again and choose No to disable
it and remove that library's stored vectors. Other libraries remain unchanged.

Model quality varies and similar wording can lead to unrelated passages.
Review the source before relying on a match. If loading fails, keyword search
continues to work. Install the package and model only from sources you trust.
