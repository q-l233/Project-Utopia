import json
from pathlib import Path
import subprocess
import sys
import unittest

from test_room import request


def cli(*args, text=""):
    return subprocess.run(
        [sys.executable, "-B", str(Path(__file__).parents[1] / "demo.py"), *args],
        input=text, capture_output=True, text=True, timeout=5, check=False,
    )


class CLITests(unittest.TestCase):
    def test_demo_is_reproducible_and_reports_denial_before_success(self):
        success = cli("--face", "10")
        self.assertEqual(success.returncode, 0, success.stderr)
        self.assertEqual(success.stdout, cli("--face", "10").stdout)
        story = json.loads(success.stdout)
        self.assertEqual(story["illegal"], {"status": "rejected", "code": "forbidden"})
        self.assertEqual(story["before"], story["after_illegal"])
        self.assertEqual(story["committed"]["event"]["kind"], "loan_granted")
        self.assertTrue(story["retry"]["replayed"])
        self.assertEqual(story["after"]["owner"], "lin")
        self.assertEqual(story["after"]["events"], [story["committed"]["event"]])
        self.assertEqual(json.loads(cli("--face", "9").stdout)["after"]["owner"], "mo")

    def test_invalid_fixture_returns_nonzero_without_settlement(self):
        for face in ("-1", "0", "21", "NaN", "1.0"):
            result = cli("--face", face)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)

    def test_json_lines_reject_ambiguity_and_recover_for_the_next_command(self):
        good = json.dumps(request())
        bad = ["{", good[:-1] + ',"actor_id":"lin"}', "NaN", "[]", "["*1100 + "]"*1100,
               json.dumps({"query": "view", "principal": "gm"}), "9"*5000, '{"request_id":"x"}']
        data = bad + ['{"query":"view"}', good, good, '{"query":"view"}']
        result = cli("--stream", "--face", "9", text="\n".join(data) + "\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(lines), len(data))
        for row in lines[:len(bad)]:
            self.assertEqual(row, {"status": "rejected", "code": "invalid_request"})
        self.assertEqual(lines[-4]["version"], 0)
        self.assertFalse(lines[-3]["replayed"])
        self.assertTrue(lines[-2]["replayed"])
        self.assertEqual(lines[-1]["version"], 1)
        self.assertEqual(lines[-1]["owner"], "mo")

    def test_default_die_uses_a_valid_face_and_never_changes_a_receipt(self):
        data = json.loads(cli().stdout)
        event = data["committed"]["event"]
        self.assertIn(event["face"], range(1, 21))
        self.assertEqual(data["retry"]["event"], event)

    def test_size_limit_counts_json_text_not_the_optional_line_separator(self):
        query = '{"query":"view"}'
        data = query.rjust(4096) + "\n" + query.rjust(4097) + "\n" + query
        result = cli("--stream", text=data)
        self.assertEqual(result.returncode, 0)
        first, long_line, last = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(first, last)
        self.assertEqual(first["version"], 0)
        self.assertEqual(long_line, {"status": "rejected", "code": "invalid_request"})
