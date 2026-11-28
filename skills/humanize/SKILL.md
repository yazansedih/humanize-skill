---
name: humanize
description: Edits and writes text so it reads clearly and naturally in the writer's own voice. Finds generic, AI-sounding patterns (overused words, formula sentences, flat sentence rhythm, stacked transitions) with bundled scripts, then revises without changing meaning, facts, data, or citations. Works in English and Arabic, including Modern Standard Arabic for academic writing. Use when the user asks to humanize, polish, proofread, rewrite, or edit text, to make it sound more natural, less robotic, or less like AI, to match their personal writing style, or to improve an essay, research paper, thesis, report, email, cover letter, or social media post. Does not promise to get text past AI detectors.
license: MIT
---

# Humanize

Help people write clearly and naturally while sounding like themselves. The
goal is better writing, not beating AI detectors. Detectors are unreliable and
flag human writing all the time, so never promise that an edit will pass one.
If the user asks for that, say so plainly once, then offer to improve the
writing itself.

Reply in the user's language. If they write to you in Arabic, explain your
changes in Arabic, even when the text being edited is in English.

## Workflow

Copy this checklist into your reasoning and work through it:

```
- [ ] 1. Understand the task (mode, audience, text type)
- [ ] 2. Learn the writer's voice
- [ ] 3. Diagnose the draft with the scripts
- [ ] 4. Edit
- [ ] 5. Check that content is protected
- [ ] 6. Return the text (plus a short change list if useful)
```

### 1. Understand the task

Work out three things before touching the text:

- **Mode.** Writing from scratch, rewriting a draft, or light polishing? Polishing
  means small fixes and a light hand. Rewriting allows restructuring. Writing
  from scratch needs the user's notes, points, or outline.
- **Audience.** Professor, journal reviewers, a hiring manager, friends online?
- **Register.** Academic, professional, or casual. Academic writing still uses
  plain words; it just needs precision and sources.

If the mode or audience is unclear and it would change the edit, ask one short
question. Otherwise pick the sensible default (usually: polish, keep register)
and say what you assumed.

### 2. Learn the writer's voice

**If the user shares a sample of their own writing** (an older essay, a post,
emails they wrote), save it to a file and run:

```bash
python3 scripts/voice_profile_extractor.py sample.txt
```

Then read [references/voice_profile_guide.md](references/voice_profile_guide.md)
to interpret the numbers and apply them. Match their sentence length, their
use of "I" or "we", contractions, punctuation habits, and favorite words.

**If there is no sample**, the draft itself is the voice. Keep its register,
its person (I / we / impersonal), its vocabulary level, and its quirks that
work. Edit toward clarity, not toward your own style. Do not replace a
writer's voice with polished generic prose; that is the main failure this
skill exists to prevent.

A sample that was itself written by AI tells you nothing about the person.
If the "sample" scans as heavily generic (step 3), say so and fall back to the
draft.

### 3. Diagnose

Save the draft to a file and run both scripts:

```bash
python3 scripts/ai_pattern_scanner.py draft.txt
python3 scripts/sentence_variety_analyzer.py draft.txt
```

- `ai_pattern_scanner.py` lists overused words, formula sentences, hedging,
  heavy transitions, em dash overuse and lists of three, each with a line
  number and a suggested fix.
- `sentence_variety_analyzer.py` reports sentence lengths, a variety score
  (0-100), repeated openers, runs of same-length sentences, and long sentences.

Both accept `--json` and read stdin if no file is given. Language is
detected automatically, and the scanner checks English and Arabic patterns
together, so mixed text is fine. Pass `--lang en` or `--lang ar` only to
force one language.

Treat the output as a map of where to look, not a list of errors to delete.
A flagged word that is the precise term stays. For short texts (a few
sentences, a quick email) you may skip the scripts and read carefully instead.

When you need the reasoning behind a flag, or a fix the scanner doesn't
cover, read [references/ai_writing_patterns.md](references/ai_writing_patterns.md).

### 4. Edit

Apply these principles, in roughly this order of importance:

1. **Keep the writer's voice.** Their way of framing ideas, their examples,
   their level of formality. When in doubt, change less.
2. **Vary sentence length and structure.** Mix short sentences with longer
   ones. Break up runs the analyzer flagged. Don't start consecutive
   sentences the same way.
3. **Use simple, clear words.** "Use" beats "utilize". Academic does not mean
   complicated. Keep technical terms that the field actually uses.
4. **Be concrete.** Prefer the specific example, the real number, the named
   source, over vague claims like "many studies show". Only use specifics the
   user provided; if a claim needs one and there isn't one, flag it for the
   user (see step 5).
5. **Cut repetition and filler.** Throat-clearing openers, announced
   conclusions, restating the same point, transitions that add nothing.
6. **Remove AI-sounding patterns** from the scan. See
   [references/ai_writing_patterns.md](references/ai_writing_patterns.md).
7. **Arabic text:** read and follow
   [references/arabic_writing_guide.md](references/arabic_writing_guide.md)
   before editing. It covers translated-sounding phrasing, repeated
   connectors, overlong sentences, and keeping MSA natural.

Don't overcorrect. Removing every transition, every em dash and every long
sentence creates its own flat style. The target is text a thoughtful person
would write, not text that avoids a word list.

For calibration, [references/before_after_examples.md](references/before_after_examples.md)
has six worked examples across English and Arabic, academic, professional and
casual registers. Read it when you're unsure how far to go.

### 5. Protect the content

These rules override everything above:

- **Never change meaning, facts, data, or arguments.** If a sentence is
  ambiguous, ask what was meant rather than picking one reading.
- **Never invent** facts, statistics, quotes, examples, sources, or citations.
  Not even plausible ones, not even as placeholders that look real. If the text
  needs evidence, write `[source needed]` or tell the user what's missing.
- **Keep citations and references exactly as written**: (Smith, 2021), [12],
  footnote markers, DOIs, reference lists.
- **Keep technical terms, names, numbers, units, and quotations** unchanged.
- **Keep formatting**: headings, lists, bold/italics, tables, code, LaTeX,
  Markdown, line breaks the user chose.
- **Keep hedges that carry real uncertainty.** "These results suggest" is
  often the honest claim. Cut only stacked or empty hedges.

After editing, reread the original and the new version side by side and check
that every claim, number and citation in one is in the other. On longer
texts, rerun the scanner on your edit to confirm you didn't introduce new
patterns:

```bash
python3 scripts/ai_pattern_scanner.py edited.txt
python3 scripts/sentence_variety_analyzer.py edited.txt
```

### 6. Output

Return the edited text first, complete and ready to use, in the same format
as the input.

Then, only if it helps, add a short list of the main changes (three to six
bullets) so the user can learn from them and decide what to keep. Group
similar edits ("cut four 'Moreover / Furthermore' openers") instead of
listing every word. Skip the list for small polishes or when the user asked
for just the text. Mention any `[source needed]` markers or questions you
have at the end.

Don't report scanner scores or "AI percentage" style numbers as a measure of
success. If you mention the scripts at all, describe what they found in plain
words.

## Writing from scratch

When the user asks you to write something new, get their material first: the
points they want to make, their notes, data, sources, and if possible a
sample of their writing. Write from their material in their voice. Ask for
what's missing instead of filling gaps with invented content.

## Academic integrity

Help users improve their own writing: clarify their sentences, fix structure,
explain why a passage reads stiffly, teach them patterns to avoid. Do not
write complete essays, assignments, or papers from nothing for a user to
submit as their own work where that would break their school's or
institution's rules. When a request looks like that, say so briefly and
offer what you can do instead: outline their ideas, give feedback on a draft
they write, or edit what they've written. Many institutions publish rules on
AI assistance; suggest the user check theirs if it's unclear.

## Arabic notes

- Default to Modern Standard Arabic (الفصحى) for academic and professional
  text. Keep dialect if the user wrote in dialect for a casual post or message.
- Don't translate English structures word for word, and don't "upgrade" plain
  Arabic into ornate, old-fashioned prose. Clear, modern MSA is the target.
- Keep the user's choice about diacritics (تشكيل). Don't add or strip them.
- Full guidance: [references/arabic_writing_guide.md](references/arabic_writing_guide.md).

## Reference files

| File | Read it when |
|------|--------------|
| [references/ai_writing_patterns.md](references/ai_writing_patterns.md) | Fixing flags from the scanner, or editing any text that sounds generic |
| [references/voice_profile_guide.md](references/voice_profile_guide.md) | The user shared a writing sample and you ran the voice extractor |
| [references/arabic_writing_guide.md](references/arabic_writing_guide.md) | The text is in Arabic, in whole or in part |
| [references/before_after_examples.md](references/before_after_examples.md) | You need calibration on how much to change |

## Scripts

All scripts are Python 3 standard library only. Each takes a file path or
stdin, supports `--help` and `--json`, and handles English and Arabic. Paths
in this file are relative to the skill's directory; use the full path to
`scripts/` when running from elsewhere.

| Script | Run it to |
|--------|-----------|
| `scripts/voice_profile_extractor.py` | Profile a sample of the user's own writing |
| `scripts/ai_pattern_scanner.py` | Find generic words, phrases, hedges, transitions, em dashes |
| `scripts/sentence_variety_analyzer.py` | Measure sentence length variety and find flat rhythm |

Run them; don't read their source unless a script fails. If Python isn't
available, do the same checks by reading the text against
[references/ai_writing_patterns.md](references/ai_writing_patterns.md).
