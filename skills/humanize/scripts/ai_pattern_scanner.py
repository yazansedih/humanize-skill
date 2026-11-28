#!/usr/bin/env python3
"""Scan a draft for generic, AI-sounding writing patterns.

The scanner looks for:
  * overused words ("delve", "crucial", "leverage", ...)
  * stock phrases and formula sentences ("In today's fast-paced world",
    "It's not just X, it's Y", "In conclusion", ...)
  * stacked hedging ("may potentially", "it could be argued that", ...)
  * heavy or repeated sentence-opening transitions ("Moreover", "Furthermore",
    "بالإضافة إلى ذلك", "علاوة على ذلك", ...)
  * too many em dashes
  * lists of three used over and over

Every match is printed with its line number and a suggested fix. English and
Arabic are both supported; Arabic matching ignores diacritics and treats the
alef forms (أ إ آ ا) as the same letter.

A match is a prompt to look again, not a verdict. Real writers use these words
too. Keep a flagged word when it is the precise one.

Usage:
    python3 ai_pattern_scanner.py draft.txt
    python3 ai_pattern_scanner.py draft.txt --json
    cat draft.txt | python3 ai_pattern_scanner.py

Standard library only. Python 3.8+.
"""

import argparse
import json
import re
import sys
from collections import Counter

# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

ARABIC_CHAR_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")
LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
# Harakat, Quranic marks, superscript alef and tatweel.
DIACRITIC_RE = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
WORD_RE = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|\d+(?:[.,]\d+)*")

# Letters folded together before matching so spelling variants still match.
CHAR_FOLD = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ة": "ه",
    "’": "'", "‘": "'",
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


def fold(text, lower=True):
    """Strip diacritics and fold letter variants (and lowercase, unless lower=False).

    Regex sources are folded with lower=False so escapes like \\S keep their case.
    """
    text = DIACRITIC_RE.sub("", text)
    text = "".join(CHAR_FOLD.get(ch, ch) for ch in text)
    return text.lower() if lower else text


def fold_with_map(line):
    """Fold a line like fold(), and keep a map from folded index to original index."""
    chars, index = [], []
    for i, ch in enumerate(line):
        if DIACRITIC_RE.match(ch):
            continue
        ch = CHAR_FOLD.get(ch, ch)
        lower = ch.lower()
        chars.append(lower if len(lower) == 1 else ch)
        index.append(i)
    return "".join(chars), index


def count_words(text):
    return len(WORD_RE.findall(DIACRITIC_RE.sub("", text)))


# ---------------------------------------------------------------------------
# Pattern catalog: (regex, suggestion). See references/ai_writing_patterns.md.
# ---------------------------------------------------------------------------

EN_WORDS = [
    (r"delv(?:e|es|ed|ing)", "look at, examine; or just start with the point"),
    (r"tapestr(?:y|ies)", "drop the metaphor; name the actual parts"),
    (r"crucial(?:ly)?", "important, key; or show why it matters"),
    (r"leverag(?:e|es|ed|ing)", "use, build on"),
    (r"seamless(?:ly)?", "smooth, easy; or say what actually works"),
    (r"robust(?:ly|ness)?", "strong, reliable; say what it holds up against"),
    (r"landscapes?", "field, market, situation; name it"),
    (r"realms?", "field, area"),
    (r"pivotal", "key, central"),
    (r"multifaceted", "complex; name the sides"),
    (r"intricate(?:ly)?|intricacies", "complex, detailed; name the details"),
    (r"testament", "shows, proves"),
    (r"underscor(?:e|es|ed|ing)", "shows, highlights"),
    (r"showcas(?:e|es|ed|ing)", "shows"),
    (r"foster(?:s|ed|ing)?", "encourage, build, support"),
    (r"harness(?:es|ed|ing)?", "use"),
    (r"embark(?:s|ed|ing)?", "start, begin"),
    (r"unleash(?:es|ed|ing)?", "release, enable"),
    (r"cutting-edge", "new, latest; or name the technique"),
    (r"game[- ]chang(?:er|ers|ing)", "say what changed"),
    (r"paradigms?(?: shifts?)?", "model, approach"),
    (r"holistic(?:ally)?", "complete, whole; or say what is included"),
    (r"synerg(?:y|ies|istic)", "working together, combined effect"),
    (r"meticulous(?:ly)?", "careful(ly)"),
    (r"comprehensive(?:ly)?", "full, complete; or say what it covers"),
    (r"vibrant", "lively; or give one concrete detail"),
    (r"bustling", "give one concrete detail instead"),
    (r"nuanced", "subtle; or show the nuance"),
    (r"utiliz(?:e|es|ed|ing|ation)|utilis(?:e|es|ed|ing|ation)", "use"),
    (r"facilitat(?:e|es|ed|ing)", "help, run, make possible"),
    (r"myriad", "many; or give the number"),
    (r"plethora", "many, a lot; or give the number"),
    (r"endeavou?rs?", "effort, project, attempt"),
    (r"paramount", "most important"),
    (r"ever-(?:evolving|changing|growing)", "changing; say how fast or since when"),
    (r"groundbreaking", "new, first; say what is new"),
    (r"transformative", "say what changed and by how much"),
    (r"streamlin(?:e|es|ed|ing)", "simplify, speed up"),
    (r"empower(?:s|ed|ing|ment)?", "let, help, enable"),
    (r"resonat(?:e|es|ed|ing)", "connects with, matters to"),
    (r"beacons?", "drop the metaphor"),
    (r"interplay", "interaction, relationship"),
    (r"noteworthy", "notable; or just state the fact"),
    (r"commendable", "good; say what is good about it"),
    (r"bolster(?:s|ed|ing)?", "support, strengthen"),
    (r"garner(?:s|ed|ing)?", "get, earn, attract"),
    (r"spearhead(?:s|ed|ing)?", "led, started"),
]

EN_PHRASES = [
    (r"in today'?s (?:fast-paced|digital|modern|ever-changing|rapidly changing|interconnected|competitive) (?:world|age|era|society|landscape|environment)",
     "generic opening; start with your point or a specific fact"),
    (r"in (?:an|this|the modern|the digital) (?:era|age) (?:of|where|when|in which)",
     "generic opening; start with your point or a specific fact"),
    (r"(?:it'?s|it is|this is|that'?s|this isn'?t|it isn'?t|isn'?t|aren'?t|wasn'?t) not (?:just|only|merely|simply) [^.!?\n]{1,80}?[,;—–-]\s*(?:it'?s|it is|but|this is|they'?re)",
     "'not just X, it's Y' formula; state Y directly"),
    (r"(?:isn'?t|aren'?t|wasn'?t) (?:just|only|merely|simply) (?:about )?[^.!?\n]{1,60}?[,;—–-]\s*(?:it'?s|they'?re|it was|but)",
     "'not just X, it's Y' formula; state Y directly"),
    (r"in conclusion|in summary|to sum up|to summari[sz]e|all in all|in closing",
     "announced ending; finish on your strongest specific point"),
    (r"it(?:'s| is) (?:important|crucial|essential|worth|interesting) (?:to note|noting|mentioning|to mention|to remember|to highlight|to emphasi[sz]e)(?: that)?",
     "throat-clearing; cut it and state the point"),
    (r"it should be (?:noted|mentioned|emphasi[sz]ed) that", "throat-clearing; cut it and state the point"),
    (r"plays? an? (?:crucial|vital|pivotal|key|significant|important|critical|central|major|essential) role",
     "say what it does: 'X drives / limits / causes Y'"),
    (r"(?:is|are|stands as|serves as)? ?an? testament to", "shows, proves"),
    (r"(?:serves|stands) as an?", "is"),
    (r"when it comes to", "for, in, with, about"),
    (r"at its core", "cut it, or say 'basically'"),
    (r"(?:let'?s|we will|we'll|let us) (?:dive|delve) (?:into|deeper|in)|deep dive", "just start"),
    (r"navigat(?:e|es|ed|ing) (?:the )?(?:complexities|challenges|intricacies|landscape|world)",
     "handle, deal with; name the actual problem"),
    (r"i hope this (?:email|message|note|letter) finds you well", "open with the reason you're writing"),
    (r"i hope this helps|feel free to reach out|don'?t hesitate to (?:reach out|contact)",
     "end with a specific next step, or nothing"),
    (r"(?:great|excellent|good) question", "cut it and answer"),
    (r"whether you'?re an? [^,.!?\n]{1,40} or an?", "name your actual reader"),
    (r"(?:the )?(?:key|main) takeaways?", "just state the point"),
    (r"(?:in|within) the (?:realm|world|sphere|landscape) of", "in"),
    (r"(?:only|just) the beginning|the future (?:is|looks) bright|remains to be seen|only time will tell",
     "generic ending; end on something specific"),
    (r"(?:has|have) (?:revolutioni[sz]ed|transformed|reshaped) the way", "say what changed, with a number or example"),
    (r"(?:more|now) than ever(?: before)?", "give the actual comparison, or cut"),
    (r"double-edged sword", "cliche; name the benefit and the cost"),
    (r"last,? but not least", "cut it"),
    (r"a (?:wide|broad|diverse) (?:range|array|variety) of", "many, several; or list them"),
]

EN_HEDGES = [
    (r"(?:may|might|could) (?:potentially|possibly)", "one hedge is enough: 'may'"),
    (r"it (?:could|can|may|might) be argued that", "make the argument, and cite who argues it"),
    (r"it (?:seems|appears) (?:that|as though|as if)", "state it, or say what the evidence shows"),
    (r"to (?:some|a certain|a large) (?:extent|degree)", "say how much"),
    (r"(?:generally|broadly) speaking", "cut it"),
    (r"in many ways", "name the ways"),
    (r"it is (?:possible|likely) that", "'X may...' or give the probability"),
]

EN_TRANSITIONS = [
    "however", "moreover", "furthermore", "additionally", "in addition", "consequently",
    "therefore", "thus", "hence", "overall", "ultimately", "notably", "importantly",
    "indeed", "nevertheless", "nonetheless", "similarly", "likewise", "conversely",
    "subsequently", "accordingly", "essentially", "firstly", "secondly", "thirdly", "lastly",
]
# Openers that almost always read as padding. Flagged even when used once.
EN_HEAVY_TRANSITIONS = {"moreover", "furthermore", "additionally", "in addition", "firstly", "lastly"}

AR_PHRASES = [
    (r"بالإضافة إلى ذلك|إضافة إلى ذلك|علاوة على ذلك|فضلا عن ذلك",
     "رابط مكرر؛ صِل الفكرتين بـ«و» أو «كما»، أو احذفه إن كان المعنى واضحًا"),
    (r"من الجدير بالذكر(?: أن)?|تجدر الإشارة(?: إلى)?(?: أن)?|ومما يجدر ذكره",
     "حشو؛ احذف العبارة وقل المعلومة مباشرة"),
    (r"مما لا شك فيه|لا شك أن|لا شك في أن|لا يخفى على أحد|بدون أدنى شك|كما هو معلوم|كما نعلم جميعا",
     "تأكيد فارغ؛ إن كان الأمر بديهيًا فلا داعي له، وإلا فادعمه بدليل"),
    (r"في عالمنا (?:اليوم|المعاصر|الحالي)|في عصرنا (?:الحالي|الحاضر|هذا)|في العصر الحديث|في ظل التطورات (?:المتسارعة|التكنولوجية|الراهنة)|في ظل التطور (?:المتسارع|التكنولوجي)",
     "افتتاحية عامة؛ ابدأ بالفكرة نفسها أو بمعلومة محددة"),
    (r"[يت]لعب\w*(?: \w+){0,2} (?:دور|أدوار)\w*",
     "تعبير مترجم (plays a role)؛ قل ماذا يفعل: «يؤثر في»، «يحدد»، «يسهم في»"),
    (r"في الختام|وفي الختام|ختاما|خلاصة القول|وفي النهاية|وختاما",
     "خاتمة معلنة؛ اختم بأقوى فكرة عندك دون إعلان"),
    (r"حجر الزاوية|حجر الأساس", "استعارة مستهلكة؛ قل «الأساس» أو اشرح لماذا هو أساسي"),
    (r"بشكل (?:كبير|فعال|ملحوظ|ملفت|جذري)|على نحو (?:كبير|فعال|ملحوظ)",
     "حدّد المقدار (كم؟ بأي نسبة؟) أو استخدم فعلًا أدق"),
    (r"في هذا السياق|في هذا الصدد|وفي هذا الإطار|في هذا الشأن",
     "رابط حشو غالبًا؛ احذفه إن كان السياق واضحًا"),
    (r"ومن هنا (?:تأتي|تبرز|نرى|يتضح)", "صيغة جاهزة؛ اربط النتيجة بسببها مباشرة"),
    (r"(?:ليس|ليست|لم يعد|لم تعد) (?:مجرد|فقط)[^.!؟\n]{1,80}?بل",
     "صيغة «ليس مجرد X، بل Y»؛ قل Y مباشرة"),
    (r"أصبح(?:ت)? ضرورة (?:ملحة|حتمية)", "عبارة جاهزة؛ اشرح لماذا هو ضروري"),
    (r"(?:قام|قامت|قاموا|يقوم|تقوم|يقومون|نقوم) ب\w+",
     "تركيب مترجم؛ استخدم الفعل مباشرة: «قام بتحليل» ← «حلّل»"),
    (r"إن دل على شيء فإنما يدل", "عبارة مستهلكة؛ قل «يدل على»"),
]

AR_STYLE = [
    (r"تم \w+",
     "«تم + مصدر» ثقيل إذا تكرر؛ جرّب المبني للمجهول «حُلّلت البيانات» أو الفاعل «حلّلنا البيانات»"),
    (r"يعتبر|تعتبر|يعتبرون",
     "«يُعدّ» أدق في الفصحى بمعنى is considered؛ أو احذف الفعل"),
]

AR_TRANSITIONS = [
    "بالإضافة إلى ذلك", "إضافة إلى ذلك", "علاوة على ذلك", "فضلا عن ذلك", "ومن ثم", "وبالتالي",
    "لذلك", "كما أن", "من ناحية أخرى", "في المقابل", "أخيرا", "أولا", "ثانيا", "ثالثا",
    "ختاما", "وأيضا", "ومن هنا", "وعليه", "لذا", "وعلى الرغم من ذلك",
]

AR_HEAVY_TRANSITIONS = {"بالإضافة إلى ذلك", "إضافة إلى ذلك", "علاوة على ذلك", "فضلا عن ذلك"}

EM_DASH_RE = re.compile(r"—|\s–\s|\s--\s")
# "A, B, and C" where each item is one or two words.
EN_TRIPLET_RE = re.compile(
    r"(?<![\w'-])[\w'-]+(?: [\w'-]+)?, [\w'-]+(?: [\w'-]+)?,? (?:and|or) [\w'-]+", re.IGNORECASE)
AR_TRIPLET_RE = re.compile(r"\w+(?: \w+)?، \w+(?: \w+)?،? و\w+")
FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
TABLE_RE = re.compile(r"^\s*\|")

# Above this many em dashes per 100 words, every line with one is flagged.
# Roughly one dash every couple of paragraphs reads as a deliberate choice;
# more than that starts to read as a tic.
EM_DASH_PER_100_WORDS = 0.5
# Lists of three are flagged when a paragraph has two or more of them, or the
# whole text averages more than one per this many words. Instructions and
# methods sections enumerate a lot, so a single list is never flagged.
TRIPLET_WORDS_PER_LIST = 100
# Share of sentences opened by a transition before it is called out.
TRANSITION_SHARE_LIMIT = 0.25


def compile_patterns(entries, category, arabic=False):
    compiled = []
    for raw, suggestion in entries:
        body = fold(raw, lower=False)
        if arabic:
            # Allow the attached conjunctions و / ف in front of a phrase.
            regex = r"(?<!\w)[وف]?(?:" + body + r")(?!\w)"
        else:
            regex = r"(?<![\w-])(?:" + body + r")(?![\w-])"
        compiled.append((re.compile(regex, re.IGNORECASE), category, suggestion))
    return compiled


def build_patterns(language):
    """Pattern list for a language: 'en', 'ar', or 'both'."""
    patterns = []
    if language in ("en", "both"):
        patterns += compile_patterns(EN_WORDS, "word")
        patterns += compile_patterns(EN_PHRASES, "phrase")
        patterns += compile_patterns(EN_HEDGES, "hedging")
    if language in ("ar", "both"):
        patterns += compile_patterns(AR_PHRASES, "phrase", arabic=True)
        patterns += compile_patterns(AR_STYLE, "style", arabic=True)
    return patterns


def transition_regex(transitions):
    alternatives = "|".join(sorted((re.escape(fold(t)) for t in transitions), key=len, reverse=True))
    # Start of line (optionally after a list marker) or after sentence-ending punctuation.
    return re.compile(
        r"(?:^\s*(?:[-*+•]\s+|\d+[.)]\s+)?|[.!?؟][\"'”’)\]»]?\s+)"
        r"[وف]?(" + alternatives + r")(?=[\s,،:])",
        re.IGNORECASE,
    )


def span_to_original(line, index, start, end):
    """Map a folded span back to the original line, keeping trailing diacritics."""
    orig_start, orig_end = index[start], index[end - 1] + 1
    while orig_end < len(line) and DIACRITIC_RE.match(line[orig_end]):
        orig_end += 1
    return orig_start, orig_end


def scan(text, language, patterns_for="both"):
    """Scan text and return a result dict (see --json output for the shape).

    `language` is only reported. `patterns_for` picks the pattern sets: 'both'
    (default; English and Arabic lists never match each other, so running both
    catches English terms inside Arabic text and vice versa), 'en' or 'ar'.
    """
    lines = text.splitlines()
    patterns = build_patterns(patterns_for)
    matches = []
    notes = []

    transitions = []
    heavy = set()
    if patterns_for in ("en", "both"):
        transitions += EN_TRANSITIONS
        heavy |= {fold(t) for t in EN_HEAVY_TRANSITIONS}
    if patterns_for in ("ar", "both"):
        transitions += AR_TRANSITIONS
        heavy |= {fold(t) for t in AR_HEAVY_TRANSITIONS}
    trans_re = transition_regex(transitions)
    transition_hits = []  # (line_no, col, original, folded)

    em_dash_lines = []
    triplets = []
    taken_by_line = {}
    paragraph, in_code = 0, False

    for line_no, line in enumerate(lines, 1):
        if FENCE_RE.match(line):
            in_code = not in_code
            continue
        if in_code or TABLE_RE.match(line):
            continue  # code samples and tables are not prose
        if not line.strip():
            paragraph += 1
            continue
        folded, index = fold_with_map(line)
        taken = taken_by_line.setdefault(line_no, [])  # spans already reported, to avoid double reports

        for regex, category, suggestion in patterns:
            for m in regex.finditer(folded):
                start, end = span_to_original(line, index, m.start(), m.end())
                if any(start < t_end and end > t_start for t_start, t_end in taken):
                    continue
                taken.append((start, end))
                matches.append({
                    "line": line_no, "column": start + 1, "category": category,
                    "match": line[start:end].strip(), "suggestion": suggestion,
                })

        for m in trans_re.finditer(folded):
            start, end = span_to_original(line, index, m.start(1), m.end(1))
            already = any(start < t_end and end > t_start for t_start, t_end in taken)
            transition_hits.append((line_no, start + 1, line[start:end], m.group(1).lower(), already))

        dashes = len(EM_DASH_RE.findall(line))
        if dashes:
            em_dash_lines.append((line_no, dashes))

        triplet_re = AR_TRIPLET_RE if ARABIC_CHAR_RE.search(line) else EN_TRIPLET_RE
        for m in triplet_re.finditer(DIACRITIC_RE.sub("", line)):
            triplets.append((line_no, paragraph, m.group()))

    words = count_words(text)
    sentence_count = max(1, len(re.findall(r"[.!?؟]+(?=[\s\"'”’)\]»]|$)", text)))

    # Transitions: always flag the heavy ones; flag repeats and overall overuse.
    counts = Counter(hit[3] for hit in transition_hits)
    for line_no, col, original, folded, already in transition_hits:
        if already:
            continue  # the phrase catalog already reported this span
        if folded in heavy:
            suggestion = "padding transition; cut it or join the sentences"
        elif counts[folded] >= 2:
            suggestion = f"opens {counts[folded]} sentences; vary it or cut some"
        else:
            continue
        if folded in heavy and counts[folded] >= 2:
            suggestion += f" (used {counts[folded]} times)"
        matches.append({"line": line_no, "column": col, "category": "transition",
                        "match": original, "suggestion": suggestion})
    for folded, n in counts.most_common():
        if n >= 2:
            first = next(hit[2] for hit in transition_hits if hit[3] == folded)
            notes.append(f'"{first}" opens {n} sentences.')
    share = len(transition_hits) / sentence_count
    if transition_hits and share > TRANSITION_SHARE_LIMIT and len(transition_hits) >= 3:
        notes.append(f"{len(transition_hits)} of ~{sentence_count} sentences open with a transition "
                     f"({share:.0%}). Most sentences can connect without one.")

    # Em dashes: flag when the text uses them heavily, or two land on one line.
    total_dashes = sum(n for _, n in em_dash_lines)
    density = total_dashes / max(words, 1) * 100
    for line_no, n in em_dash_lines:
        if density > EM_DASH_PER_100_WORDS or n >= 2:
            matches.append({"line": line_no, "column": None, "category": "em-dash",
                            "match": f"{n} em dash{'es' if n > 1 else ''}",
                            "suggestion": "use a comma, period, colon or parentheses for most of these"})
    if total_dashes and density > EM_DASH_PER_100_WORDS:
        notes.append(f"{total_dashes} em dashes in {words} words ({density:.1f} per 100 words). "
                     "Keep one or two where the break really matters.")

    # Lists of three: one is fine; a habit is not.
    per_paragraph = Counter(p for _, p, _ in triplets)
    dense = len(triplets) >= 3 and len(triplets) * TRIPLET_WORDS_PER_LIST > words
    flagged = [t for t in triplets if dense or per_paragraph[t[1]] >= 2]
    for line_no, _, text_match in flagged:
        matches.append({"line": line_no, "column": None, "category": "list-of-three",
                        "match": text_match.strip(),
                        "suggestion": "keep three items only if there really are three; often one or two is stronger"})
    if flagged:
        notes.append(f"{len(triplets)} lists of three in {words} words. Vary the count, "
                     "or make some of them a single concrete example.")

    matches.sort(key=lambda m: (m["line"], m["column"] or 0))
    summary = dict(Counter(m["category"] for m in matches).most_common())
    return {
        "language": language,
        "word_count": words,
        "match_count": len(matches),
        "matches_per_100_words": round(len(matches) / max(words, 1) * 100, 2),
        "summary": summary,
        "matches": matches,
        "notes": notes,
    }


def print_report(result, source):
    print(f"AI pattern scan: {source}")
    print(f"Language: {result['language']}   Words: {result['word_count']}   "
          f"Matches: {result['match_count']} ({result['matches_per_100_words']} per 100 words)")
    print()
    if not result["matches"]:
        print("No common AI-style patterns found. Still read the text aloud; the scanner")
        print("only knows a fixed list.")
        return
    for m in result["matches"]:
        where = f"line {m['line']}" + (f", col {m['column']}" if m["column"] else "")
        print(f"[{m['category']}] {where}: \"{m['match']}\"")
        print(f"    fix: {m['suggestion']}")
    print()
    print("Summary by category:")
    for category, count in result["summary"].items():
        print(f"  {category:<14} {count}")
    if result["notes"]:
        print()
        print("Notes:")
        for note in result["notes"]:
            print(f"  - {note}")
    print()
    print("Matches are prompts to look again, not errors. Keep a word when it is the precise one.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Flag generic, AI-sounding words, phrases and habits in English or Arabic text.",
        epilog="examples:\n"
               "  python3 ai_pattern_scanner.py essay.txt\n"
               "  python3 ai_pattern_scanner.py essay.txt --json\n"
               "  pbpaste | python3 ai_pattern_scanner.py --lang en",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", nargs="?", help="text file to scan (omit or use '-' for stdin)")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    parser.add_argument("--lang", choices=["auto", "en", "ar"], default="auto",
                        help="only use this language's patterns (default: detect and check both)")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    text = read_input(args.file)
    language = detect_language(text) if args.lang == "auto" else args.lang
    result = scan(text, language, patterns_for="both" if args.lang == "auto" else args.lang)

    if args.json:
        result["source"] = args.file or "stdin"
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_report(result, args.file or "stdin")


if __name__ == "__main__":
    main()
