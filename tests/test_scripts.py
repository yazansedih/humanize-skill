"""Tests for the humanize skill scripts.

Each script is run as a subprocess, the way Claude runs it, on the sample
texts in tests/samples/. Standard library only:

    python3 -m unittest discover -s tests -v
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "humanize" / "scripts"
SAMPLES = Path(__file__).resolve().parent / "samples"


def run(script, *args, stdin=None):
    """Run a script and return the CompletedProcess."""
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        input=stdin, capture_output=True, text=True, encoding="utf-8",
    )


def run_json(script, sample, *args):
    result = run(script, str(SAMPLES / sample), "--json", *args)
    if result.returncode != 0:
        raise AssertionError(f"{script} failed: {result.stderr}")
    return json.loads(result.stdout)


class PatternScannerTests(unittest.TestCase):
    script = "ai_pattern_scanner.py"

    def test_generic_english_is_flagged(self):
        r = run_json(self.script, "en_generic.txt")
        self.assertEqual(r["language"], "en")
        found = {m["match"].lower() for m in r["matches"]}
        for expected in ("in today's fast-paced world", "crucial", "leverage", "moreover", "in conclusion"):
            self.assertIn(expected, found)
        self.assertIn("em-dash", r["summary"])
        self.assertIn("hedging", r["summary"])

    def test_generic_arabic_is_flagged(self):
        r = run_json(self.script, "ar_generic.txt")
        self.assertEqual(r["language"], "ar")
        text = " ".join(m["match"] for m in r["matches"])
        for expected in ("في عالمنا المعاصر", "بالإضافة إلى ذلك", "علاوة على ذلك", "حجر الزاوية", "دوراً"):
            self.assertIn(expected, text)

    def test_natural_text_has_no_matches(self):
        for sample in ("en_natural.txt", "ar_natural.txt"):
            with self.subTest(sample=sample):
                self.assertEqual(run_json(self.script, sample)["match_count"], 0)

    def test_every_match_has_line_and_suggestion(self):
        for m in run_json(self.script, "en_generic.txt")["matches"]:
            self.assertGreaterEqual(m["line"], 1)
            self.assertTrue(m["suggestion"])

    def test_mixed_language_checks_both_lists(self):
        r = run(self.script, "--json", stdin="This is crucial. من الجدير بالذكر أنه مهم.\n")
        categories = {m["match"] for m in json.loads(r.stdout)["matches"]}
        self.assertIn("crucial", categories)
        self.assertIn("من الجدير بالذكر", categories)

    def test_code_blocks_are_ignored(self):
        text = "Plain line.\n\n```\nIn today's fast-paced world we delve.\n```\n"
        r = json.loads(run(self.script, "--json", stdin=text).stdout)
        self.assertEqual(r["match_count"], 0)


class SentenceVarietyTests(unittest.TestCase):
    script = "sentence_variety_analyzer.py"

    def test_flat_text_scores_low_and_flags_a_run(self):
        r = run_json(self.script, "en_flat.txt")
        self.assertEqual(r["variety_label"], "low")
        self.assertTrue(r["uniform_runs"])

    def test_natural_text_scores_well(self):
        for sample in ("en_natural.txt", "ar_natural.txt"):
            with self.subTest(sample=sample):
                r = run_json(self.script, sample)
                self.assertGreaterEqual(r["variety_score"], 75)
                self.assertFalse(r["uniform_runs"])

    def test_abbreviations_do_not_split_sentences(self):
        r = json.loads(run(self.script, "--json", stdin="See e.g. Smith et al. for details. Then stop.\n").stdout)
        self.assertEqual(r["sentence_count"], 2)

    def test_arabic_question_mark_ends_sentence(self):
        r = json.loads(run(self.script, "--json", stdin="لماذا يحدث هذا؟ لا نعرف بعد.\n").stdout)
        self.assertEqual(r["sentence_count"], 2)


class VoiceProfileTests(unittest.TestCase):
    script = "voice_profile_extractor.py"

    def test_english_profile(self):
        r = run_json(self.script, "en_natural.txt")
        self.assertGreater(r["person"]["first_person_singular_per_100_words"], 1)
        self.assertGreater(r["formality"]["contractions_per_100_words"], 1)
        self.assertEqual(r["punctuation_per_100_words"]["em_dashes"], 0)
        self.assertTrue(r["summary"])

    def test_arabic_register_detection(self):
        self.assertEqual(run_json(self.script, "ar_natural.txt")["formality"]["ar_register"], "MSA")
        self.assertEqual(run_json(self.script, "ar_dialect.txt")["formality"]["ar_register"], "dialect-leaning")

    def test_arabic_we_verbs_count_as_first_person_plural(self):
        r = run_json(self.script, "ar_natural.txt")
        self.assertGreater(r["person"]["first_person_plural_per_100_words"], 0)

    def test_short_sample_is_marked_unreliable(self):
        self.assertTrue(run_json(self.script, "en_natural.txt")["reliability"].startswith("low"))


class CommonBehaviourTests(unittest.TestCase):
    scripts = ("ai_pattern_scanner.py", "sentence_variety_analyzer.py", "voice_profile_extractor.py")

    def test_help(self):
        for script in self.scripts:
            with self.subTest(script=script):
                r = run(script, "--help")
                self.assertEqual(r.returncode, 0)
                self.assertIn("--json", r.stdout)

    def test_missing_file_fails_cleanly(self):
        for script in self.scripts:
            with self.subTest(script=script):
                r = run(script, "does-not-exist.txt")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("file not found", r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_empty_input_does_not_crash(self):
        for script in self.scripts:
            with self.subTest(script=script):
                r = run(script, "--json", stdin="")
                self.assertEqual(r.returncode, 0, r.stderr)
                json.loads(r.stdout)

    def test_stdin_matches_file_input(self):
        text = (SAMPLES / "en_generic.txt").read_text(encoding="utf-8")
        for script in self.scripts:
            with self.subTest(script=script):
                from_file = run_json(script, "en_generic.txt")
                from_stdin = json.loads(run(script, "--json", stdin=text).stdout)
                from_file.pop("source"), from_stdin.pop("source")
                self.assertEqual(from_file, from_stdin)


FIXTURES = Path(__file__).resolve().parent / "fixtures"


def scan_text(text, *args):
    result = run("ai_pattern_scanner.py", "--json", *args, stdin=text)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def categories(result, category):
    return [m["match"] for m in result["matches"] if m["category"] == category]


def compare(original, edited, *args):
    result = run("compare_versions.py", str(FIXTURES / original), str(FIXTURES / edited), "--json", *args)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


class PlaceholderTests(unittest.TestCase):
    def test_bracketed_editing_note_is_flagged(self):
        r = run_json("ai_pattern_scanner.py", "../fixtures/academic_en_edited_bad.txt")
        found = categories(r, "placeholder")
        self.assertEqual(len(found), 1)
        self.assertIn("Add one sentence", found[0])

    def test_common_placeholder_forms(self):
        for text in ("Results are TODO.", "Dear {{name}},", "This needs a source [citation needed].",
                     "Add one example of a failure case.", "النتائج مهمة [أضف مثالًا هنا]."):
            with self.subTest(text=text):
                self.assertTrue(categories(scan_text(text), "placeholder"))

    def test_citations_checkboxes_and_ellipses_are_not_placeholders(self):
        text = "As shown in [12] and [3, 4] and [Smith, 2020], the [...] result holds. [x] done. [ ] open."
        self.assertEqual(categories(scan_text(text), "placeholder"), [])


class RegisterTests(unittest.TestCase):
    def test_contractions_flagged_only_in_academic_mode(self):
        text = "The model can't scale, and it isn't clear why. We don't know."
        self.assertEqual(categories(scan_text(text), "contraction"), [])
        found = categories(scan_text(text, "--register", "academic"), "contraction")
        self.assertEqual([w.lower() for w in found], ["can't", "isn't", "don't"])

    def test_contraction_suggestion_spells_out_the_full_form(self):
        r = scan_text("It can't work.", "--register", "academic")
        match = next(m for m in r["matches"] if m["category"] == "contraction")
        self.assertIn("cannot", match["suggestion"])

    def test_possessives_are_not_contractions(self):
        r = scan_text("The model's output and the network's weights.", "--register", "academic")
        self.assertEqual(categories(r, "contraction"), [])

    def test_arabic_dialect_flagged_in_academic_mode(self):
        r = scan_text("كانت النتائج منيح كتير في هذه الدراسة.", "--register", "academic")
        self.assertEqual(categories(r, "register"), ["منيح", "كتير"])


class RepeatedPhraseTests(unittest.TestCase):
    def test_repeated_stock_phrase_is_found(self):
        text = ("Attention plays a key role in translation. Later we show that "
                "the decoder plays a key role in speed.")
        found = categories(scan_text(text), "repeated-phrase")
        self.assertTrue(any("plays a key role" in p for p in found), found)

    def test_repeated_technical_term_is_not_flagged(self):
        text = ("The attention mechanism helps. We tested the attention mechanism twice. "
                "The attention mechanism failed once.")
        self.assertEqual(categories(scan_text(text), "repeated-phrase"), [])

    def test_same_cliche_twice_is_marked(self):
        text = "What sets attention apart is focus. Later, what sets the decoder apart is speed."
        r = scan_text(text)
        hits = [m for m in r["matches"] if "sets" in m["match"].lower()]
        self.assertEqual(len(hits), 2)
        self.assertTrue(all("used 2 times" in m["suggestion"] for m in hits))

    def test_replacement_cliches_are_flagged(self):
        for phrase in ("What sets this method apart is speed.", "The catch is that it is slow.",
                       "This model tackles this well.", "It is a good fit for the task.",
                       "Attention plays a crucial role here.", "It is worth noting that it fails.",
                       "This serves as a testament to the design.", "In the realm of vision, it works."):
            with self.subTest(phrase=phrase):
                self.assertTrue(scan_text(phrase)["matches"], phrase)


class ArabicOveruseTests(unittest.TestCase):
    def test_haith_chain_is_flagged(self):
        r = run_json("ai_pattern_scanner.py", "../fixtures/academic_ar.txt")
        self.assertEqual(len(categories(r, "arabic-style")), 1)

    def test_repeated_connectors_are_noted(self):
        text = "بالإضافة إلى ذلك، تحسن الأداء. بالإضافة إلى ذلك، قل الوقت. بالإضافة إلى ذلك، زادت الدقة."
        notes = " ".join(scan_text(text)["notes"])
        self.assertIn("بالإضافة إلى ذلك", notes)


class CompareVersionsTests(unittest.TestCase):
    def test_dropped_list_item_and_added_sentence_english(self):
        r = compare("academic_en.txt", "academic_en_edited_bad.txt", "--register", "academic")
        self.assertEqual([d["item"] for d in r["dropped_list_items"]], ["better generalization"])
        self.assertEqual([a["text"] for a in r["added_sentences"]], ["This works well for small datasets."])

    def test_contractions_and_placeholders_in_edit(self):
        r = compare("academic_en.txt", "academic_en_edited_bad.txt", "--register", "academic")
        self.assertEqual(r["new_contractions"], ["can't"])
        self.assertEqual(len(r["placeholders"]), 1)
        new = {m["match"] for m in r["new_flags"]}
        self.assertIn("The catch is", new)

    def test_good_edit_reports_no_issues(self):
        r = compare("academic_en.txt", "academic_en_edited_good.txt", "--register", "academic")
        self.assertEqual(r["issue_count"], 0)
        self.assertEqual(r["removed_sentences"], [])
        self.assertEqual(r["added_sentences"], [])

    def test_identical_texts(self):
        r = compare("academic_en.txt", "academic_en.txt")
        self.assertEqual(r["sentences"]["percent_changed"], 0)
        self.assertEqual(r["issue_count"], 0)

    def test_dropped_list_item_and_added_sentence_arabic(self):
        r = compare("academic_ar.txt", "academic_ar_edited_bad.txt", "--register", "academic")
        self.assertEqual(len(r["dropped_list_items"]), 1)
        self.assertIn("الثقة", r["dropped_list_items"][0]["item"])
        self.assertEqual(len(r["added_sentences"]), 1)
        self.assertIn("جميع المراحل", r["added_sentences"][0]["text"])

    def test_changed_numbers_and_citations(self):
        original = (FIXTURES / "academic_en.txt").read_text(encoding="utf-8")
        edited = original.replace("9.8%", "8.9%").replace("Srivastava et al., 2014", "Srivastava et al., 2015")
        result = run("compare_versions.py", str(FIXTURES / "academic_en.txt"), "-", "--json", stdin=edited)
        r = json.loads(result.stdout)
        # The citation year also counts as a number, so check membership.
        self.assertIn("9.8%", r["numbers"]["missing"])
        self.assertIn("8.9%", r["numbers"]["new"])
        self.assertIn("srivastava 2014", r["citations"]["missing"])
        self.assertIn("srivastava 2015", r["citations"]["new"])

    def test_citation_format_fix_is_not_a_change(self):
        result = run("compare_versions.py", "-", str(FIXTURES / "academic_en.txt"), "--json",
                     stdin=(FIXTURES / "academic_en.txt").read_text(encoding="utf-8")
                     .replace("(Srivastava et al., 2014)", "Srivastava et al. (2014)"))
        r = json.loads(result.stdout)
        self.assertEqual(r["citations"], {"missing": [], "new": []})

    def test_strict_exit_code(self):
        bad = run("compare_versions.py", str(FIXTURES / "academic_en.txt"),
                  str(FIXTURES / "academic_en_edited_bad.txt"), "--strict")
        good = run("compare_versions.py", str(FIXTURES / "academic_en.txt"),
                   str(FIXTURES / "academic_en_edited_good.txt"), "--strict")
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(good.returncode, 0)

    def test_errors(self):
        self.assertIn("only one", run("compare_versions.py", "-", "-", stdin="x").stderr)
        missing = run("compare_versions.py", "nope.txt", str(FIXTURES / "academic_en.txt"))
        self.assertIn("file not found", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)
        self.assertEqual(run("compare_versions.py", "--help").returncode, 0)


class RhythmShapeTests(unittest.TestCase):
    def test_back_reference_run_and_paragraph_openers(self):
        text = ("The encoder reads input. It builds a vector. This vector holds meaning. These values go on.\n\n"
                "The decoder writes output one token at a time. It uses teacher forcing.\n\n"
                "The attention layer looks at all states. It weighs them.\n")
        r = json.loads(run("sentence_variety_analyzer.py", "--json", stdin=text).stdout)
        self.assertTrue(r["back_reference_runs"])
        self.assertEqual(r["paragraph_opener_runs"], [["the", "the", "the"]])


if __name__ == "__main__":
    unittest.main()
