#!/usr/bin/env python3
"""Build a voice profile from a sample of someone's own writing.

The profile describes how the person writes, in numbers you can edit toward:
  * sentence length (average, spread, share of short and long sentences)
  * vocabulary richness (type-token ratio and a length-independent moving
    average), average word length, favorite content words
  * formality signals (contractions, formal vs. casual connectors, passive
    voice estimate; for Arabic, MSA vs. dialect markers)
  * person and stance (first-person singular/plural, second person)
  * punctuation habits per 100 words
  * common sentence openers and repeated phrases

See references/voice_profile_guide.md for how to read and apply the output.

The more text the better. Under ~300 words the numbers get noisy; 800+ words
across two or three pieces gives a stable picture.

Usage:
    python3 voice_profile_extractor.py my_old_essay.txt
    python3 voice_profile_extractor.py sample.txt --json
    cat a.txt b.txt | python3 voice_profile_extractor.py --top 15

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
CHAR_FOLD = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "’": "'", "‘": "'"}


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


def normalize_word(word):
    word = DIACRITIC_RE.sub("", word)
    return "".join(CHAR_FOLD.get(ch, ch) for ch in word).lower()


def words_in(text):
    return [normalize_word(w) for w in WORD_RE.findall(DIACRITIC_RE.sub("", text))]


def iter_blocks(text):
    """Yield (paragraph_index, [(line_no, line), ...]); see sentence_variety_analyzer.py."""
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
    match = re.search(r"(\S+)$", before)
    if not match:
        return False
    token = match.group(1).lstrip("([\"'“")
    if token.lower() in ABBREVIATIONS or re.fullmatch(r"[A-Z]", token):
        return True
    return bool(re.fullmatch(r"(?:[A-Za-z]\.)+[A-Za-z]", token))


def split_sentences(text):
    """Split text into sentences: [{'text', 'line', 'paragraph'}, ...]."""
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
            stripped = joined[start:end].strip()
            if stripped and words_in(stripped):
                line = line_numbers[bisect.bisect_right(starts, start) - 1]
                sentences.append({"text": stripped, "line": line, "paragraph": paragraph})

        position = 0
        for m in TERMINATOR_RE.finditer(joined):
            if m.group().rstrip("\"'”’)]»") == "." and is_abbreviation(joined[position:m.start()]):
                continue
            add(position, m.end())
            position = m.end()
        add(position, len(joined))
    return sentences


# ---------------------------------------------------------------------------
# Word lists
# ---------------------------------------------------------------------------

EN_STOPWORDS = set("""
a an the and or but if then so of to in on at by for with from as is are was were be been being
it its this that these those there here i me my we us our you your he him his she her they them
their not no do does did have has had can could will would should may might must about into over
than too very just also more most such only own same other some any each few all both what which
who whom whose when where why how up down out off again further once s t don isn aren wasn
""".split())

AR_STOPWORDS = {normalize_word(w) for w in """
في من على إلى عن مع أن إن كان كانت هذا هذه ذلك تلك التي الذي الذين ما لا لم لن قد كل بين
عند بعد قبل حتى أو ثم كما هو هي هم نحن أنا أنت هناك هنا وقد وهو وهي وفي ومن به بها فيه فيها
منه منها عليه عليها له لها لهم إذا لكن غير أي وكان وهذا وأن أنه أنها إنه إنها التى ولا
""".split()}

EN_CONTRACTION_RE = re.compile(r"\b\w+(?:n't|'re|'ve|'ll|'d|'m)\b|\b(?:it|that|there|what|he|she|who|here|let)'s\b",
                               re.IGNORECASE)
EN_FIRST_SINGULAR = {"i", "me", "my", "mine", "myself", "i'm", "i've", "i'd", "i'll"}
EN_FIRST_PLURAL = {"we", "us", "our", "ours", "ourselves", "we're", "we've", "we'd", "we'll"}
EN_SECOND = {"you", "your", "yours", "yourself", "yourselves", "you're", "you've", "you'd", "you'll"}
EN_FORMAL = {"moreover", "furthermore", "thus", "hence", "therefore", "consequently", "whereas",
             "nevertheless", "nonetheless", "accordingly", "notwithstanding", "wherein", "thereby"}
EN_CASUAL = {"so", "really", "pretty", "stuff", "things", "okay", "ok", "gonna", "wanna", "kinda",
             "basically", "actually", "totally", "honestly", "anyway", "yeah", "lot", "guess"}
EN_HEDGES = {"perhaps", "maybe", "possibly", "likely", "seems", "suggests", "arguably", "might",
             "somewhat", "probably", "apparently"}
EN_PASSIVE_RE = re.compile(r"\b(?:is|are|was|were|be|been|being)\s+(?:\w+ly\s+)?\w+(?:ed|en)\b", re.IGNORECASE)

AR_FIRST_SINGULAR = {normalize_word(w) for w in "أنا لي لدي عندي رأيي أرى أعتقد أظن نفسي بي إني إنني أنني".split()}
AR_FIRST_PLURAL = {normalize_word(w) for w in "نحن لنا لدينا عندنا نرى نعتقد نحاول بنا إننا أننا وجدنا قمنا".split()}
# Past-tense verbs with the attached "we" suffix (جمعنا، قابلنا) are counted as
# first-person plural. Words that merely end in "نا" are excluded.
AR_NA_EXCLUDE = {normalize_word(w) for w in "هنا ههنا أحيانا زمنا أمنا لدنا ثمنا سنا معنا".split()}


def is_ar_first_plural_verb(word):
    return (len(word) >= 4 and word.endswith("نا") and not word.endswith("انا")
            and word not in AR_NA_EXCLUDE and ARABIC_CHAR_RE.search(word) is not None)


AR_SECOND = {normalize_word(w) for w in "أنت أنتم أنتِ لك لكم عندك عندكم".split()}
AR_MSA_MARKERS = {normalize_word(w) for w in
                  "إذ حيث لذا بيد إنما لعل ريثما كي لكي إثر وفق نحو ضمن سوى ثمة كذلك أيضا".split()}
AR_DIALECT_MARKERS = {normalize_word(w) for w in """
شو ليش هيك كتير مش مو بدي بدك هلق هلأ عشان علشان اللي زي كمان منيح ايش وين ازاي عايز دلوقتي
بس يعني لأنو انو إنو هاد هاي هدول شلون ماكو اكو زين وايد حيل مرة بكرا امبارح لسا لسه
""".split()}
AR_HEDGES = {normalize_word(w) for w in "ربما قد لعل يبدو يحتمل محتمل غالبا أحيانا نسبيا".split()}

PUNCTUATION = {
    "commas": r"[,،]",
    "semicolons": r"[;؛]",
    "colons": r":",
    "em_dashes": r"—|\s–\s|\s--\s",
    "parentheses": r"\(",
    "question_marks": r"[?؟]",
    "exclamation_marks": r"!",
    "ellipses": r"…|\.\.\.",
    "quotes": r"[\"“«]",
}

# Window for the moving-average type-token ratio. Plain TTR falls as a text
# gets longer, so the moving average is the fairer number to compare samples.
MATTR_WINDOW = 100
MIN_RELIABLE_WORDS = 300


def per_100(count, total):
    return round(count / max(total, 1) * 100, 2)


def mattr(tokens, window=MATTR_WINDOW):
    if len(tokens) < window:
        return round(len(set(tokens)) / max(len(tokens), 1), 3)
    counts = Counter(tokens[:window])
    total = len(counts)
    ratios = [total / window]
    for i in range(window, len(tokens)):
        out_word, in_word = tokens[i - window], tokens[i]
        counts[out_word] -= 1
        if counts[out_word] == 0:
            del counts[out_word]
        counts[in_word] += 1
        ratios.append(len(counts) / window)
    return round(statistics.mean(ratios), 3)


def strip_ar_prefix(word):
    """Drop attached و / ف / ب / ل / ال so content words group together."""
    word = re.sub(r"^(?:و|ف)(?=\w{3,})", "", word)
    word = re.sub(r"^(?:ب|ل|ك)?ال(?=\w{2,})", "", word)
    return word


def content_words(tokens, language):
    out = []
    for w in tokens:
        if w.isdigit() or len(w) < 3 or "'" in w:
            continue
        if language != "en" and ARABIC_CHAR_RE.search(w):
            if w in AR_STOPWORDS:
                continue
            w = strip_ar_prefix(w)
            if w in AR_STOPWORDS or len(w) < 3:
                continue
        elif w in EN_STOPWORDS:
            continue
        out.append(w)
    return out


def ngrams(sentences, n, language, top):
    stop = EN_STOPWORDS | AR_STOPWORDS
    counts = Counter()
    for s in sentences:
        tokens = words_in(s["text"])
        for i in range(len(tokens) - n + 1):
            gram = tokens[i:i + n]
            if all(t in stop for t in gram) or any(t.isdigit() for t in gram):
                continue
            counts[" ".join(gram)] += 1
    return [{"phrase": g, "count": c} for g, c in counts.most_common(top) if c >= 2]


def describe_length(avg):
    if avg < 12:
        return "short"
    if avg < 20:
        return "medium"
    if avg < 28:
        return "long"
    return "very long"


def extract(text, language, top=10):
    sentences = split_sentences(text)
    tokens = words_in(text)
    total = len(tokens)
    profile = {"language": language, "word_count": total, "sentence_count": len(sentences)}
    if not sentences or not total:
        profile["error"] = "not enough text to build a profile"
        return profile

    lengths = [len(words_in(s["text"])) for s in sentences]
    avg = statistics.mean(lengths)
    stdev = statistics.pstdev(lengths)
    paragraphs = Counter(s["paragraph"] for s in sentences)

    arabic = language == "ar"
    first_sing = EN_FIRST_SINGULAR | (AR_FIRST_SINGULAR if language != "en" else set())
    first_plur = EN_FIRST_PLURAL | (AR_FIRST_PLURAL if language != "en" else set())
    second = EN_SECOND | (AR_SECOND if language != "en" else set())
    hedges = EN_HEDGES | (AR_HEDGES if language != "en" else set())

    content = content_words(tokens, language)
    openers = Counter()
    for s in sentences:
        first = words_in(s["text"])[:1]
        if first:
            openers[first[0]] += 1

    formality = {
        "contractions_per_100_words": per_100(len(EN_CONTRACTION_RE.findall(text.replace("’", "'"))), total),
        "formal_connectors_per_100_words": per_100(sum(1 for t in tokens if t in EN_FORMAL), total),
        "casual_markers_per_100_words": per_100(sum(1 for t in tokens if t in EN_CASUAL), total),
        "passive_per_100_sentences": per_100(len(EN_PASSIVE_RE.findall(text)), len(sentences)),
    }
    if language != "en":
        msa = sum(1 for t in tokens if t in AR_MSA_MARKERS)
        dialect = sum(1 for t in tokens if t in AR_DIALECT_MARKERS)
        formality["ar_msa_markers_per_100_words"] = per_100(msa, total)
        formality["ar_dialect_markers_per_100_words"] = per_100(dialect, total)
        formality["ar_register"] = ("dialect-leaning" if dialect > msa else
                                    "mixed" if dialect and dialect * 3 >= msa else "MSA")
        formality["ar_tamma_constructions_per_100_sentences"] = per_100(
            len(re.findall(r"(?<!\w)و?تم(?!\w)", DIACRITIC_RE.sub("", text))), len(sentences))
    if arabic:
        # English-only signals are meaningless for Arabic text.
        for key in ("contractions_per_100_words", "formal_connectors_per_100_words",
                    "casual_markers_per_100_words", "passive_per_100_sentences"):
            formality.pop(key)

    profile.update({
        "reliability": "low (sample under 300 words)" if total < MIN_RELIABLE_WORDS else "ok",
        "sentences": {
            "average_length": round(avg, 1),
            "median_length": statistics.median(lengths),
            "stdev": round(stdev, 1),
            "shortest": min(lengths),
            "longest": max(lengths),
            "short_share": round(sum(1 for n in lengths if n <= 8) / len(lengths), 2),
            "long_share": round(sum(1 for n in lengths if n >= 25) / len(lengths), 2),
            "style": describe_length(avg),
        },
        "paragraphs": {
            "count": len(paragraphs),
            "average_sentences": round(statistics.mean(paragraphs.values()), 1),
        },
        "vocabulary": {
            "unique_words": len(set(tokens)),
            "type_token_ratio": round(len(set(tokens)) / total, 3),
            "moving_average_ttr": mattr(tokens),
            "average_word_length": round(statistics.mean(len(t) for t in tokens), 1),
            "favorite_words": [{"word": w, "count": c} for w, c in Counter(content).most_common(top) if c >= 2],
        },
        "person": {
            "first_person_singular_per_100_words": per_100(sum(1 for t in tokens if t in first_sing), total),
            "first_person_plural_per_100_words": per_100(
                sum(1 for t in tokens if t in first_plur or (language != "en" and is_ar_first_plural_verb(t))), total),
            "second_person_per_100_words": per_100(sum(1 for t in tokens if t in second), total),
        },
        "hedging_per_100_words": per_100(sum(1 for t in tokens if t in hedges), total),
        "formality": formality,
        "punctuation_per_100_words": {
            name: per_100(len(re.findall(rx, text)), total) for name, rx in PUNCTUATION.items()
        },
        "common_openers": [{"word": w, "count": c} for w, c in openers.most_common(top) if c >= 2],
        "common_phrases": ngrams(sentences, 2, language, top) + ngrams(sentences, 3, language, top // 2),
    })
    profile["summary"] = summarize(profile)
    return profile


def summarize(p):
    """Plain-language notes an editor can act on."""
    notes = []
    s = p["sentences"]
    notes.append(f"Sentences are {s['style']} on average ({s['average_length']} words), "
                 f"ranging {s['shortest']}-{s['longest']}; {int(s['short_share'] * 100)}% are 8 words or fewer.")
    person = p["person"]
    if person["first_person_singular_per_100_words"] >= 1:
        notes.append("Writes in the first person (I / أنا) comfortably. Keep it.")
    elif person["first_person_plural_per_100_words"] >= 1:
        notes.append("Prefers 'we' (or نحن) over 'I'.")
    elif p["language"] == "ar":
        notes.append("Few first-person markers found. Arabic attaches pronouns to verbs (كتبتُ), which "
                     "the script only partly detects, so check the sample before adding or removing 'I'.")
    else:
        notes.append("Rarely uses the first person. Don't add 'I think' phrasing.")
    if person["second_person_per_100_words"] >= 1:
        notes.append("Addresses the reader directly as 'you'.")
    f = p["formality"]
    if "contractions_per_100_words" in f:
        if f["contractions_per_100_words"] >= 1:
            notes.append("Uses contractions (don't, it's): a relaxed register. Don't expand them.")
        elif p["language"] == "en":
            notes.append("Avoids contractions: a formal register. Don't introduce them.")
        if f["formal_connectors_per_100_words"] >= 0.5:
            notes.append("Leans on formal connectors (thus, therefore, moreover).")
        if f["casual_markers_per_100_words"] >= 1:
            notes.append("Uses casual words (really, pretty, stuff) that are part of the voice.")
    if "ar_register" in f:
        notes.append(f"Arabic register: {f['ar_register']}.")
    punct = p["punctuation_per_100_words"]
    if punct["em_dashes"] >= 0.5:
        notes.append("Uses em dashes often; this is a real habit, so a few can stay.")
    elif punct["em_dashes"] == 0:
        notes.append("Never uses em dashes. Don't add any.")
    if punct["semicolons"] >= 0.3:
        notes.append("Uses semicolons.")
    if punct["parentheses"] >= 0.5:
        notes.append("Uses parenthetical asides.")
    if punct["question_marks"] >= 0.5:
        notes.append("Asks questions in the text.")
    if punct["exclamation_marks"] >= 0.3:
        notes.append("Uses exclamation marks.")
    if p["hedging_per_100_words"] >= 1.5:
        notes.append("Hedges a lot (maybe, perhaps, ربما). Keep some of the caution; cut the stacked ones.")
    if p["reliability"] != "ok":
        notes.append("Sample is short, so treat these numbers as rough.")
    return notes


def print_report(p, source):
    print(f"Voice profile: {source}")
    if p.get("error"):
        print(f"  {p['error']}")
        return
    print(f"Language: {p['language']}   Words: {p['word_count']}   Sentences: {p['sentence_count']}   "
          f"Reliability: {p['reliability']}")
    print()
    s = p["sentences"]
    print("Sentences")
    print(f"  average {s['average_length']} words (median {s['median_length']}, stdev {s['stdev']}), "
          f"range {s['shortest']}-{s['longest']}")
    print(f"  short (<=8): {int(s['short_share'] * 100)}%   long (25+): {int(s['long_share'] * 100)}%   "
          f"style: {s['style']}")
    print(f"  paragraphs: {p['paragraphs']['count']}, about {p['paragraphs']['average_sentences']} sentences each")
    print()
    v = p["vocabulary"]
    print("Vocabulary")
    print(f"  unique words {v['unique_words']}   type-token ratio {v['type_token_ratio']}   "
          f"moving-average TTR {v['moving_average_ttr']}   avg word length {v['average_word_length']}")
    if v["favorite_words"]:
        print("  favorite words: " + ", ".join(f"{x['word']} ({x['count']})" for x in v["favorite_words"]))
    print()
    print("Person and stance (per 100 words)")
    for key, value in p["person"].items():
        print(f"  {key.replace('_per_100_words', '').replace('_', ' '):<26} {value}")
    print(f"  {'hedging':<26} {p['hedging_per_100_words']}")
    print()
    print("Formality")
    for key, value in p["formality"].items():
        print(f"  {key.replace('_', ' '):<44} {value}")
    print()
    print("Punctuation (per 100 words)")
    for key, value in p["punctuation_per_100_words"].items():
        print(f"  {key.replace('_', ' '):<18} {value}")
    if p["common_openers"]:
        print()
        print("Common sentence openers: " + ", ".join(f"{x['word']} ({x['count']})" for x in p["common_openers"]))
    if p["common_phrases"]:
        print("Repeated phrases: " + ", ".join(f"{x['phrase']} ({x['count']})" for x in p["common_phrases"]))
    print()
    print("In plain words:")
    for note in p["summary"]:
        print(f"  - {note}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Extract a voice profile (sentence length, vocabulary, formality, punctuation, "
                    "openers) from a writing sample in English or Arabic.",
        epilog="examples:\n"
               "  python3 voice_profile_extractor.py my_essay.txt\n"
               "  python3 voice_profile_extractor.py my_essay.txt --json > profile.json\n"
               "  cat essay1.txt essay2.txt | python3 voice_profile_extractor.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", nargs="?", help="writing sample (omit or use '-' for stdin)")
    parser.add_argument("--json", action="store_true", help="print the profile as JSON")
    parser.add_argument("--lang", choices=["auto", "en", "ar"], default="auto",
                        help="language of the sample (default: detect automatically)")
    parser.add_argument("--top", type=int, default=10, metavar="N",
                        help="how many favorite words, openers and phrases to list (default: 10)")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    text = read_input(args.file)
    language = detect_language(text) if args.lang == "auto" else args.lang
    profile = extract(text, language, top=max(1, args.top))

    if args.json:
        profile["source"] = args.file or "stdin"
        print(json.dumps(profile, ensure_ascii=False, indent=2))
    else:
        print_report(profile, args.file or "stdin")


if __name__ == "__main__":
    main()
