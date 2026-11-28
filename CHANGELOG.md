# Changelog

All notable changes to this project are listed here. The version number
lives in `.claude-plugin/plugin.json`.

## 1.1.0 (2026-11-28)

Based on a real test on an academic report, where the edit read better but
broke several content rules.

### Fixed

- Editing notes no longer end up inside the edited text. Suggestions such as
  "[Add one sentence on why...]" now go in a separate Notes section.
- Removed content is always reported. Dropping a point, list item or
  sentence requires a "Removed: ... (reason)" note.
- No new claims, even true ones. Ideas for additions go under Suggestions.
- Register is detected first. Academic and formal edits never introduce
  contractions; Arabic academic text stays in formal MSA.
- Phrases repeated across the whole document are found and varied.
- Edits no longer swap one cliché for another ("What sets X apart", "The
  catch is", "tackles this", "a good fit").
- Simplified phrases must keep exactly the same meaning; when unsure, the
  original wording stays.
- Doubtful or awkward citations are flagged in the Notes, never changed.
- Example 1 and example 4 in `before_after_examples.md` no longer add or
  reinterpret claims.

### Added

- **Modes:** `feedback` (issue list, no rewriting), `light` (default,
  minimal edits) and `rewrite` (only when asked).
- **Output format:** a summary line for long documents (mode, register,
  number of changes), the clean edited text, then Notes with Main changes,
  Removed, Suggestions and Check.
- **Self-check** before returning, including the new comparison script.
- `scripts/compare_versions.py`: compares original and edited text and
  reports removed and added sentences, dropped list items, missing words,
  changed numbers, citations, equations and figure references, new
  contractions, placeholders, new flagged phrases, and the share of
  sentences changed.
- `ai_pattern_scanner.py`:
  - replacement clichés and intensifiers
  - leftover placeholders (`[...]` notes, TODO, `{{...}}`, "add one sentence")
  - `--register academic` flags contractions and Arabic dialect words
  - phrases of three or more words repeated across the document
  - stock phrases used more than once are marked
  - Arabic «حيث» chains, sentences opened with «إن», and connectors repeated
    across the document
- `sentence_variety_analyzer.py`: paragraphs that open the same way or with
  a transition, runs of "It / This / These" sentence openers, and paragraphs
  that all end on a summary line.
- `references/editing_rules.md`: modes, registers, each protection rule with
  the failure that prompted it, natural-writing principles, Notes and
  feedback formats, and how to read `compare_versions.py`.
- New sections in `ai_writing_patterns.md` (replacement clichés,
  intensifiers, document-wide repetition, placeholders) and
  `arabic_writing_guide.md` (content protection, document-wide repetition,
  «حيث» and «إن»).
- Two new Arabic examples: a light academic edit and a feedback-mode review.
  Every example now shows its mode, register and Notes.
- Tests for placeholders, academic contractions, repeated phrases, Arabic
  checks and `compare_versions.py`, with fixtures in `tests/fixtures/`.
- GitHub Action `check.yml` (replaces `ci.yml`): tests on Python 3.8 and
  3.13, plus `claude plugin validate .` when the CLI can be installed.

## 1.0.0 (2026-11-28)

First release: the humanize skill with three scripts (pattern scanner,
sentence variety analyzer, voice profile extractor), four reference guides,
English and Arabic support, and a Claude Code plugin marketplace.
