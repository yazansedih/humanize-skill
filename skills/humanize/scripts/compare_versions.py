#!/usr/bin/env python3
"""Compare an original text with its edited version and report what changed.

Run it after editing, as a safety check. It reports:
  * how many sentences were kept, lightly edited, rewritten, removed or added,
    and the percentage of sentences changed
  * sentences that seem to be gone (removed, or reworded beyond recognition)
  * list items and words from the original that are missing from the edit
    (for example "stability, efficiency and better learning" losing an item)
  * sentences that seem new (a possible added claim)
  * numbers, citations, equations and figure/table references that differ
  * contractions the edit introduced
  * placeholders and newly flagged AI-style phrases in the edit (uses
    ai_pattern_scanner.py from the same folder)

It works on words, not meaning, so read every item it reports and decide.
A "removed" sentence may have been merged into another; an "added" one may
be a heavy rewording. Both deserve a second look.

Usage:
    python3 compare_versions.py original.txt edited.txt
    python3 compare_versions.py original.txt edited.txt --json
    python3 compare_versions.py original.txt edited.txt --register academic --strict

Standard library only. Python 3.8+. English and Arabic.
"""

import argparse
import bisect
import difflib
import importlib.util
import json
import os
import re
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
CHAR_FOLD = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "’": "'", "‘": "'"}
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

STOPWORDS = set("""
a an the of to in on at by for with from as is are was were be been being it its this that these
those and or but if so than then not no do does did have has had can could will would should may
might must which who whom whose what when where why how into over about such also there their they
them we our i you your he she his her very more most this
""".split()) | {
    "في", "من", "علي", "الي", "عن", "مع", "ان", "كان", "كانت", "هذا", "هذه", "ذلك", "تلك", "التي",
    "الذي", "الذين", "ما", "لا", "لم", "لن", "قد", "كل", "بين", "عند", "بعد", "قبل", "حتي", "او",
    "ثم", "كما", "هو", "هي", "هم", "اي", "غير", "و",
}

# Connectors, hedges and stock words. Cutting them is often the point of an
# edit, so they never count as lost content.
FILLER = set("""
however moreover furthermore additionally addition notably importantly indeed thus hence therefore
overall ultimately essentially basically actually really very quite rather important crucial vital
essential pivotal key significant significantly plays play played playing role note noting noted
worth mention mentioning various numerous several certain particular particularly merely simply
""".split()) | {
    "تم", "يتم", "وفي", "وقد",
    "حيث", "ومن", "اضافه", "علاوه", "فضلا", "جدير", "بالذكر", "ذكر", "تجدر", "اشاره", "ختام",
    "سياق", "صدد", "اطار", "شك", "ثم", "بالتالي", "تالي", "لذلك", "كذلك", "ايضا", "يلعب", "تلعب",
    "دورا", "دور", "محوري", "حيوي", "كبير", "بشكل",
}

# Similarity thresholds, as the share of a sentence's content words found in
# the other version. Below REMOVED_BELOW an original sentence counts as gone;
# below ADDED_BELOW an edited sentence counts as new. 0.5 means "less than
# half of its words can be traced", which in testing separated real removals
# and additions from ordinary rewording.
REMOVED_BELOW = 0.5
ADDED_BELOW = 0.5
# A sentence whose word sequence is at least this similar counts as a light edit.
LIGHT_EDIT_RATIO = 0.85
MAX_ITEMS = 25


def read_file(path, label):
    if path == "-":
        if sys.stdin.isatty():
            sys.exit(f"error: no input on stdin for the {label} text.")
        return sys.stdin.read()
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return handle.read()
    except FileNotFoundError:
        sys.exit(f"error: file not found: {path}")
    except UnicodeDecodeError:
        sys.exit(f"error: {path} is not UTF-8 text. Save it as UTF-8 and try again.")


def detect_language(text):
    arabic = len(ARABIC_CHAR_RE.findall(text))
    latin = len(LATIN_CHAR_RE.findall(text))
    if arabic + latin == 0:
        return "unknown"
    share = arabic / (arabic + latin)
    return "ar" if share >= 0.6 else "en" if share <= 0.4 else "mixed"


def fold(text):
    text = DIACRITIC_RE.sub("", text).translate(ARABIC_DIGITS)
    return "".join(CHAR_FOLD.get(ch, ch) for ch in text).lower()


def normalize_word(word):
    word = fold(word)
    if ARABIC_CHAR_RE.search(word):
        word = re.sub(r"^(?:و|ف)(?=\w{3,})", "", word)
        word = re.sub(r"^(?:ب|ل|ك)?ال(?=\w{2,})", "", word)
    return word


def all_words(text):
    return [normalize_word(w) for w in WORD_RE.findall(DIACRITIC_RE.sub("", text))]


def content_words(text):
    return [w for w in all_words(text)
            if w not in STOPWORDS and w not in FILLER and (len(w) > 1 or w.isdigit())]


def iter_blocks(text):
    """Yield (paragraph, [(line_no, line), ...]); skips code, tables and headings."""
    paragraph, block, in_code = 0, [], False
    for line_no, line in enumerate(text.splitlines(), 1):
        if FENCE_RE.match(line):
            in_code = not in_code
            line = ""
        elif in_code or TABLE_RE.match(line):
            line = ""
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
    match = re.search(r"(\S+)$", before)
    if not match:
        return False
    token = match.group(1).lstrip("([\"'“")
    if token.lower() in ABBREVIATIONS or re.fullmatch(r"[A-Z]", token):
        return True
    return bool(re.fullmatch(r"(?:[A-Za-z]\.)+[A-Za-z]", token))


def split_sentences(text):
    sentences = []
    for _, block in iter_blocks(text):
        joined, starts, line_numbers = "", [], []
        for line_no, line in block:
            if joined:
                joined += " "
            starts.append(len(joined))
            line_numbers.append(line_no)
            joined += line.strip()

        def add(start, end):
            stripped = joined[start:end].strip()
            if stripped and WORD_RE.search(stripped):
                line = line_numbers[bisect.bisect_right(starts, start) - 1]
                sentences.append({"text": stripped, "line": line,
                                  "words": all_words(stripped), "content": content_words(stripped)})

        position = 0
        for m in TERMINATOR_RE.finditer(joined):
            if m.group().rstrip("\"'”’)]»") == "." and is_abbreviation(joined[position:m.start()]):
                continue
            add(position, m.end())
            position = m.end()
        add(position, len(joined))
    return sentences


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def similar(a, b):
    """Same word, or same stem: "stability"/"stable", "efficiency"/"efficient"."""
    if a == b:
        return True
    shortest = min(len(a), len(b))
    if shortest < 4:
        return False
    prefix = os.path.commonprefix([a, b])
    return len(prefix) >= max(4, round(0.6 * shortest))


def coverage(words, pool):
    """Share of `words` that have a similar word in `pool` (1.0 if words is empty)."""
    if not words:
        return 1.0
    pool = set(pool)
    hits = sum(1 for w in words if w in pool or any(similar(w, p) for p in pool))
    return hits / len(words)


def missing(words, pool):
    pool = set(pool)
    return [w for w in words if w not in pool and not any(similar(w, p) for p in pool)]


def windows(sentences):
    """Single sentences and consecutive pairs, to allow for merges and splits."""
    result = [(i, i) for i in range(len(sentences))]
    result += [(i, i + 1) for i in range(len(sentences) - 1)]
    return result


def window_words(sentences, span, key="content"):
    a, b = span
    return [w for s in sentences[a:b + 1] for w in s[key]]


def best_window(sentence, others, lo=0, hi=None):
    """Best-matching single sentence or pair in `others`, searched within [lo, hi]."""
    hi = len(others) - 1 if hi is None else hi
    best, best_cov = None, -1.0
    for span in windows(others):
        if span[0] < lo or span[1] > hi:
            continue
        cov = coverage(sentence["content"], window_words(others, span))
        if cov > best_cov:
            best, best_cov = span, cov
    if best is None:
        return best_window(sentence, others)
    return best, max(best_cov, 0.0)


# A match this strong is used as an anchor: sentences between two anchors are
# only compared with the original text between the same anchors, so a new
# sentence can't "match" words from an unrelated paragraph.
ANCHOR_COVERAGE = 0.8


def anchored_matches(sentences, others):
    """For each sentence, (span, coverage) of its best match in `others`, keeping order."""
    first = [best_window(s, others) if others else (None, 0.0) for s in sentences]
    anchors = [(i, span) for i, (span, cov) in enumerate(first) if span and cov >= ANCHOR_COVERAGE]
    results = []
    for i, s in enumerate(sentences):
        if not others:
            results.append((None, 0.0))
            continue
        before = [span for j, span in anchors if j < i]
        after = [span for j, span in anchors if j > i]
        lo = before[-1][0] if before else 0
        hi = after[0][1] if after else len(others) - 1
        if lo > hi:
            lo, hi = 0, len(others) - 1
        results.append(best_window(s, others, lo, hi))
    return results


LIST_RE = re.compile(
    r"(?P<head>[^.;:!?؟()]+?)(?P<mid>(?:\s*[,،]\s*[^,،.;:!?؟()]+?)+)"
    r"\s*[,،]?\s+(?:(?:and|or)\s+|و(?=\S))(?P<last>[^,،.;:!?؟()]+)",
    re.IGNORECASE)


def list_items(sentence_text):
    """Items of an "A, B and C" list in a sentence, as short phrases."""
    m = LIST_RE.search(sentence_text)
    if not m:
        return []
    head = m.group("head").split()[-3:]
    mids = [part.strip() for part in re.split(r"[,،]", m.group("mid")) if part.strip()]
    last = m.group("last").split()[:3]
    items = [" ".join(head)] + mids + [" ".join(last)]
    # Items that are only connectors ("In addition", «بالإضافة إلى ذلك») are not list items.
    items = [item for item in items if content_words(item)]
    return items if len(items) >= 3 else []


# ---------------------------------------------------------------------------
# Facts that must survive an edit
# ---------------------------------------------------------------------------

NUMBER_RE = re.compile(r"(?<![\w.])[-+]?\d+(?:[.,]\d+)*%?")
NAME = r"(?:[A-Z][\w'’-]+|[ء-ي]{2,})"
YEAR = r"(?:1[5-9]|20)\d{2}[a-z]?"
NARRATIVE_CITE_RE = re.compile(
    rf"({NAME})(?:\s+(?:et al\.?|and|&|و)\s*(?:{NAME})?)?\s*\(({YEAR})\)")
PAREN_GROUP_RE = re.compile(r"\(([^()]*\d{4}[^()]*)\)")
PAREN_CITE_RE = re.compile(
    rf"({NAME})(?:\s+(?:et al\.?|and|&|و)\s*(?:{NAME})?)?[\s,،]*({YEAR})")
NUMERIC_CITE_RE = re.compile(r"\[(\d+(?:\s*[-–,]\s*\d+)*)\]")
EQUATION_RE = re.compile(
    r"\$\$.+?\$\$|\$[^$\n]+\$|\\\[.+?\\\]|\\begin\{(equation|align)\*?\}.+?\\end\{\1\*?\}", re.DOTALL)
FIGURE_RE = re.compile(
    r"\b(fig(?:ure)?s?\.?|tables?|eq(?:uation)?s?\.?|sec(?:tion)?s?\.?)\s*\(?(\d+(?:\.\d+)*)\)?"
    r"|(الشكل|شكل|الجدول|جدول|المعادلة|معادلة)\s*(?:رقم\s*)?\(?(\d+)\)?", re.IGNORECASE)
CONTRACTION_RE = re.compile(
    r"(?<![\w'])(?:[a-z]+n't|(?:i|you|we|they|he|she|it|that|there|what|who|where|here|how|let)"
    r"(?:'re|'ve|'ll|'d|'m|'s))(?![\w'])", re.IGNORECASE)


def citations(text):
    found = Counter()
    for m in NARRATIVE_CITE_RE.finditer(text):
        found[f"{fold(m.group(1))} {m.group(2)}"] += 1
    for group in PAREN_GROUP_RE.finditer(text):
        for m in PAREN_CITE_RE.finditer(group.group(1)):
            found[f"{fold(m.group(1))} {m.group(2)}"] += 1
    for m in NUMERIC_CITE_RE.finditer(text):
        found["[" + re.sub(r"\s+", "", m.group(1)) + "]"] += 1
    return found


def figure_refs(text):
    refs = Counter()
    for m in FIGURE_RE.finditer(text):
        if m.group(1):
            kind = m.group(1).lower().rstrip(".s")
            kind = {"fig": "figure", "figure": "figure", "table": "table", "eq": "equation",
                    "equation": "equation", "sec": "section", "section": "section"}.get(kind, kind)
            refs[f"{kind} {m.group(2)}"] += 1
        else:
            kind = fold(m.group(3)).replace("ال", "", 1) if m.group(3).startswith("ال") else fold(m.group(3))
            refs[f"{kind} {m.group(4)}"] += 1
    return refs


def counter_diff(before, after):
    return sorted((before - after).elements()), sorted((after - before).elements())


def load_scanner():
    """Import ai_pattern_scanner.py from this folder, or return None."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ai_pattern_scanner.py")
    if not os.path.exists(path):
        return None
    spec = importlib.util.spec_from_file_location("ai_pattern_scanner", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def compare(original, edited, register=None):
    orig = split_sentences(original)
    edit = split_sentences(edited)
    edited_all = set(content_words(edited))
    result = {"language": detect_language(original), "register": register or "not set"}

    unchanged = light = rewritten = 0
    removed, dropped_items, missing_words = [], [], []
    for s, (span, cov) in zip(orig, anchored_matches(orig, edit)):
        if not edit:
            removed.append({"line": s["line"], "text": s["text"]})
            continue
        nearby = window_words(edit, (max(span[0] - 1, 0), min(span[1] + 1, len(edit) - 1)))
        if cov < REMOVED_BELOW:
            removed.append({"line": s["line"], "text": s["text"], "traceable": round(cov, 2)})
            continue
        # Share of the original's word sequence kept in order. Measured against the
        # original's length, so merging two sentences into one still counts as light.
        target = window_words(edit, span, "words")
        blocks = difflib.SequenceMatcher(None, s["words"], target, autojunk=False).get_matching_blocks()
        ratio = sum(b.size for b in blocks) / max(len(s["words"]), 1)
        if ratio == 1.0 and len(target) != len(s["words"]):
            ratio = 0.99  # every word kept, but words were added around it
        if ratio == 1.0:
            unchanged += 1
        elif ratio >= LIGHT_EDIT_RATIO:
            light += 1
        else:
            rewritten += 1
        for item in list_items(s["text"]):
            if coverage(content_words(item), nearby) < 0.5:
                dropped_items.append({"line": s["line"], "item": item.strip(), "sentence": s["text"]})
        gone = [w for w in missing(s["content"], nearby) if w not in edited_all
                and not any(similar(w, e) for e in edited_all) and not w.isdigit()]
        if gone:
            missing_words.append({"line": s["line"], "words": gone})

    added = []
    for s, (_, cov) in zip(edit, anchored_matches(edit, orig)):
        if not orig:
            added.append({"line": s["line"], "text": s["text"]})
            continue
        if cov < ADDED_BELOW:
            added.append({"line": s["line"], "text": s["text"], "traceable": round(cov, 2)})

    total = max(len(orig), 1)
    result["sentences"] = {
        "original": len(orig), "edited": len(edit), "unchanged": unchanged, "light_edits": light,
        "rewritten": rewritten, "removed": len(removed), "added": len(added),
        "percent_changed": round((light + rewritten + len(removed)) / total * 100),
        "percent_substantially_changed": round((rewritten + len(removed)) / total * 100),
    }
    result["removed_sentences"] = removed[:MAX_ITEMS]
    result["dropped_list_items"] = dropped_items[:MAX_ITEMS]
    result["missing_words"] = missing_words[:MAX_ITEMS]
    result["added_sentences"] = added[:MAX_ITEMS]

    def diff(extract):
        before, after = extract(original), extract(edited)
        lost, new = counter_diff(before, after)
        return {"missing": lost, "new": new}

    result["numbers"] = diff(lambda t: Counter(NUMBER_RE.findall(fold(t))))
    result["citations"] = diff(citations)
    result["equations"] = diff(lambda t: Counter(re.sub(r"\s+", " ", m.group(0)) for m in EQUATION_RE.finditer(t)))
    result["figure_refs"] = diff(figure_refs)
    contractions_before = Counter(c.lower().replace("’", "'") for c in CONTRACTION_RE.findall(fold(original)))
    contractions_after = Counter(c.lower().replace("’", "'") for c in CONTRACTION_RE.findall(fold(edited)))
    result["new_contractions"] = sorted((contractions_after - contractions_before).elements())

    scanner = load_scanner()
    if scanner is None:
        result["new_flags"], result["placeholders"] = None, None
    else:
        lang = detect_language(edited)
        before = scanner.scan(original, lang, register=register)
        after = scanner.scan(edited, lang, register=register)
        seen = Counter((m["category"], m["match"].lower()) for m in before["matches"])
        new_flags = []
        for m in after["matches"]:
            key = (m["category"], m["match"].lower())
            if seen[key]:
                seen[key] -= 1
            else:
                new_flags.append(m)
        result["placeholders"] = [m for m in after["matches"] if m["category"] == "placeholder"]
        result["new_flags"] = [m for m in new_flags if m["category"] != "placeholder"][:MAX_ITEMS]

    issues = (len(removed) + len(dropped_items) + len(added) + len(result["new_contractions"])
              + sum(len(result[k]["missing"]) + len(result[k]["new"])
                    for k in ("numbers", "citations", "equations", "figure_refs"))
              + len(result["placeholders"] or []))
    result["issue_count"] = issues
    return result


def shorten(text, limit=110):
    return text if len(text) <= limit else text[: limit - 3] + "..."


def print_report(r, orig_name, edit_name):
    s = r["sentences"]
    print(f"Compare: {orig_name} -> {edit_name}")
    print(f"Language: {r['language']}   Register: {r['register']}")
    print(f"Sentences: {s['original']} original, {s['edited']} edited | unchanged {s['unchanged']}, "
          f"light edits {s['light_edits']}, rewritten {s['rewritten']}, removed {s['removed']}, added {s['added']}")
    print(f"Changed: {s['percent_changed']}% of sentences ({s['percent_substantially_changed']}% substantially)")

    def section(title, items, fmt):
        if items:
            print()
            print(title)
            for item in items:
                print("  " + fmt(item))

    section("REMOVED or reworded beyond recognition (check nothing was lost; report removals in Notes):",
            r["removed_sentences"], lambda x: f"original line {x['line']}: \"{shorten(x['text'])}\"")
    section("DROPPED LIST ITEMS (an item from an 'A, B and C' list is missing):",
            r["dropped_list_items"], lambda x: f"original line {x['line']}: \"{x['item']}\"")
    section("WORDS NOT FOUND ANYWHERE IN THE EDIT (possible meaning change):",
            r["missing_words"], lambda x: f"original line {x['line']}: {', '.join(x['words'])}")
    section("ADDED or heavily reworded (check it is not a new claim):",
            r["added_sentences"], lambda x: f"edited line {x['line']}: \"{shorten(x['text'])}\"")
    for key, title in (("numbers", "NUMBERS"), ("citations", "CITATIONS"),
                       ("equations", "EQUATIONS"), ("figure_refs", "FIGURE / TABLE / SECTION REFERENCES")):
        d = r[key]
        if d["missing"] or d["new"]:
            print()
            print(f"{title} differ:")
            if d["missing"]:
                print(f"  only in original: {', '.join(d['missing'])}")
            if d["new"]:
                print(f"  only in edit:     {', '.join(d['new'])}")
    if r["new_contractions"]:
        print()
        print("NEW CONTRACTIONS (not allowed in academic or formal text unless the original used them):")
        print("  " + ", ".join(f"{w} x{n}" if n > 1 else w for w, n in Counter(r["new_contractions"]).items()))
    section("PLACEHOLDERS in the edited text (move them to Notes):",
            r["placeholders"] or [], lambda x: f"edited line {x['line']}: \"{x['match']}\"")
    section("NEW FLAGGED PHRASES introduced by the edit:",
            r["new_flags"] or [], lambda x: f"[{x['category']}] edited line {x['line']}: \"{x['match']}\" ({x['suggestion']})")
    if r["new_flags"] is None:
        print()
        print("(ai_pattern_scanner.py not found next to this script; skipped phrase and placeholder checks.)")
    print()
    if r["issue_count"]:
        print(f"{r['issue_count']} item(s) to review. Each is a prompt to check, not proof of an error.")
    else:
        print("No content differences found. Still reread changed sentences for meaning.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compare an original and an edited text: removed/added sentences, dropped list items, "
                    "changed numbers and citations, new contractions, placeholders and new AI-style phrases.",
        epilog="examples:\n"
               "  python3 compare_versions.py original.txt edited.txt\n"
               "  python3 compare_versions.py original.txt edited.txt --register academic --json\n"
               "  python3 compare_versions.py original.txt - < edited.txt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("original", help="the original text file ('-' for stdin)")
    parser.add_argument("edited", help="the edited text file ('-' for stdin)")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    parser.add_argument("--register", choices=["academic", "professional", "casual"],
                        help="passed to the pattern scanner; 'academic' also flags contractions")
    parser.add_argument("--strict", action="store_true",
                        help="exit with status 1 if there is anything to review")
    args = parser.parse_args(argv)
    if args.original == "-" and args.edited == "-":
        parser.error("only one of the two texts can come from stdin")

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    original = read_file(args.original, "original")
    edited = read_file(args.edited, "edited")
    result = compare(original, edited, register=args.register)
    result["original_file"], result["edited_file"] = args.original, args.edited

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_report(result, args.original, args.edited)
    if args.strict and result["issue_count"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
