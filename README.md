# humanize-skill

[![CI](https://github.com/yazansedih/humanize-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/yazansedih/humanize-skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)

A Claude Skill that helps you write clearly and naturally in your own voice.

It works on essays, research papers, reports, emails and posts, in English
and Arabic. Claude learns how you write, finds the generic parts of a draft,
and edits them without touching your facts, data or citations.

## Why I built it

A friend of mine wrote his research paper himself, every word. An AI
detector flagged it anyway.

That's a known problem: detectors are unreliable, and they regularly flag
real human writing. So this skill doesn't try to fool them. It focuses on
what you can actually control: clear writing that sounds like you.

## Features

- **Keeps your voice.** Give Claude a sample of your writing and it profiles
  your sentence length, vocabulary, punctuation habits and use of "I" or
  "we", then edits to match.
- **Finds generic patterns.** A scanner flags overused words ("delve",
  "crucial", "leverage"), formula sentences ("It's not just X, it's Y"),
  stacked transitions, heavy hedging and em dash overuse, with line numbers
  and suggested fixes.
- **Checks rhythm.** An analyzer measures sentence length variety and points
  to runs of sentences that all sound the same.
- **Protects your content.** Meaning, facts, numbers, citations, technical
  terms and formatting stay as they are. Claude never invents sources.
- **English and Arabic.** Including Modern Standard Arabic for academic
  writing, with guidance on translated-sounding phrasing and repetitive
  connectors like «بالإضافة إلى ذلك» and «علاوة على ذلك».
- **Explains its edits.** You get the edited text, plus a short list of the
  main changes when that's useful, so you can learn and decide what to keep.
- **No dependencies.** The scripts use Python's standard library only.

## What's inside

```
humanize-skill/
├── .claude-plugin/
│   ├── marketplace.json               Lets Claude Code install this repo as a plugin marketplace
│   └── plugin.json                    Plugin name, version, author and license
├── skills/
│   └── humanize/                      The skill itself (this is the folder you zip or copy)
│       ├── SKILL.md                   Instructions Claude follows: workflow, rules, when to use each file
│       ├── .gitignore                 Keeps Python caches and OS files out of git
│       ├── references/
│       │   ├── ai_writing_patterns.md     Catalog of generic patterns, each with a fix
│       │   ├── voice_profile_guide.md     How to read a voice profile and edit to match it
│       │   ├── arabic_writing_guide.md    Arabic-specific guidance for natural, clear MSA
│       │   └── before_after_examples.md   Six worked edits in English and Arabic
│       └── scripts/
│           ├── ai_pattern_scanner.py          Flags AI-style words, phrases and habits by line
│           ├── sentence_variety_analyzer.py   Measures sentence length variety and rhythm
│           └── voice_profile_extractor.py     Builds a profile of your writing style from a sample
├── tests/
│   ├── test_scripts.py                Tests for the three scripts (standard library unittest)
│   └── samples/                       English and Arabic sample texts the tests run on
├── .github/workflows/ci.yml           Runs the tests and validates the plugin on every push
├── .gitignore                         Python caches, zips, OS and editor files
├── README.md                          This file
├── LICENSE                            MIT license
└── CONTRIBUTING.md                    How to add patterns, examples, scripts or languages
```

Claude reads `SKILL.md` when the skill is triggered, and opens the reference
files or runs the scripts only when a task needs them.

## Installation

### Claude Code (plugin marketplace, recommended)

Add this repo as a marketplace, then install the plugin:

```bash
claude plugin marketplace add yazansedih/humanize-skill
claude plugin install humanize@humanize-skill
```

Or, inside a Claude Code session:

```
/plugin marketplace add yazansedih/humanize-skill
/plugin install humanize@humanize-skill
```

To get updates later, run `claude plugin marketplace update humanize-skill`.

### Claude Code (manual copy)

If you'd rather not use the marketplace, copy the skill folder into your
skills directory.

For all your projects:

```bash
git clone https://github.com/yazansedih/humanize-skill.git
mkdir -p ~/.claude/skills
cp -r humanize-skill/skills/humanize ~/.claude/skills/humanize
```

For one project only (run from that project's root):

```bash
mkdir -p .claude/skills
cp -r /path/to/humanize-skill/skills/humanize .claude/skills/humanize
```

Claude Code picks it up automatically. Ask "what skills are available?" to
check.

### Claude app (claude.ai)

Custom skills need a paid plan with code execution enabled.

1. Download or clone this repo.
2. Zip the `humanize` folder (the folder itself, not just its contents):
   ```bash
   cd humanize-skill/skills
   zip -r humanize.zip humanize
   ```
3. In Claude, go to **Settings → Capabilities → Skills** and upload
   `humanize.zip`.
4. Make sure the skill is switched on.

## Usage

You don't need to name the skill. Ask for what you want and Claude uses it
when it fits. Some prompts to try:

- "Polish this paragraph from my thesis. Keep it academic but less stiff."
- "Here are two essays I wrote last year. Learn my style, then edit this new
  draft to sound like me."
- "This email to my professor sounds robotic. Can you fix it?"
- "Rewrite my LinkedIn post so it sounds like a person wrote it. Don't make
  it longer."
- "Check this abstract for generic AI-style phrases and tell me what to
  change, but don't rewrite it."
- «راجع هذه الفقرة من بحثي وخلّها أوضح وأقل ركاكة، بدون ما تغيّر المعنى.»
- «هاد إيميل لمديري، بدي ياه رسمي بس طبيعي.»

### Running the scripts yourself

The scripts work on their own too. Each takes a file path (or text on
stdin), and supports `--help` and `--json`.

```bash
cd skills/humanize/scripts

# Find generic words, formula sentences, hedging, transitions, em dashes
python3 ai_pattern_scanner.py my_essay.txt

# Measure sentence length variety; --sentences adds a per-sentence chart
python3 sentence_variety_analyzer.py my_essay.txt --sentences

# Profile your writing style from a sample (300+ words works best)
python3 voice_profile_extractor.py my_old_essay.txt

# Pipe text in, get JSON out
cat draft.txt | python3 ai_pattern_scanner.py --json
```

Sample output from the scanner:

```
[phrase] line 1, col 1: "In today's fast-paced world"
    fix: generic opening; start with your point or a specific fact
[word] line 1, col 49: "crucial"
    fix: important, key; or show why it matters
[transition] line 3, col 1: "Moreover"
    fix: padding transition; cut it or join the sentences
```

A flag is a prompt to look again, not an error. If a flagged word is the
right word, keep it.

### Running the tests

From the repo root (no installs needed):

```bash
python3 -m unittest discover -s tests -v
```

## Known limitations

The scripts count words and match patterns. They don't parse grammar, so
some numbers are estimates. Claude is told to treat the output as a guide
and to read the text itself.

- **Arabic first person is undercounted.** Arabic often builds "I" into the
  verb (كتبتُ, "I wrote"). Without diacritics, كتبت could also mean "you
  wrote" or "she wrote", so the voice profile only counts separate words
  like أنا and لي, and "we" verbs like جمعنا. A writer who uses "I" a lot
  may still show a low score.
- **English passive voice is a rough count.** The voice profile counts
  "is/was/were + a word ending in -ed or -en". That catches "was tired",
  which isn't passive, and misses "was built", which is.
- **Word lists are fixed.** The scanner only knows the patterns in its
  lists. Text with no flags can still sound generic, and a flagged word can
  be exactly the right one.
- **Short samples are noisy.** Voice profiles from under about 300 words are
  marked as low reliability.
- **Languages.** Only English and Arabic have pattern lists and guides.
  Other languages get the sentence statistics only.

Fixing the first two properly would need a grammar library, which would
break the "standard library only" rule. Ideas for better heuristics are
welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Disclaimer

This is **not** a tool for bypassing AI detectors, and it makes **no
guarantees** about what any detector will say about your text. Detectors are
unreliable in both directions; they flag human writing and miss AI writing.
The skill's goal is clearer, more natural writing that sounds like you.

If you're a student, check your institution's rules on AI assistance. The
skill is built to help you improve your own writing, not to write
assignments for you to submit as your own.

## Contributing

Contributions are welcome: new patterns, better examples, script
improvements, or support for another language. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)

## Author

Yazan Al-Sedih ([@yazansedih](https://github.com/yazansedih))
