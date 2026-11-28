# Contributing

Thanks for helping. This project is small on purpose, so the bar is simple:
changes should make the skill edit better, and docs should read like a
person wrote them. Run the scanner on your own Markdown before opening a PR.

## Ground rules

- **Standard library only** for scripts. No `pip install`. The skill has to
  run anywhere Python 3.8+ runs, including Claude's sandbox.
- **Don't promise detector results.** No feature, doc or example should claim
  to get text past an AI detector.
- **Never teach invention.** Examples and instructions must not add facts,
  numbers or citations that weren't in the original.
- **Keep `SKILL.md` short.** It stays under about 300 lines. Detail goes in
  `references/`, linked directly from `SKILL.md` (one level deep).

## Adding a pattern

1. Add it to `skills/humanize/references/ai_writing_patterns.md` (or
   `arabic_writing_guide.md` for Arabic) with a short "instead, do this" fix
   and, ideally, a before/after line.
2. If the scanner can detect it reliably, add it to the matching list in
   `skills/humanize/scripts/ai_pattern_scanner.py`:
   - `EN_WORDS`, `EN_PHRASES`, `EN_REPLACEMENT_CLICHES`, `EN_HEDGES` or
     `EN_TRANSITIONS` for English
   - `AR_PHRASES`, `AR_STYLE` or `AR_TRANSITIONS` for Arabic

   Each entry is `(regex, suggestion)`. Arabic regexes are matched after
   diacritics are removed and أ/إ/آ are folded to ا, so write them plainly.
3. Check for false positives. A pattern that fires on ordinary writing does
   more harm than good. Test it on a paragraph of real human text as well as
   a generic one.

## Adding an example

Add it to `skills/humanize/references/before_after_examples.md`. Each example needs:

- the mode (feedback, light or rewrite) and register (academic,
  professional or casual)
- a realistic "before" (not a cartoon of bad writing)
- an "after" that keeps every fact, number and citation, with no
  placeholders, no new claims and no contractions in academic text
- a **Notes** section, listing anything removed
- a one-line **What changed** explaining the edit and why

Run `compare_versions.py` on your before and after to check them.

If the "after" uses details the writer supplied separately, say so.

## Changing or adding a script

- Keep each script self-contained so it can be copied on its own. (The small
  text helpers are duplicated across scripts for this reason.)
- Every script needs a module docstring, `--help`, `--json`, file-or-stdin
  input, and must handle English and Arabic.
- Explain any threshold in a comment. No unexplained magic numbers.
- Add or update tests in `tests/test_scripts.py`. Short sample texts live in
  `tests/samples/`; original/edited pairs for `compare_versions.py` live in
  `tests/fixtures/`. Write new texts yourself and cover English and Arabic.
  Then run the suite:

```bash
python3 -m unittest discover -s tests -v
```

The `check.yml` workflow runs the same tests on Python 3.8 and 3.13 and
validates the plugin manifests on every push and pull request.

If you add a rule that `compare_versions.py` can check (a new kind of content
that must survive an edit), add it there too, with a fixture pair that shows
the failure.

If you add a new script, tell Claude in `SKILL.md` exactly when to run it and
with what command.

## Adding a language

1. Write `skills/humanize/references/<language>_writing_guide.md` covering the
   language's own generic patterns: stock connectors, translated-sounding
   phrasing, sentence length norms, punctuation, and register.
2. Add word and phrase lists to `ai_pattern_scanner.py`, and extend
   `detect_language()` in each script if the language uses a new script
   (alphabet).
3. Check sentence splitting in `sentence_variety_analyzer.py` and
   `voice_profile_extractor.py`: add the language's sentence-ending
   punctuation to `TERMINATOR_RE`.
4. Add at least one before/after example.
5. Mention the language in `SKILL.md` (description and the reference table)
   and in the README.

A native speaker should review any new language guide.

## Releases

The version lives only in `.claude-plugin/plugin.json`. To release, bump it
there, add an entry to `CHANGELOG.md`, commit, then tag it
(`git tag v1.1.0`) and push the tag.

## Pull requests

- One topic per PR.
- Describe what you changed and how you tested it.
- Include sample output for script changes.
