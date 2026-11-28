# Editing rules

The detailed version of the rules in `SKILL.md`: modes, registers, content
protection, the Notes format, and principles for natural writing. Each
protection rule comes with the real mistake that prompted it.

## Contents

1. [Modes](#1-modes)
2. [Registers](#2-registers)
3. [Protection rules, with failures to avoid](#3-protection-rules-with-failures-to-avoid)
4. [What good edits keep doing](#4-what-good-edits-keep-doing)
5. [Natural writing principles](#5-natural-writing-principles)
6. [Output format](#6-output-format)
7. [Feedback mode format](#7-feedback-mode-format)
8. [Reading compare_versions.py](#8-reading-compare_versionspy)

---

## 1. Modes

### feedback

The user keeps full ownership of the text. You don't rewrite a single
sentence. You point at problems and suggest fixes they can apply themselves.
Best for students, for anyone whose institution limits AI editing, and for
people who want to learn.

Triggers: "feedback only", "don't rewrite", "just tell me what to fix",
"review this", "keep it my own words", «ملاحظات فقط», «لا تعيد الصياغة».

### light (default)

Minimal edits. Change a sentence only if it is:

- unclear or ambiguous
- wordy (the same meaning fits in fewer words)
- repetitive (says what an earlier sentence said)
- grammatically wrong, or has broken punctuation or citation format
- clearly generic (a stock phrase from the scanner or `ai_writing_patterns.md`)

Leave everything else alone, including sentences you would have written
differently. Target: most sentences unchanged or nearly unchanged.
`compare_versions.py` reports the share of sentences changed. For a typical
draft, a light edit that changes most sentences substantially has gone too
far, unless the draft was very rough.

Use light when the user says "polish", "proofread", "fix", "edit", "make it
sound natural", or names no mode.

### rewrite

Restructure paragraphs, reorder points, rephrase freely. Only when the user
explicitly asks ("rewrite", "rework this", "restructure", «أعد صياغة»).
Rewrite mode changes the expression, never the content: every protection
rule below still applies.

If the user asks to "humanize" without saying how much, use light and offer
a rewrite in one line at the end of the Notes.

## 2. Registers

Detect the register before editing, from the genre, the venue, and the
draft itself.

| Register | Typical texts | Contractions | Notes |
|----------|---------------|--------------|-------|
| academic | papers, theses, lab and course reports, abstracts | never introduce | hedging kept where the evidence needs it; formal MSA in Arabic |
| professional | work emails, cover letters, business reports | keep the writer's habit; don't add them to a formal draft | direct, polite, specific |
| casual | posts, messages, personal blogs | fine | keep dialect in Arabic posts |

If the original already uses contractions in an academic text, keep the
ones it has and don't add more. Mention in the Notes that formal writing
usually avoids them.

Run the scanner with `--register academic` on academic text: it flags
contractions in English and dialect words in Arabic.

## 3. Protection rules, with failures to avoid

These come from a real test on an academic report. Each "failure" was in the
edited output.

### 3.1 No placeholders in the edited text

Failure:

> Teacher forcing feeds the correct token at each step. [Add one sentence
> on why, e.g. what happens when early mistakes are fed back in.]

The user can't submit text with a bracketed instruction in it, and might not
notice it. Suggestions belong in the Notes:

> **Suggestions:** In Section 2, one sentence on why teacher forcing helps
> (for example, what happens when early mistakes are fed back in) would make
> the point clearer.

The scanner flags `[...]` notes, TODO, TBD, `{{...}}` and "add one sentence"
style instructions as `placeholder`. Citations like `[12]` and quotation
ellipses `[...]` are not flagged.

### 3.2 No silent removal

Failure:

> Original: Teacher forcing gives the model training stability, training
> efficiency and better learning.
>
> Edit: This makes training more stable and efficient.

"Better learning" disappeared. So did a whole sentence elsewhere: "The
order and meaning of the elements must be taken into account because of the
significance they carry." Maybe those points were weak or repeated
something; that's the writer's call, not yours.

Fix: either keep them, or list them:

> **Removed:** "and better learning" (Section 2): it overlaps with
> "training efficiency"; add it back if you meant something different, such
> as better generalization.

Removing true repetition is fine and often the right edit. It must still
appear under **Removed**.

### 3.3 No new claims

Failure: the edit added "This works well for short inputs." It may be true.
It wasn't in the original, so it's a new claim the writer now has to defend.
The same goes for added examples, numbers, transitions that assert a cause
("because of this, ..."), and summaries that go further than the text.

Fix: put it in **Suggestions**: "You could note that this works best for
short inputs, if your results or sources support it."

### 3.4 Respect the register

Failure: the academic edit introduced "can't", "isn't", "don't", "doesn't".
The original used none. See section 2.

### 3.5 No phrase repeated across the document

Failure: "What sets ... apart" appeared in the Introduction and again in
Section 2. Each use looked fine alone; together they read as a template.

Fix: after editing, check the whole document, not paragraph by paragraph.
The scanner's `repeated-phrase` category and the "(used N times in the
document)" note find these. Vary or cut the repeats. Repeating a technical
term ("the attention mechanism") is normal and stays.

### 3.6 No cliché swapping

Failure: the edit removed "plays a crucial role" and "furthermore", then
introduced "The catch is", "tackles this", "a good fit" and "What sets X
apart". That is not an improvement. These are listed in
`ai_writing_patterns.md` (section 13) and flagged by the scanner.

Fix: when you remove a stock phrase, say the thing directly instead of
reaching for a fresher-sounding stock phrase.

### 3.7 Same meaning, exactly

Failure:

> Original: cannot be treated as a single, integrated unit
>
> Edit: can't be treated as a single, unordered block

"Integrated" and "unordered" are different ideas. (And the contraction broke
the register.) When you simplify, check that the new phrase claims exactly
what the old one did. If you aren't sure, keep the original wording; clumsy
but correct beats smooth but wrong. `compare_versions.py` lists words that
vanished from the edit, which often points at these shifts.

### 3.8 Flag doubtful citations; never change them

Failure: the original cited Sutskever et al. (2014) for speech recognition
and for the vanishing gradient problem, which that paper doesn't cover
(vanishing gradients are usually credited to Hochreiter & Schmidhuber, 1997,
and earlier work by Hochreiter). It also had an awkward chain: "(used by
Bahdanau et al., 2015, as noted by Luong et al., 2015)". The edit passed
both through without comment.

Fix: never change a citation's content, but add to **Check**:

> **Check:** Sutskever et al. (2014) is cited for the vanishing gradient
> problem (Section 1). That paper is about sequence-to-sequence learning;
> the problem is usually credited to Hochreiter & Schmidhuber (1997). Please
> verify.

Flag when: the cited work's known topic doesn't match the claim, the same
source is cited for very different claims, a year looks wrong for the
claim (a 2014 paper reporting a 2019 survey), or the citation is chained
and hard to follow. Only flag what you have real grounds for, and phrase it
as something to verify, not as a verdict.

## 4. What good edits keep doing

The same test showed what to keep:

- **Fix citation spacing and format:** `translation(Sutskever` →
  `translation (Sutskever`; `(Sutskever et al. (2014))` →
  `(Sutskever et al., 2014)`. Format, never content.
- **Split very long paragraphs** at natural breaks.
- **Keep the writer's personal analogy** word for word ("much like the words
  we pass over while reading").
- **Make examples vivid when they're already there:** "Put 'not' before
  'acceptable' and the sentence means the opposite." Sharpening an existing
  example is fine; inventing one isn't.
- **Keep equations, figures and section structure.**
- **Make section numbering consistent** (an unnumbered "Background" between
  "1." and "3." becomes "2. Background"), and mention it under Main changes.

## 5. Natural writing principles

### Rhythm and structure

- **Vary sentence length on purpose, not mechanically.** A short sentence
  after a long one lands a point. Inserting a three-word sentence into every
  paragraph is its own pattern.
- **Vary paragraph length and openings.** Three paragraphs in a row starting
  with "The", "This" or "However" read as a template. The analyzer flags
  these runs.
- **Avoid the stacked-reference shape:** "The model is X. It does Y. This
  means Z." Combine two of the sentences, or open one with its real subject.

  > Before: Attention is a weighting step. It scores each input token. This
  > lets the decoder focus.
  >
  > After: Attention scores each input token, so the decoder can focus on
  > the ones that matter for the current word.

- **Don't end every paragraph with a summary sentence** ("This shows that
  X is important."). End on the point, the evidence, or the next question.

### Word choice

- **Plain words:** use (utilize), help (facilitate), show (demonstrate),
  start (commence), enough (sufficient), about (approximately), unless the
  field uses the longer word as a term.
- **Keep the writer's terms.** If they say "model", don't switch to
  "architecture" halfway through. If they say «النموذج», don't swap in
  «المعمارية».
- **No upgrades.** Don't replace "big" with "substantial" or "important" with
  "paramount" to sound academic.
- **Cut intensifiers and stacked adjectives:** "a very highly effective,
  robust and scalable method" → "an effective method" (keep "robust" or
  "scalable" only if the text shows it).
- **Transitions only when they connect.** "However" for a real contrast,
  "therefore" for a real consequence. Never Moreover → Furthermore →
  Additionally in a row.

### Voice

- **Natural writing isn't perfect.** A slightly informal phrase in a student
  report, a favorite word used twice, an unusual but clear sentence order:
  keep them.
- **Uneven polish is human.** Don't sand every sentence to the same finish.
  In light mode, unchanged sentences next to edited ones are the goal.
- **Analogies, examples, opinions and personal asides stay word for word.**
- **With a writing sample,** match its sentence length, vocabulary level and
  punctuation (see `voice_profile_guide.md`).

### Academic writing

- **Hedging:** keep "may", "suggests", "is likely" where the evidence calls
  for it. Cut stacked hedges ("may potentially suggest").
- **Voice:** active where it's clearer ("We trained the model"); passive is
  normal in methods ("Samples were collected").
- **Citations:** consistent style, correct spacing; content untouched.
- **Numbering:** consistent section, figure and equation numbering. Report
  any renumbering.

## 6. Output format

```
Mode: light · Register: academic · About 14 changes in 7 paragraphs

<edited text, complete, clean, original formatting>

**Notes**

**Main changes**
- Cut three stacked transitions (Moreover, Furthermore, Additionally).
- Fixed citation spacing and format in 4 places.
- Split the long paragraph in Section 2 into two.
- Numbered "Background" as Section 2 to match the other sections.

**Removed**
- "and better learning" (Section 2): overlaps with "training efficiency".

**Suggestions**
- Section 2: one sentence on why teacher forcing helps would make the point
  clearer.

**Check**
- Sutskever et al. (2014) is cited for vanishing gradients (Section 1);
  usually credited to Hochreiter & Schmidhuber (1997).
```

- Leave out a Notes heading that has nothing under it.
- The summary line is for documents of roughly 300 words or more. For a
  short paragraph, skip it.
- Group similar edits. Don't list every word.
- Write the Notes in the user's language.

## 7. Feedback mode format

```
Mode: feedback · Register: academic · 9 issues

**Section 1, paragraph 2**
- "plays a crucial role in": Stock phrase; says nothing about what the
  mechanism does. Try: "lets the decoder focus on…" (your words).
- "Moreover, … Furthermore, …": Two padding transitions in a row. Try
  joining the sentences, or cut both.

**Section 2, paragraph 1**
- "training stability, training efficiency and better learning": "better
  learning" is vague and overlaps with efficiency. Say what improves, or
  cut it.

**Check**
- Sutskever et al. (2014) cited for vanishing gradients; verify.

**Overall**
- Sentences in Section 3 are all 18–22 words; mix in a few shorter ones.
```

- Quote the original phrase exactly.
- Give the reason in a few words, then a fix. Suggested fixes follow the
  same rules: no new claims, same meaning, right register.
- Order by position in the document. End with document-level issues
  (rhythm, repeated phrases, register).

## 8. Reading compare_versions.py

```bash
python3 scripts/compare_versions.py original.txt edited.txt --register academic
```

| Section | What to do |
|---------|------------|
| REMOVED | Was it merged elsewhere? If not, restore it or add a `Removed:` note. |
| DROPPED LIST ITEMS | Restore the item or add a `Removed:` note. |
| WORDS NOT FOUND | Check for meaning shifts (integrated → unordered). Fine if you cut filler. |
| ADDED | Is it a new claim? Remove it and move it to Suggestions. A heavy rewording of an original sentence is fine. |
| NUMBERS / CITATIONS / EQUATIONS / REFERENCES | Must match. Differences only for format fixes or renumbering you report. |
| NEW CONTRACTIONS | Expand them in academic or formal text. |
| PLACEHOLDERS | Remove from the text; move to Notes. |
| NEW FLAGGED PHRASES | Rephrase directly; don't swap clichés. |
| Changed % | In light mode, a high share of substantial changes means you went too far. |

The script compares words, not meaning. It can miss a shift that keeps the
same words and can flag a harmless rewording. Use it as a checklist, then
reread.
