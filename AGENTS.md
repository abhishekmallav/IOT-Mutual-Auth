# ESP32 authentication project handoff

Start at [the interactive map](knowledge/index.html) or load [the JSON graph](knowledge/graph.json). This is a local, manually curated topic graph independent of hosted indexing. No network, Graphify account or board is required. Keep the folder layout when sharing. Open the map in a browser, follow a relationship, then use **Copy context for AI**. The copied text includes summaries and relative source locations. An assistant without access to the files needs the relevant excerpts to verify them.

## Query the graph

From the project root with Python 3.10 or later, use these read-only commands.

~~~text
python knowledge/graph.py start
python knowledge/graph.py process_sample
python knowledge/graph.py bench
python knowledge/graph.py open
python knowledge/graph.py --check
~~~

Exact topic IDs return one topic. Other searches match text, file paths and symbols. Each JSON node has an id, title, kind, note and source references with optional line and symbol. Edges are directed subject–relation–object triples curated for navigation. They do not encode every call. The sha256 dictionary fingerprints the referenced files. Check the current source before relying on a summary, especially when a file changed.

## Suggested questions and paths

- How does a reading reach the master? Follow radio → session → sensor → master → replay and age. Inspect both the authentication result and the release decision.
- Why can a receipt arrive after 34 ms? Compare age and window. Receipt timing and permission to release have different deadlines.
- Which costs have been measured? Start at bench, then energy, scale and open. Verify counts against metrics.csv and paired logs.
- How does recovery work? Compare reset with live. Same-boot recovery, USB reenrollment and actual loss of electrical power are distinct experiments.

## Project conventions

Use research/v1.1 for current design intent, v11/main for actual firmware, BENCH.md for the 50 Hz study and REPORT.md for the historical pilot. FLASHING.md and TESTING.md cover hardware operations. Preserve historical trial folders. Prefer new result directories. Avoid flashing or resetting boards just to answer a code question. The live collector owns the serial ports while running.

After changing referenced files, review the affected summaries and relationships in knowledge/graph.py. Run python knowledge/graph.py to refresh the HTML, source lines and hashes. Run the check again. Regenerate the consolidated report with python build_report.py after refreshing the map. The report requires markdown-it-py and local or archived build artifacts. Never edit generated pages as the source of truth.

For host verification run python dashboard/check.py and python dashboard/test_live.py at the root, then python -m unittest separately inside v11 and baseline with the ESP-IDF Python environment. Regenerate the recorded dashboard with python dashboard/build.py after adding trial data.
