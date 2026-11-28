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


if __name__ == "__main__":
    unittest.main()
