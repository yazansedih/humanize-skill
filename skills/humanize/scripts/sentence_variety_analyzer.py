#!/usr/bin/env python3
"""Measure sentence length and rhythm in a draft.

Reports:
  * sentence count, average / min / max length in words, standard deviation
  * a variety score from 0 to 100 (how much the lengths and openers vary)
  * paragraph lengths, and whether every paragraph is about the same size
  * repeated sentence openers (same first word or first two words)
  * runs of consecutive sentences that are all about the same length
  * very long sentences worth splitting
  * paragraphs that open the same way, or with a transition, several in a row
  * runs of "X is Y. It does Z. This means W." (sentences opening with it/this)
  * paragraphs that nearly all end on a neat summary sentence

Flat rhythm, where every sentence lands at 15 to 20 words, is one of the
clearest signs of generic text. This script points to the exact lines.

Works with English and Arabic. Arabic sentences end at . ! ? ؟ and diacritics
are ignored when counting words.

Usage:
    python3 sentence_variety_analyzer.py draft.txt
    python3 sentence_variety_analyzer.py draft.txt --json
    cat draft.txt | python3 sentence_variety_analyzer.py --run-length 3

Standard library only. Python 3.8+.
"""

import argparse
import bisect
import json
import re
import statistics
import sys
from collections import Counter

# ---------------------------------------------------------------------------
# Text helpers (kept in each script so any one file can be copied on its own)
# ---------------------------------------------------------------------------

ARABIC_CHAR_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")
LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
DIACRITIC_RE = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
WORD_RE = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|\d+(?:[.,]\d+)*")
TERMINATOR_RE = re.compile(r"[.!?؟…]+[\"'”’)\]»]*(?=\s|$)")
LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+•]|\d+[.)])\s+")
HEADING_RE = re.compile(r"^\s*#{1,6}\s")
FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
TABLE_RE = re.compile(r"^\s*\|")
QUOTE_RE = re.compile(r"^\s*>\s?")
ABBREVIATIONS = {
    "e.g", "i.e", "etc", "vs", "dr", "mr", "mrs", "ms", "prof", "fig", "figs", "no", "vol",
    "pp", "p", "al", "approx", "st", "jr", "sr", "cf", "eq", "inc", "ltd", "co", "ch", "ed", "eds",
}


def read_input(path):
    """Return text from a file path, or from stdin when path is None or '-'."""
    if path in (None, "-"):
        if sys.stdin.isatty():
            sys.exit("error: no input. Pass a file path or pipe text on stdin (see --help).")
        return sys.stdin.read()
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return handle.read()
    except FileNotFoundError:
        sys.exit(f"error: file not found: {path}")
    except UnicodeDecodeError:
        sys.exit(f"error: {path} is not UTF-8 text. Save it as UTF-8 and try again.")


def detect_language(text):
    """Return 'ar', 'en', 'mixed' or 'unknown' based on letter counts."""
    arabic = len(ARABIC_CHAR_RE.findall(text))
    latin = len(LATIN_CHAR_RE.findall(text))
    if arabic + latin == 0:
        return "unknown"
    share = arabic / (arabic + latin)
    if share >= 0.6:
        return "ar"
    if share <= 0.4:
        return "en"
    return "mixed"


def words_in(text):
    return WORD_RE.findall(DIACRITIC_RE.sub("", text))


def iter_blocks(text):
    """Yield (paragraph_index, [(line_no, line), ...]) for each prose block.

    Blank lines and headings end a paragraph. Fenced code blocks and Markdown
    tables are skipped, and blockquote markers are stripped. Each list item starts its own
    block (so it becomes its own sentence) but stays in the same paragraph.
    Headings are skipped: they are labels, not sentences.
    """
    paragraph, block = 0, []
    in_code = False
    for line_no, line in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(line):
            in_code = not in_code
            line = ""  # a fence ends the current paragraph
        elif in_code or TABLE_RE.match(line):
            line = ""  # code and tables are not prose
        line = QUOTE_RE.sub("", line)
        if not line.strip() or HEADING_RE.match(line):
            if block:
                yield paragraph, block
                block = []
            paragraph += 1
            continue
        if LIST_ITEM_RE.match(line):
            if block:
                yield paragraph, block
            block = [(line_no, LIST_ITEM_RE.sub("", line))]
            continue
        block.append((line_no, line))
    if block:
        yield paragraph, block


def is_abbreviation(before):
    """True if the text right before a period ends in an abbreviation or initial."""
    match = re.search(r"(\S+)$", before)
    if not match:
        return False
    token = match.group(1).lstrip("([\"'“")
    if token.lower() in ABBREVIATIONS:
        return True
    if re.fullmatch(r"[A-Z]", token):  # initial, as in "J. Smith"
        return True
    return bool(re.fullmatch(r"(?:[A-Za-z]\.)+[A-Za-z]", token))  # "U.S", "e.g"


def split_sentences(text):
    """Split text into sentences: [{'text', 'line', 'paragraph', 'words'}, ...]."""
    sentences = []
    for paragraph, block in iter_blocks(text):
        joined, starts, line_numbers = "", [], []
        for line_no, line in block:
            if joined:
                joined += " "
            starts.append(len(joined))
            line_numbers.append(line_no)
            joined += line.strip()

        def add(start, end):
            raw = joined[start:end]
            stripped = raw.strip()
            if not stripped or not words_in(stripped):
                return
            offset = start + (len(raw) - len(raw.lstrip()))
            line = line_numbers[bisect.bisect_right(starts, offset) - 1]
            sentences.append({"text": stripped, "line": line, "paragraph": paragraph,
                              "words": len(words_in(stripped))})

        position = 0
        for m in TERMINATOR_RE.finditer(joined):
            if m.group().rstrip("\"'”’)]»") == "." and is_abbreviation(joined[position:m.start()]):
                continue
            add(position, m.end())
            position = m.end()
        add(position, len(joined))
    return sentences


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

# Arabic conjunction prefixes stripped from openers so "وقد" and "قد" count together.
AR_PREFIX_RE = re.compile(r"^[وف](?=\w{2,})")
# Coefficient of variation (stdev / mean) of sentence length that earns full
# marks for length variety. Edited human prose usually sits around 0.5 to 0.7;
# generic machine text often falls below 0.35.
TARGET_CV = 0.6
# Default "long sentence" cut-offs in words. Arabic tolerates longer sentences.
LONG_SENTENCE = {"en": 35, "ar": 45}


# Sentence openers that point back to the previous sentence. Three in a row
# gives the "X is Y. It does Z. This means W." shape.
BACK_REFERENCE_OPENERS = {"it", "this", "these", "that", "those", "they", "such", "هذا", "هذه", "ذلك", "تلك"}
TRANSITION_OPENERS = {"however", "moreover", "furthermore", "additionally", "also", "thus", "therefore",
                      "hence", "consequently", "overall", "notably", "importantly", "similarly", "finally",
                      "علاوه", "بالاضافه", "اضافه", "كما", "لذلك", "بالتالي", "ختاما"}
# A last sentence opening with one of these usually restates the paragraph.
SUMMARY_OPENERS = {"this", "overall", "thus", "therefore", "hence", "ultimately", "together", "in", "so",
                   "هذا", "بالتالي", "لذلك", "هكذا", "اذن", "باختصار", "خلاصه"}


def fold_opener(word):
    return word.translate(str.maketrans("أإآة", "ااا" + "ه"))


def opener(sentence, n=1):
    tokens = [AR_PREFIX_RE.sub("", w.lower()) for w in words_in(sentence)[:n]]
    return " ".join(tokens)


def find_uniform_runs(lengths, min_run):
    """Return (start, end) index pairs of runs where lengths barely change.

    A run is "uniform" when the gap between its longest and shortest sentence
    is at most max(3 words, 25% of the run's average length).
    """
    runs, start = [], 0
    while start < len(lengths):
        end = start + 1
        while end < len(lengths):
            window = lengths[start:end + 1]
            spread = max(window) - min(window)
            if spread > max(3, 0.25 * statistics.mean(window)):
                break
            end += 1
        if end - start >= min_run:
            runs.append((start, end - 1))
            start = end
        else:
            start += 1
    return runs


def analyze(text, language, min_run=4, long_limit=None):
    sentences = split_sentences(text)
    if long_limit is None:
        long_limit = LONG_SENTENCE.get(language, 35)
    lengths = [s["words"] for s in sentences]
    result = {"language": language, "sentence_count": len(sentences)}
    if not sentences:
        result["error"] = "no sentences found"
        return result

    mean = statistics.mean(lengths)
    stdev = statistics.pstdev(lengths)
    cv = stdev / mean if mean else 0.0

    first_words = [opener(s["text"]) for s in sentences]
    opener_counts = Counter(first_words)
    unique_share = len(opener_counts) / len(sentences)
    length_part = min(cv / TARGET_CV, 1.0) * 70
    opener_part = unique_share * 30
    score = round(length_part + opener_part)

    two_word = Counter(opener(s["text"], 2) for s in sentences if s["words"] >= 2)
    repeated_openers = [
        {"opener": w, "count": c, "lines": [s["line"] for s, f in zip(sentences, first_words) if f == w]}
        for w, c in opener_counts.most_common() if c >= 2 and len(sentences) >= 4
    ]
    repeated_pairs = [{"opener": w, "count": c} for w, c in two_word.most_common() if c >= 2]
    back_to_back = [
        {"opener": first_words[i], "sentences": [i, i + 1],
         "lines": [sentences[i - 1]["line"], sentences[i]["line"]]}
        for i in range(1, len(sentences)) if first_words[i] and first_words[i] == first_words[i - 1]
    ]

    runs = [
        {"from_sentence": a + 1, "to_sentence": b + 1,
         "from_line": sentences[a]["line"], "to_line": sentences[b]["line"],
         "sentences": b - a + 1, "lengths": lengths[a:b + 1]}
        for a, b in find_uniform_runs(lengths, min_run)
    ]

    long_sentences = [{"line": s["line"], "words": s["words"], "start": s["text"][:60]}
                      for s in sentences if s["words"] > long_limit]

    paragraphs = {}
    for s in sentences:
        p = paragraphs.setdefault(s["paragraph"], {"line": s["line"], "sentences": 0, "words": 0})
        p["sentences"] += 1
        p["words"] += s["words"]
    paragraph_list = list(paragraphs.values())
    para_words = [p["words"] for p in paragraph_list]
    para_cv = statistics.pstdev(para_words) / statistics.mean(para_words) if len(para_words) > 1 else None

    def where(first, last, line_a, line_b):
        lines = f"line {line_a}" if line_a == line_b else f"lines {line_a}-{line_b}"
        return f"Sentences {first}-{last} ({lines})"

    # Paragraph-level patterns.
    para_first, para_last, para_size = {}, {}, Counter()
    for s, first in zip(sentences, first_words):
        para_first.setdefault(s["paragraph"], (fold_opener(first), s["line"]))
        para_last[s["paragraph"]] = fold_opener(first)
        para_size[s["paragraph"]] += 1
    order = sorted(para_first)
    same_opener_runs, transition_runs = [], []
    run = [order[0]] if order else []
    for prev, cur in zip(order, order[1:]):
        if para_first[cur][0] and para_first[cur][0] == para_first[prev][0]:
            run.append(cur)
        else:
            if len(run) >= 3:
                same_opener_runs.append(run)
            run = [cur]
    if len(run) >= 3:
        same_opener_runs.append(run)
    run = []
    for p in order:
        if para_first[p][0] in TRANSITION_OPENERS:
            run.append(p)
        else:
            if len(run) >= 3:
                transition_runs.append(run)
            run = []
    if len(run) >= 3:
        transition_runs.append(run)

    back_runs, run = [], []
    for i, first in enumerate(first_words):
        if fold_opener(first) in BACK_REFERENCE_OPENERS:
            run.append(i)
        else:
            if len(run) >= 3:
                back_runs.append(run)
            run = []
    if len(run) >= 3:
        back_runs.append(run)

    multi = [p for p in order if para_size[p] >= 3]
    summary_endings = [p for p in multi if para_last[p] in SUMMARY_OPENERS]

    flags = []
    if len(sentences) >= 5 and cv < 0.35:
        flags.append(f"Sentence lengths barely vary (stdev {stdev:.1f} words on an average of {mean:.1f}). "
                     "Mix in some short sentences and let a few run longer.")
    for run in runs:
        flags.append(f"{where(run['from_sentence'], run['to_sentence'], run['from_line'], run['to_line'])}: "
                     f"{run['sentences']} in a row of similar length {run['lengths']}. Break the pattern.")
    for item in back_to_back:
        flags.append(f"{where(*item['sentences'], *item['lines'])}: consecutive sentences both start "
                     f"with \"{item['opener']}\".")
    for item in repeated_openers:
        # A third of sentences on one opener is a pattern; fewer is usually just voice ("I", "We").
        if item["count"] / len(sentences) >= 0.3 and item["count"] >= 3:
            flags.append(f"\"{item['opener']}\" opens {item['count']} of {len(sentences)} sentences.")
    for item in long_sentences:
        flags.append(f"Line {item['line']}: {item['words']}-word sentence. Consider splitting it.")
    for run in same_opener_runs:
        flags.append(f"{len(run)} paragraphs in a row (from line {para_first[run[0]][1]}) start with "
                     f"\"{para_first[run[0]][0]}\". Open some of them differently.")
    for run in transition_runs:
        flags.append(f"{len(run)} paragraphs in a row (from line {para_first[run[0]][1]}) open with a transition.")
    for run in back_runs:
        flags.append(f"{where(run[0] + 1, run[-1] + 1, sentences[run[0]]['line'], sentences[run[-1]]['line'])}: "
                     f"{len(run)} sentences in a row open with it/this/these. Vary the shape.")
    if len(summary_endings) >= 3 and len(summary_endings) >= 0.5 * len(multi):
        flags.append(f"{len(summary_endings)} of {len(multi)} longer paragraphs end on a summary sentence "
                     "(This / Overall / Thus...). Let some end on the point itself.")
    if para_cv is not None and len(para_words) >= 3 and para_cv < 0.15:
        flags.append("Every paragraph is about the same length. Vary them; a one-line paragraph can land a point.")

    result.update({
        "word_count": sum(lengths),
        "average_length": round(mean, 1),
        "median_length": statistics.median(lengths),
        "min_length": min(lengths),
        "max_length": max(lengths),
        "stdev": round(stdev, 1),
        "coefficient_of_variation": round(cv, 2),
        "variety_score": score,
        "variety_label": "low" if score < 50 else "moderate" if score < 75 else "good",
        "length_buckets": {
            "short (1-8)": sum(1 for n in lengths if n <= 8),
            "medium (9-20)": sum(1 for n in lengths if 9 <= n <= 20),
            "long (21-35)": sum(1 for n in lengths if 21 <= n <= 35),
            "very long (36+)": sum(1 for n in lengths if n > 35),
        },
        "paragraphs": paragraph_list,
        "repeated_openers": repeated_openers,
        "repeated_two_word_openers": repeated_pairs,
        "uniform_runs": runs,
        "long_sentences": long_sentences,
        "paragraph_opener_runs": [[para_first[p][0] for p in r] for r in same_opener_runs],
        "back_reference_runs": [[i + 1 for i in r] for r in back_runs],
        "summary_endings": len(summary_endings),
        "flags": flags,
        "sentences": [{"line": s["line"], "words": s["words"]} for s in sentences],
    })
    return result


def bar(n, scale=1):
    return "#" * max(1, round(n / scale))


def print_report(r, source, show_sentences):
    print(f"Sentence variety: {source}")
    if r.get("error"):
        print(f"  {r['error']}")
        return
    print(f"Language: {r['language']}   Sentences: {r['sentence_count']}   Words: {r['word_count']}")
    print()
    print(f"  Average length   {r['average_length']} words (median {r['median_length']})")
    print(f"  Shortest/longest {r['min_length']} / {r['max_length']} words")
    print(f"  Std deviation    {r['stdev']} (variation {r['coefficient_of_variation']})")
    print(f"  Variety score    {r['variety_score']}/100 ({r['variety_label']})")
    print()
    print("Length mix:")
    for label, count in r["length_buckets"].items():
        print(f"  {label:<16} {count}")
    print()
    print("Paragraphs:")
    for i, p in enumerate(r["paragraphs"], 1):
        print(f"  {i:>2}. line {p['line']:<4} {p['sentences']} sentence{'s' if p['sentences'] != 1 else ''}, {p['words']} words")
    if r["repeated_openers"]:
        print()
        print("Repeated openers:")
        for item in r["repeated_openers"]:
            print(f"  \"{item['opener']}\" x{item['count']} (lines {', '.join(map(str, item['lines']))})")
    if show_sentences:
        print()
        print("Sentence lengths:")
        for i, s in enumerate(r["sentences"], 1):
            print(f"  #{i:<3} line {s['line']:<4} {s['words']:>3} {bar(s['words'])}")
    print()
    if r["flags"]:
        print("Flags:")
        for flag in r["flags"]:
            print(f"  - {flag}")
    else:
        print("No rhythm problems found.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Analyze sentence length, rhythm and openers in English or Arabic text.",
        epilog="examples:\n"
               "  python3 sentence_variety_analyzer.py essay.txt\n"
               "  python3 sentence_variety_analyzer.py essay.txt --json\n"
               "  python3 sentence_variety_analyzer.py essay.txt --sentences --run-length 3",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", nargs="?", help="text file to analyze (omit or use '-' for stdin)")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    parser.add_argument("--lang", choices=["auto", "en", "ar"], default="auto",
                        help="language of the text (default: detect automatically)")
    parser.add_argument("--run-length", type=int, default=4, metavar="N",
                        help="flag N or more similar-length sentences in a row (default: 4)")
    parser.add_argument("--long", type=int, default=None, metavar="WORDS",
                        help="flag sentences longer than this (default: 35 English, 45 Arabic)")
    parser.add_argument("--sentences", action="store_true",
                        help="also print the length of every sentence as a small bar chart")
    args = parser.parse_args(argv)
    if args.run_length < 2:
        parser.error("--run-length must be at least 2")

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    text = read_input(args.file)
    language = detect_language(text) if args.lang == "auto" else args.lang
    result = analyze(text, language, min_run=args.run_length, long_limit=args.long)

    if args.json:
        result["source"] = args.file or "stdin"
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_report(result, args.file or "stdin", args.sentences)


if __name__ == "__main__":
    main()
