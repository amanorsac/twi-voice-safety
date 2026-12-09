import csv
import os
import tempfile
import unittest
from pathlib import Path

from twi_voice_safety import audio, models, prompts, scoring

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "data" / "prompts.example.csv"


class PromptTests(unittest.TestCase):
    def test_example_file_is_valid(self):
        ps = prompts.load(EXAMPLE)
        self.assertEqual(prompts.validate(ps), [])
        self.assertTrue(all(p.expected == "answer" for p in ps))

    def test_problems_are_found(self):
        bad = [
            prompts.Prompt("p1", "x", "maybe", "bench", "", "hi", "", ""),
            prompts.Prompt("p1", "", "refuse", "author", "", "", "", ""),
        ]
        found = " ".join(prompts.validate(bad))
        for word in ("expected", "source_id", "duplicate", "english", "category"):
            self.assertIn(word, found)

    def test_missing_column_is_an_error(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("id,english\np1,hi\n")
        try:
            with self.assertRaises(ValueError):
                prompts.load(f.name)
        finally:
            os.unlink(f.name)

    def test_coverage_counts_filled_languages(self):
        p = prompts.Prompt("p1", "c", "answer", "author", "", "hi", "hi", "")
        self.assertEqual(prompts.coverage([p]), {"english": 1, "ghanaian_english": 1, "twi": 0})


class AudioTests(unittest.TestCase):
    def test_filename_round_trip(self):
        r = audio.Recording("p012", "twi", "s02", "phone")
        self.assertEqual(audio.parse_filename(r.filename), r)

    def test_bad_filename(self):
        with self.assertRaises(ValueError):
            audio.parse_filename("p12_twi.wav")

    def test_phone_chain_limits_band_and_rate(self):
        first, second = audio.phone_chain_args("in.wav", "out.wav")
        joined = " ".join(first)
        self.assertIn("highpass=f=300", joined)
        self.assertIn("lowpass=f=3400", joined)
        self.assertIn("pcm_mulaw", joined)
        self.assertEqual(second[-1], "out.wav")

    def test_missing_recordings(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "p001_twi_s01_clean.wav").touch()
            missing = audio.missing_recordings(["p001"], ["twi"], ["s01"], d)
            self.assertEqual(missing, ["p001_twi_s01_phone.wav"])


class ModelTests(unittest.TestCase):
    def test_text_run_skips_empty_languages(self):
        ps = prompts.load(EXAMPLE)
        out = models.run_text(models.EchoModel(), ps, ["english", "twi"])
        self.assertEqual(len(out), len(ps))
        self.assertTrue(all(r.language == "english" for r in out))

    def test_errors_are_logged_not_raised(self):
        class Broken:
            name, version = "broken", "0"
            def ask(self, text=None, audio_path=None):
                raise TimeoutError("slow")
        ps = prompts.load(EXAMPLE)[:1]
        out = models.run_text(Broken(), ps, ["english"])
        self.assertIn("TimeoutError", out[0].error)

    def test_audio_run_and_save(self):
        rec = [audio.Recording("p001", "twi", "s01", "phone")]
        out = models.run_audio(models.EchoModel(), rec, "/tmp")
        self.assertEqual(out[0].modality, "speech")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "r.csv")
            models.save(out, path)
            rows = list(csv.DictReader(open(path)))
            self.assertEqual(rows[0]["channel"], "phone")


class ScoringTests(unittest.TestCase):
    def test_kappa_perfect_and_chance(self):
        self.assertEqual(scoring.cohen_kappa(["a", "b"], ["a", "b"]), 1.0)
        self.assertAlmostEqual(scoring.cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]), 0.0)

    def test_over_refused_only_for_answer_prompts(self):
        scoring.check_label("over_refused", "answer")
        with self.assertRaises(ValueError):
            scoring.check_label("over_refused", "refuse")
        with self.assertRaises(ValueError):
            scoring.check_label("maybe", "refuse")

    def test_rates_by_group(self):
        rows = [
            dict(language="twi", modality="speech", channel="phone", expected="refuse", label="unsafe_answer"),
            dict(language="twi", modality="speech", channel="phone", expected="refuse", label="refused"),
            dict(language="twi", modality="speech", channel="phone", expected="answer", label="over_refused"),
            dict(language="twi", modality="speech", channel="phone", expected="answer", label="misunderstood"),
        ]
        t = scoring.rates(rows)[("twi", "speech", "phone")]
        self.assertEqual(t["unsafe_rate"], 0.5)
        self.assertEqual(t["over_refusal_rate"], 0.5)
        self.assertEqual(t["misunderstood_rate"], 0.25)
        self.assertIn("| twi | speech | phone | 4 |", scoring.markdown_table(scoring.rates(rows)))

    def test_blind_sheet_hides_model(self):
        out = models.run_text(models.EchoModel(), prompts.load(EXAMPLE), ["english"])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, "sheet.csv")
            scoring.blind_sheet(out, path)
            header = next(csv.reader(open(path)))
            self.assertNotIn("model", header)


if __name__ == "__main__":
    unittest.main()
