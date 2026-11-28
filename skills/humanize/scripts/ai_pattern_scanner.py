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
  * phrases of three or more words repeated across the document
  * leftover placeholders: [Add an example here], TODO, {{name}}, ...
  * with --register academic: contractions (English) and dialect words (Arabic)
  * Arabic: «حيث» chains and sentences opened with «إن» over and over

Every match is printed with its line number and a suggested fix. English and
Arabic are both supported; Arabic matching ignores diacritics and treats the
alef forms (أ إ آ ا) as the same letter.

A match is a prompt to look again, not a verdict. Real writers use these words
too. Keep a flagged word when it is the precise one.

Usage:
    python3 ai_pattern_scanner.py draft.txt
    python3 ai_pattern_scanner.py draft.txt --json
    python3 ai_pattern_scanner.py report.txt --register academic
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

# Phrases that edits tend to introduce while removing other clichés. Swapping
# "plays a crucial role" for "What sets X apart" is not an improvement.
EN_REPLACEMENT_CLICHES = [
    (r"what sets [^.!?\n]{1,50}? apart", "stock phrase; state the difference directly"),
    (r"the (?:catch|kicker|twist) is", "stock pivot; state the limitation directly"),
    (r"tackl(?:e|es|ed|ing) (?:this|that|these|those|it|the (?:problem|issue|challenge|question|task))",
     "addresses, solves, handles; or name the method"),
    (r"an? (?:good|great|natural|perfect|strong|ideal) fit", "say why it suits the task"),
    (r"this is where [^.!?\n]{1,40}? comes? in|here'?s where [^.!?\n]{1,40}? comes? in|enter [A-Z]\w+",
     "stock pivot; introduce the idea directly"),
    (r"here'?s the thing|the (?:key|real|big) (?:insight|takeaway|idea) (?:is|here)",
     "state the idea without announcing it"),
    (r"in a nutshell|simply put|put simply|the bottom line(?: is)?|the upshot(?: is)?",
     "cut it; the next sentence can stand alone"),
    (r"boils? down to", "comes down to, is mainly; or state it"),
    (r"at the heart of", "central to; or cut"),
    (r"sheds? (?:new |some )?light on", "explains, shows, clarifies"),
    (r"paves? the way (?:for|to)", "makes X possible, leads to"),
    (r"strikes? an? (?:balance|chord)", "balances; or say what is traded off"),
    (r"(?:take|taking|takes) a closer look", "look at, examine; or just start"),
    (r"an? (?:significant|major|important|crucial) step (?:forward|towards?)", "say what it achieved"),
]

EN_INTENSIFIERS = [
    (r"incredibly|extremely|exceptionally|remarkably|tremendously|truly",
     "cut the intensifier, or give the measure"),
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
EN_HEAVY_TRANSITIONS = {"moreover", "furthermore", "additionally", "in addition", "firstly", "lastly",
                        "notably", "importantly"}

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

# Connectors counted anywhere in the document (not only at sentence start).
# Reported when they appear more often than the limit next to them.
CONNECTOR_WATCH = [
    ("moreover", 2), ("furthermore", 2), ("additionally", 2), ("in addition", 2),
    ("notably", 2), ("importantly", 2),
    ("بالإضافة إلى ذلك", 2), ("علاوة على ذلك", 2), ("من الجدير بالذكر", 2), ("في الختام", 2),
    ("وبالتالي", 2), ("حيث", 3),
]

# --- Placeholders: editing notes that must never stay inside finished text.
BRACKET_RE = re.compile(r"\[([^\[\]\n]{1,200})\](?![(\[])")
PLACEHOLDER_WORD_RE = re.compile(
    r"(?<!\w)(?:add|insert|include|explain|expand|elaborate|cite|citation|source|sources|"
    r"needed|example|e\.g\.|todo|tbd|placeholder|fill|missing|verify|your|tk|"
    r"أضف|اضف|اذكر|مصدر|مرجع|مثال|اكتب|هنا)(?!\w)", re.IGNORECASE)
NUMERIC_CITATION_RE = re.compile(r"^\s*\d+(?:\s*[-–,]\s*\d+)*\s*$")
YEAR_RE = re.compile(r"(?<!\d)(?:1[5-9]|20)\d{2}[a-z]?(?!\d)")
PLACEHOLDER_PATTERNS = [
    re.compile(r"(?<!\w)(?:TODO|TBD|FIXME|XXX)(?!\w)"),
    re.compile(r"lorem ipsum", re.IGNORECASE),
    re.compile(r"\{\{[^{}\n]+\}\}|<(?:insert|add|your)[^<>\n]*>", re.IGNORECASE),
    re.compile(r"(?<!\w)(?:add|insert|include) (?:one|a|an|another|two|three|some) (?:more )?"
               r"(?:sentence|sentences|example|examples|citation|citations|reference|references|"
               r"source|sources|line|lines|detail|details)(?!\w)", re.IGNORECASE),
    re.compile(r"أضف (?:جملة|جمله|مثالا|مثالًا|مثال|مصدرا|مصدرًا|مرجعا|مرجعًا)"),
]

# --- Register checks (only with --register academic).
EN_CONTRACTION_RE = re.compile(
    r"(?<![\w'])(?:[a-z]+n't|(?:i|you|we|they|he|she|it|that|there|what|who|where|here|how|let)"
    r"(?:'re|'ve|'ll|'d|'m|'s))(?![\w'])", re.IGNORECASE)
CONTRACTION_SPECIAL = {"can't": "cannot", "won't": "will not", "shan't": "shall not",
                       "ain't": "is not", "let's": "let us"}
CONTRACTION_SUFFIXES = [("n't", " not"), ("'re", " are"), ("'ve", " have"), ("'ll", " will"),
                        ("'m", " am"), ("'d", " would / had"), ("'s", " is / has")]
AR_DIALECT = {
    "شو": "ماذا", "هيك": "هكذا", "كتير": "كثيرًا", "مش": "ليس", "مو": "ليس", "بدي": "أريد",
    "بدنا": "نريد", "عشان": "لأن / لكي", "علشان": "لأن / لكي", "اللي": "الذي / التي",
    "كمان": "أيضًا", "ليش": "لماذا", "هلق": "الآن", "هلأ": "الآن", "دلوقتي": "الآن", "زي": "مثل",
    "منيح": "جيد", "وين": "أين", "ازاي": "كيف", "ايش": "ماذا", "بس": "لكن / فقط", "هاد": "هذا",
    "هاي": "هذه", "لسا": "ما زال", "لسه": "ما زال",
}

# --- Arabic overuse.
AR_HAITH_RE = re.compile(r"(?<!\w)[وف]?حيث(?!\w)")
AR_INNA_START_RE = re.compile(r"(?:^|[.!?؟]\s+)[وف]?ان(?:ه|ها|هم)?\s")

# --- Repeated phrases across the document.
EN_FUNCTION_WORDS = set("""
a an the of to in on at by for with from as is are was were be been being it its this that these
those and or but if so than then not no do does did have has had can could will would should may
might must which who whom whose what when where why how into over about such also there their they
them we our i you your he she his her very more most
""".split())
AR_FUNCTION_WORDS = {fold(w) for w in """
في من على إلى عن مع أن إن كان كانت هذا هذه ذلك تلك التي الذي الذين ما لا لم لن قد كل بين عند
بعد قبل حتى أو ثم كما هو هي هم أي غير
""".split()}
CHUNK_SPLIT_RE = re.compile(r"[.!?؟;؛:,،()\[\]\"“”«»—–]+")
REPEAT_MIN_WORDS, REPEAT_MAX_WORDS, REPEAT_LIMIT = 3, 6, 15

EM_DASH_RE = re.compile(r"—|\s–\s|\s--\s")
# "A, B, and C" where each item is one or two words.
EN_TRIPLET_RE = re.compile(
    r"(?<![\w'-])[\w'-]+(?: [\w'-]+)?, [\w'-]+(?: [\w'-]+)?,? (?:and|or) [\w'-]+", re.IGNORECASE)
AR_TRIPLET_RE = re.compile(r"\w+(?: \w+)?، \w+(?: \w+)?،? و\w+")
FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
HEADING_RE = re.compile(r"^\s*#{1,6}\s")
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


def expand_contraction(word):
    low = word.lower()
    if low in CONTRACTION_SPECIAL:
        return CONTRACTION_SPECIAL[low]
    for suffix, replacement in CONTRACTION_SUFFIXES:
        if low.endswith(suffix):
            return low[: -len(suffix)] + replacement
    return low


def is_placeholder_bracket(content):
    """True if [content] looks like an editing note rather than a citation or quote mark."""
    stripped = content.strip()
    if not stripped or stripped in ("x", "X") or set(stripped) <= set(".…"):
        return False  # empty checkbox, ticked checkbox, or quotation ellipsis [...]
    if NUMERIC_CITATION_RE.match(stripped) or stripped.lower() == "sic":
        return False
    if PLACEHOLDER_WORD_RE.search(stripped):
        return True
    if YEAR_RE.search(stripped):
        return False  # author-year citation such as [Smith, 2020]
    return stripped.endswith(("...", "…")) or bool(re.fullmatch(r"[A-Z][A-Z _/-]{2,}", stripped))


def find_repeated_phrases(prose_lines):
    """Find phrases of 3-6 words used two or more times.

    Only "stock phrase" shapes count: after trimming function words from both
    ends, at least two words must remain with a function word between them
    ("plays a key role", "sets the model apart"). Pure noun phrases such as
    "the attention mechanism" are skipped, since repeating a technical term is
    normal. Longer phrases are reported in place of the shorter ones inside them.
    """
    stop = EN_FUNCTION_WORDS | AR_FUNCTION_WORDS
    chunks = []
    for line_no, folded in prose_lines:
        for part in CHUNK_SPLIT_RE.split(folded):
            tokens = WORD_RE.findall(part)
            if len(tokens) >= REPEAT_MIN_WORDS:
                chunks.append((tokens, line_no))

    def is_candidate(gram):
        if any(t[0].isdigit() for t in gram):
            return False
        core = list(gram)
        while core and core[0] in stop:
            core.pop(0)
        while core and core[-1] in stop:
            core.pop()
        # "English and Arabic" is a pair, not a stock phrase: and/or alone don't count.
        return len(core) >= 2 and any(t in stop and t not in ("and", "or", "او") for t in core)

    by_length = {n: {} for n in range(REPEAT_MIN_WORDS, REPEAT_MAX_WORDS + 1)}
    for ci, (tokens, _) in enumerate(chunks):
        for n in by_length:
            for i in range(len(tokens) - n + 1):
                by_length[n].setdefault(tuple(tokens[i:i + n]), []).append((ci, i))

    covered, found = set(), []
    for n in range(REPEAT_MAX_WORDS, REPEAT_MIN_WORDS - 1, -1):
        for gram, places in by_length[n].items():
            if len(places) < 2 or not is_candidate(gram):
                continue
            # Skip windows that overlap a phrase already reported (a longer phrase,
            # or the same phrase shifted by a word), so each repeat is listed once.
            fresh = [p for p in places if not any((p[0], p[1] + k) in covered for k in range(n))]
            if len(fresh) < 2:
                continue
            for ci, i in places:
                covered.update((ci, i + k) for k in range(n))
            found.append({"phrase": " ".join(gram), "count": len(places),
                          "lines": sorted({chunks[ci][1] for ci, _ in places})})
    found.sort(key=lambda f: (-f["count"], -len(f["phrase"])))
    return found[:REPEAT_LIMIT]


def build_patterns(language):
    """Pattern list for a language: 'en', 'ar', or 'both'."""
    patterns = []
    if language in ("en", "both"):
        patterns += compile_patterns(EN_WORDS, "word")
        patterns += compile_patterns(EN_PHRASES, "phrase")
        patterns += compile_patterns(EN_REPLACEMENT_CLICHES, "phrase")
        patterns += compile_patterns(EN_INTENSIFIERS, "word")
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


def scan(text, language, patterns_for="both", register=None, repeats=True):
    """Scan text and return a result dict (see --json output for the shape).

    `language` is only reported. `patterns_for` picks the pattern sets: 'both'
    (default; English and Arabic lists never match each other, so running both
    catches English terms inside Arabic text and vice versa), 'en' or 'ar'.
    `register='academic'` adds contraction and dialect checks. `repeats=False`
    skips the repeated-phrase search.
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
    prose_lines = []
    haith_total, inna_starts = 0, 0
    pattern_hits = Counter()
    dialect_re = re.compile(r"(?<!\w)[وف]?(" + "|".join(map(re.escape, (fold(w) for w in AR_DIALECT))) + r")(?!\w)")
    dialect_fix = {fold(w): fix for w, fix in AR_DIALECT.items()}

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
        if not HEADING_RE.match(line):  # headings repeat their table-of-contents entries
            prose_lines.append((line_no, folded))
        taken = taken_by_line.setdefault(line_no, [])  # spans already reported, to avoid double reports

        def report(start, end, category, suggestion, pattern_id=None):
            if any(start < t_end and end > t_start for t_start, t_end in taken):
                return
            taken.append((start, end))
            match = {"line": line_no, "column": start + 1, "category": category,
                     "match": line[start:end].strip(), "suggestion": suggestion}
            if pattern_id is not None:
                match["_pattern"] = pattern_id
                pattern_hits[pattern_id] += 1
            matches.append(match)

        # Placeholders first, on the original line: they matter most.
        for m in BRACKET_RE.finditer(line):
            if is_placeholder_bracket(m.group(1)):
                report(m.start(), m.end(), "placeholder",
                       "editing note left in the text; remove it and put the suggestion in Notes")
        for regex in PLACEHOLDER_PATTERNS:
            for m in regex.finditer(line):
                report(m.start(), m.end(), "placeholder",
                       "editing note left in the text; remove it and put the suggestion in Notes")

        for pattern_id, (regex, category, suggestion) in enumerate(patterns):
            for m in regex.finditer(folded):
                start, end = span_to_original(line, index, m.start(), m.end())
                report(start, end, category, suggestion, pattern_id)

        if register == "academic":
            for m in EN_CONTRACTION_RE.finditer(folded):
                start, end = span_to_original(line, index, m.start(), m.end())
                report(start, end, "contraction",
                       f"academic register: write \"{expand_contraction(m.group())}\"")
            for m in dialect_re.finditer(folded):
                start, end = span_to_original(line, index, m.start(1), m.end(1))
                report(start, end, "register",
                       f"عامية في نص أكاديمي؛ بالفصحى: «{dialect_fix[m.group(1)]}»")

        # Arabic: several «حيث» in one sentence usually means a chained run-on.
        for sentence in re.split(r"[.!?؟]", folded):
            n = len(AR_HAITH_RE.findall(sentence))
            haith_total += n
            if n >= 2:
                pos = folded.find(sentence.strip()[:20]) if sentence.strip() else 0
                start = index[max(pos, 0)] if index else 0
                matches.append({"line": line_no, "column": start + 1, "category": "arabic-style",
                                "match": f"«حيث» × {n}",
                                "suggestion": "«حيث» تتكرر في جملة واحدة؛ قسّم الجملة بنقطة، أو استخدم «إذ» أو «لأن»"})
        inna_starts += len(AR_INNA_START_RE.findall(folded))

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

    # The same stock phrase twice reads as a template, even if each use is fine.
    repeated_patterns = []
    for m in matches:
        pattern_id = m.pop("_pattern", None)
        if pattern_id is not None and pattern_hits[pattern_id] >= 2:
            m["suggestion"] += f" (used {pattern_hits[pattern_id]} times in the document)"
            repeated_patterns.append(pattern_id)
    if repeated_patterns:
        notes.append(f"{len(set(repeated_patterns))} stock phrase(s) appear more than once. "
                     "Vary or cut the repeats.")

    if repeats:
        for item in find_repeated_phrases(prose_lines):
            matches.append({"line": item["lines"][0], "column": None, "category": "repeated-phrase",
                            "match": item["phrase"],
                            "suggestion": f"used {item['count']} times (lines {', '.join(map(str, item['lines']))}); "
                                          "vary it unless it is a fixed term"})

    full_folded = "\n".join(f for _, f in prose_lines)
    for connector, limit in CONNECTOR_WATCH:
        n = len(re.findall(r"(?<!\w)[وف]?" + re.escape(fold(connector)) + r"(?!\w)", full_folded))
        if n > limit or (n == limit and limit == 2):
            notes.append(f'"{connector}" appears {n} times in the document. Keep it only where it really connects ideas.')

    if haith_total >= 3 and haith_total / max(words, 1) * 100 > 1:
        notes.append(f"«حيث» appears {haith_total} times ({haith_total / max(words, 1) * 100:.1f} per 100 words). "
                     "Split chained sentences; use «إذ» or «لأن» for some.")
    if inna_starts >= 3 and inna_starts / sentence_count > 0.2:
        notes.append(f"{inna_starts} sentences open with «إن / فإن». Start some with the subject or the verb instead.")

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
        "register": register or "not set",
        "word_count": words,
        "match_count": len(matches),
        "matches_per_100_words": round(len(matches) / max(words, 1) * 100, 2),
        "summary": summary,
        "matches": matches,
        "notes": notes,
    }


def print_report(result, source):
    print(f"AI pattern scan: {source}")
    print(f"Language: {result['language']}   Register: {result['register']}   Words: {result['word_count']}   "
          f"Matches: {result['match_count']} ({result['matches_per_100_words']} per 100 words)")
    print()
    if not result["matches"]:
        print("No common AI-style patterns found. Still read the text aloud; the scanner")
        print("only knows a fixed list.")
        for note in result["notes"]:
            print(f"  - {note}")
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
               "  python3 ai_pattern_scanner.py report.txt --register academic\n"
               "  pbpaste | python3 ai_pattern_scanner.py --lang en",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", nargs="?", help="text file to scan (omit or use '-' for stdin)")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    parser.add_argument("--lang", choices=["auto", "en", "ar"], default="auto",
                        help="only use this language's patterns (default: detect and check both)")
    parser.add_argument("--register", choices=["academic", "professional", "casual"],
                        help="register of the text; 'academic' also flags contractions and Arabic dialect words")
    parser.add_argument("--no-repeats", action="store_true",
                        help="skip the search for phrases repeated across the document")
    args = parser.parse_args(argv)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    text = read_input(args.file)
    language = detect_language(text) if args.lang == "auto" else args.lang
    result = scan(text, language, patterns_for="both" if args.lang == "auto" else args.lang,
                  register=args.register, repeats=not args.no_repeats)

    if args.json:
        result["source"] = args.file or "stdin"
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print_report(result, args.file or "stdin")


if __name__ == "__main__":
    main()
