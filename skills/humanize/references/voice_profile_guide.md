# Voice profile guide

How to read the output of `scripts/voice_profile_extractor.py` and use it to
edit in someone's own voice.

## Contents

1. [Getting a good sample](#1-getting-a-good-sample)
2. [Reading the profile](#2-reading-the-profile)
3. [Applying the profile while editing](#3-applying-the-profile-while-editing)
4. [What the numbers can't tell you](#4-what-the-numbers-cant-tell-you)
5. [Profile template](#5-profile-template)

---

## 1. Getting a good sample

- **Their own words.** Old essays, blog posts, emails, chat messages they
  wrote. Not text they edited with AI.
- **Same kind of writing if possible.** A casual email sample won't tell you
  much about their academic register. If all you have is casual, use it for
  vocabulary and stance, and keep the formality from the draft.
- **Enough of it.** Under 300 words the script marks reliability as low.
  800 words or more across two or three pieces gives a steady picture. Join
  several files with `cat a.txt b.txt | python3 scripts/voice_profile_extractor.py`.

If the sample is full of scanner flags (run `ai_pattern_scanner.py` on it),
it probably isn't their natural voice. Tell the user, and use the draft
instead.

## 2. Reading the profile

### Sentences

| Field | What it means | Typical ranges |
|-------|---------------|----------------|
| `average_length` | Words per sentence | casual 8-14, professional 12-20, academic 18-28 |
| `stdev` | How much lengths vary | under 4 is flat; 6+ is lively |
| `short_share` | Share of sentences of 8 words or fewer | 0.1-0.4 is common in human writing |
| `long_share` | Share of 25+ word sentences | high in academic writing |
| `style` | short / medium / long / very long | a summary of the average |

Arabic sentences often run longer than English ones because clauses chain
with و and commas. Compare an Arabic draft with an Arabic sample, not with
English norms.

### Vocabulary

| Field | What it means |
|-------|---------------|
| `type_token_ratio` | Unique words / total words. Falls as texts get longer, so only compare samples of similar size. |
| `moving_average_ttr` | The same idea over 100-word windows. Fairer for comparing. Around 0.70-0.80 is typical English prose; Arabic runs higher because prefixes and suffixes attach to words. |
| `average_word_length` | Longer averages usually mean more Latinate or technical vocabulary. |
| `favorite_words` | Content words they repeat. These are part of the voice; reuse them. |

### Person and stance

- **First person singular** (I, me, my / أنا، لي، رأيي): if it's above about
  1 per 100 words, the writer is comfortable with "I". Don't strip it out to
  sound "more academic" unless their field forbids it.
- **First person plural** (we, our / نحن، جمعنا): common in research writing
  and team emails.
- **Second person** (you / أنت): direct address. Fine in posts and guides;
  usually not in papers.
- **Hedging**: how cautious they are. High hedging plus academic register is
  often a careful researcher. Keep the caution, cut the stacking.

### Formality

English:

- `contractions_per_100_words`: 1+ means a relaxed register. Keep "don't"
  and "it's" in their edits. Zero means formal; don't add any.
- `formal_connectors_per_100_words`: thus, therefore, moreover. If they use
  these naturally, keep a few. Just don't stack them.
- `casual_markers_per_100_words`: really, pretty, stuff, honestly. These are
  voice, not mistakes, in casual text.
- `passive_per_100_sentences`: a rough estimate. Methods sections run high.

Arabic:

- `ar_register`: MSA, mixed, or dialect-leaning, from marker words.
- `ar_msa_markers_per_100_words` / `ar_dialect_markers_per_100_words`: the
  counts behind that label.
- `ar_tamma_constructions_per_100_sentences`: how often they use «تم +
  مصدر». If their own writing rarely does, don't introduce it.

### Punctuation (per 100 words)

This is one of the most personal signals. Some people never use semicolons.
Some love parentheses. Match what they do:

- `em_dashes` at 0: never add one.
- `semicolons` at 0: don't add any; use a period.
- `parentheses` high: asides are part of how they think. Keep some.
- `question_marks` high: they write rhetorically. Keep a question or two.
- `exclamation_marks`: casual enthusiasm. Keep in posts; usually trim in
  formal writing unless the sample is also formal and still uses them.

### Openers and phrases

`common_openers` shows how they start sentences. `common_phrases` shows
two- and three-word phrases they repeat. Reuse their natural openers instead
of your own. Watch for repeated phrases that are tics in the *draft* though;
voice is a pattern across pieces, not one phrase used five times in a row.

### Summary

The `summary` list at the end translates the numbers into plain
instructions. Start there, then check the details.

## 3. Applying the profile while editing

1. **Set targets.** Note their average sentence length and spread, their
   person, contractions, and punctuation habits. Write these down before
   editing.
2. **Edit toward the targets, not past them.** If they average 14 words, an
   edit that averages 22 has replaced their voice. If they use "I" a lot,
   an edit with none has too.
3. **Borrow their words.** When you need a replacement word, prefer one from
   their `favorite_words` or one they'd plausibly use. Don't upgrade their
   vocabulary.
4. **Keep their structure habits.** If they open with a question or a short
   claim, do that. If they explain then give the example, keep that order.
5. **Check after.** Run the extractor on your edit and compare the main
   numbers. Big jumps in average length, contractions, or em dashes mean you
   drifted.

```bash
python3 scripts/voice_profile_extractor.py sample.txt --json > before.json
python3 scripts/voice_profile_extractor.py edited.txt --json > after.json
```

### When the voice and the task conflict

A casual sample and a formal assignment: keep their vocabulary level,
sentence rhythm and stance, and raise the formality only as far as the task
needs (drop slang and contractions, keep the rest). Tell the user you did
this.

Contractions in particular: in academic or formal text, never introduce
them, even if the sample uses them freely. Keep any the draft already has,
and mention in the Notes that formal writing usually spells them out.

When their habit is a real problem (every sentence 40 words long, say), fix
the problem but stay close: split into 20-word sentences, not 8-word ones.

## 4. What the numbers can't tell you

The script counts surface features. It can't see:

- how they build an argument (claim first or evidence first)
- their humor, irony, or warmth
- which examples they reach for
- what they'd never say

Read the sample yourself as well. Two or three sentences of it, quoted in
your reasoning as reference points, often help more than the numbers.

Arabic detection is approximate. Pronouns attached to verbs (كتبتُ،
قرأتُ) are only partly caught, so first-person counts may be low. Check the
sample directly.

## 5. Profile template

Fill this in (in your reasoning, or for the user if they ask) before editing:

```markdown
## Voice profile: [name or "user"]

Source: [what the sample was, word count, reliability]
Language / register: [English, academic] / [Arabic MSA, professional] / ...

Sentences: avg [N] words, range [min-max], [short/medium/long], variety [flat/moderate/lively]
Paragraphs: about [N] sentences each
Person: [I / we / impersonal], second person: [yes/no]
Contractions: [often / sometimes / never]
Punctuation: em dashes [never/sometimes/often], semicolons [..], parentheses [..], questions [..]
Hedging: [light / moderate / heavy]
Favorite words and phrases: [...]
Typical openers: [...]
Habits to keep: [e.g. starts paragraphs with a short claim; uses "honestly"]
Habits to soften: [e.g. very long sentences in the methods section]
Never add: [e.g. em dashes, "moreover", exclamation marks]
```
