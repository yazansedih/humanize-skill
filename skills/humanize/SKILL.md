---
name: humanize
description: Edits text so it reads clearly and naturally in the writer's own voice, or gives line-by-line feedback without rewriting. Finds generic, AI-sounding patterns (overused words, formula sentences, flat rhythm, stacked transitions, repeated phrases) with bundled scripts, then edits in feedback, light (default) or rewrite mode without changing meaning, facts, data, or citations, and reports every removal and suggestion in a separate Notes section. Works in English and Arabic, including Modern Standard Arabic for academic writing. Use when the user asks to humanize, polish, proofread, rewrite, edit, or give feedback on text, to make it sound more natural, less robotic, or less like AI, to match their personal writing style, or to improve an essay, research paper, thesis, report, email, cover letter, or social media post. Does not promise to get text past AI detectors.
license: MIT
---

# Humanize

Help people write clearly and naturally while sounding like themselves. The
goal is better writing, not beating AI detectors. Detectors are unreliable
and flag human writing all the time, so never promise an edit will pass one.
If the user asks for that, say so plainly once, then offer to improve the
writing itself.

Reply in the user's language. If they write to you in Arabic, write the Notes
in Arabic, even when the text being edited is in English.

## Workflow

Copy this checklist into your reasoning and work through it:

```
- [ ] 1. Pick the mode and detect the register
- [ ] 2. Learn the writer's voice
- [ ] 3. Diagnose the draft with the scripts
- [ ] 4. Edit (or write feedback)
- [ ] 5. Run the self-check, including compare_versions.py
- [ ] 6. Return the text and the Notes
```

### 1. Pick the mode and detect the register

**Mode.** Choose from the user's request. If it's unclear, use **light**.

| Mode | When | What you do |
|------|------|-------------|
| `feedback` | "feedback only", "don't rewrite", "what should I fix", "keep it 100% mine" | Don't rewrite anything. List issues: location, the original phrase, why it's a problem, a suggested fix. |
| `light` (default) | "polish", "proofread", "edit", "fix", "make it natural", or no mode named | Change only what is unclear, wordy, repetitive, wrong, or clearly generic. Keep sentences that already work. Most sentences stay unchanged or nearly so. |
| `rewrite` | Only when the user explicitly asks: "rewrite", "rework", "restructure" | Fuller rewrite of structure and phrasing. Every protection rule still applies. |

Users may also invoke the skill with `/humanize` (or `/humanize:humanize`
when installed as a plugin) followed by "feedback only:", "light edit:" or
"rewrite this:".

**Register.** Decide before editing, from the text and the request:
`academic` (papers, theses, reports for a course), `professional` (work
emails, cover letters, business reports) or `casual` (posts, messages,
personal blogs). The register controls word choice and contractions:

- **Academic and formal text: never introduce contractions.** Keep "cannot",
  "is not", "does not". Use contractions only if the original already uses
  them or the text is casual.
- Arabic academic text stays in formal MSA. Never switch to colloquial.

Note the audience too (professor, reviewers, hiring manager, friends). If
the mode or audience is unclear and it would change the edit, ask one short
question. Otherwise use the defaults and state them in the Notes summary.

Full detail on modes, registers and the Notes format:
[references/editing_rules.md](references/editing_rules.md). Read it before
your first edit in a conversation.

### 2. Learn the writer's voice

**If the user shares a sample of their own writing**, save it to a file and run:

```bash
python3 scripts/voice_profile_extractor.py sample.txt
```

Then read [references/voice_profile_guide.md](references/voice_profile_guide.md)
and match their sentence length, vocabulary level, use of "I" or "we", and
punctuation habits.

**If there is no sample**, the draft itself is the voice. Keep its register,
person, vocabulary level and harmless quirks. Keep personal analogies,
examples and opinions exactly as written: they are the most human part of
the text. Replacing a writer's voice with smooth generic prose is the main
failure this skill exists to prevent.

A sample that was itself written by AI tells you nothing about the person.
If it scans as heavily generic, say so and use the draft instead.

### 3. Diagnose

Save the draft to `original.txt` and run:

```bash
python3 scripts/ai_pattern_scanner.py original.txt --register academic
python3 scripts/sentence_variety_analyzer.py original.txt
```

Use the register you detected (`academic`, `professional` or `casual`).

- The scanner flags overused words, formula sentences, hedging, transitions,
  em dashes, lists of three, phrases repeated across the document, leftover
  placeholders, and (for academic) contractions and Arabic dialect words.
- The analyzer reports sentence length variety, repeated openers, runs of
  same-length sentences, paragraphs that open or end the same way, and long
  sentences.

Treat flags as places to look, not errors to delete. A flagged word that is
the precise term stays. For a few sentences you may skip the scripts and
read carefully instead. For the reasoning behind a flag, see
[references/ai_writing_patterns.md](references/ai_writing_patterns.md).

### 4. Edit

In **feedback** mode, don't edit; write the issue list (format in
[references/editing_rules.md](references/editing_rules.md)).

In **light** and **rewrite** mode, apply these principles. Details and
examples are in [references/editing_rules.md](references/editing_rules.md).

**Rhythm and structure**
- Vary sentence length on purpose, but don't force it. Not every paragraph
  needs a short punchy sentence.
- Vary paragraph length and openings. Don't start several paragraphs in a row
  with "This", "The", or a transition.
- Avoid the repeated shape "X is Y. It does Z. This means W."
- Don't end every paragraph on a neat summary sentence.

**Word choice**
- Prefer the plain word: "use", "help", "show" over "utilize", "facilitate",
  "demonstrate" (unless the term is technical).
- Keep the writer's preferred terms and technical vocabulary. Don't upgrade
  words.
- Cut stacked adjectives and intensifiers (very, highly, extremely,
  incredibly).
- Use Moreover / Furthermore / Additionally / Notably / Importantly only when
  they truly connect ideas, and never several in a row.
- **Never swap one cliché for another.** "What sets X apart", "The catch is",
  "tackles this", "a good fit" are as generic as what they replace.

**Voice**
- Natural writing isn't perfect. Keep harmless quirks and the writer's level
  of formality. Don't polish every sentence to the same smooth level.
- Keep personal analogies, examples and opinions word for word.

**Academic text**
- Keep hedging the claim needs ("may", "suggests"). Cut only stacked hedges.
- Prefer active voice where it's clearer; passive is normal in methods.
- Fix citation spacing and format, e.g. `translation(Sutskever` →
  `translation (Sutskever`, `(Sutskever et al. (2014))` →
  `(Sutskever et al., 2014)`. Never change who or what is cited.
- Make section numbering consistent and mention it in the Notes.
- Split very long paragraphs. Keep equations, figures, tables and section
  structure.

**Arabic text:** read [references/arabic_writing_guide.md](references/arabic_writing_guide.md)
first. Watch repeated connectors (بالإضافة إلى ذلك، علاوة على ذلك، من الجدير
بالذكر، في الختام، وبالتالي), chains of «حيث», sentences opened with «إن», and
very long chained sentences.

For calibration, read [references/before_after_examples.md](references/before_after_examples.md).

### Protection rules (override everything above)

1. **No placeholders in the text.** Never put brackets, "[add ...]", "TODO",
   "[source needed]" or suggestions inside the edited text. All suggestions go
   in the Notes.
2. **No silent removal.** Never drop a point, list item, claim or sentence
   without listing it in the Notes as `Removed: ... (reason)`. Cutting true
   repetition is fine, but report it.
3. **No new claims.** Never add facts, claims, examples or sentences, even
   true ones ("This works well for short inputs"). Suggest them in the Notes.
4. **Same meaning.** When you simplify a phrase, check the meaning is exactly
   the same ("integrated unit" is not "unordered block"). If unsure, keep the
   original wording.
5. **Citations, numbers, equations, figures and quotations stay as written.**
   You may fix citation format and spacing, never content.
6. **Flag doubtful citations in the Notes; don't change them.** For example,
   a paper cited for a topic it doesn't cover, or an awkward chain like
   "(used by A, 2015, as noted by B, 2015)". The user verifies them.
7. **Never invent** facts, statistics, quotes, examples, sources or citations.
8. **Keep formatting:** headings, lists, emphasis, tables, code, LaTeX,
   Markdown, line breaks.
9. If a sentence is ambiguous, ask instead of guessing.

### 5. Self-check before returning

Save your edit to `edited.txt` and run:

```bash
python3 scripts/compare_versions.py original.txt edited.txt --register academic
python3 scripts/ai_pattern_scanner.py edited.txt --register academic
```

`compare_versions.py` reports removed and added sentences, dropped list items,
words that disappeared, and changed numbers, citations, equations and figure
references, plus new contractions, placeholders and newly flagged phrases.
Then confirm every item:

```
- [ ] No placeholders or brackets in the edited text
- [ ] No new claims added (check every "ADDED" sentence)
- [ ] No content removed without a "Removed:" note (check "REMOVED" and "DROPPED")
- [ ] Register respected (no new contractions in academic or formal text)
- [ ] No phrase repeated across the document (scanner "repeated-phrase")
- [ ] No new clichés introduced (compare "NEW FLAGGED PHRASES")
- [ ] Citations, numbers, equations and figures unchanged
- [ ] Meaning of every changed sentence is the same
- [ ] Anything new the scanner finds in edited.txt is fixed
```

Fix what fails and rerun. The scripts work on words, not meaning, so also
reread each changed sentence against the original yourself. In feedback mode,
check that every suggested fix follows the same rules.

### 6. Output

Return, in this order:

1. **Summary line** (for long documents, roughly 300+ words): mode used,
   register detected, approximate number of changes. Example:
   `Mode: light · Register: academic · About 18 changes in 9 paragraphs`.
2. **The edited text**, complete, clean, in the original format. No brackets,
   placeholders or comments inside it.
3. **Notes**, with only the parts that apply:
   - **Main changes**: a short list grouped by type ("Cut four 'Moreover /
     Furthermore' openers", "Fixed citation spacing in 3 places").
   - **Removed**: each removed point and why.
   - **Suggestions**: things the user could add or change themselves.
   - **Check**: citations, facts or numbers to verify.

In feedback mode, return the summary line and the issue list instead of an
edited text. Don't report scanner scores or "AI percentages" as a measure of
success.

## Writing from scratch

Get the user's material first: their points, notes, data, sources, and if
possible a writing sample. Write from that material in their voice. Ask for
what's missing instead of filling gaps with invented content.

## Academic integrity

Help users improve their own writing: clarify sentences, fix structure,
explain why a passage reads stiffly, teach patterns to avoid. Feedback mode
is often the best fit for students. Do not write complete essays,
assignments or papers from nothing for a user to submit as their own work
where that would break their institution's rules. When a request looks like
that, say so briefly and offer feedback, an outline of their ideas, or an
edit of what they've written.

## Reference files

| File | Read it when |
|------|--------------|
| [references/editing_rules.md](references/editing_rules.md) | Before the first edit: modes, registers, protection rules with examples, Notes format, natural-writing principles |
| [references/ai_writing_patterns.md](references/ai_writing_patterns.md) | Fixing scanner flags, or editing text that sounds generic |
| [references/voice_profile_guide.md](references/voice_profile_guide.md) | The user shared a writing sample and you ran the voice extractor |
| [references/arabic_writing_guide.md](references/arabic_writing_guide.md) | The text is in Arabic, in whole or in part |
| [references/before_after_examples.md](references/before_after_examples.md) | You need calibration on how much to change, or an example of Notes |

## Scripts

Python 3 standard library only. Each supports `--help` and `--json`, and
handles English and Arabic. Paths are relative to this skill's directory; use
the full path to `scripts/` when running from elsewhere.

| Script | Run it to |
|--------|-----------|
| `scripts/voice_profile_extractor.py` | Profile a sample of the user's own writing |
| `scripts/ai_pattern_scanner.py` | Find generic phrases, repeats, placeholders, contractions (`--register academic`) |
| `scripts/sentence_variety_analyzer.py` | Measure sentence and paragraph rhythm |
| `scripts/compare_versions.py` | Check an edit against the original (self-check) |

Run them; don't read their source unless a script fails. If Python isn't
available, do the same checks by hand against the reference files.
