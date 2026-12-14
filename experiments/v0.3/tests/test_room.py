"""Behavioural acceptance for the one-visit loan. No network, model or player data."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

from core import Room


def request(**changes):
    return {
        "world_id": "archive",
        "request_id": "r1",
        "expected_version": 0,
        "actor_id": "lin",
        "action": "borrow",
        "item_id": "cylinder-7",
    } | changes


class Tape:
    def __init__(self, *faces):
        self.faces = iter(faces)
        self.draws = 0

    def __call__(self):
        self.draws += 1
        return next(self.faces)


class LoanTests(unittest.TestCase):
    def setUp(self):
        self.tape = Tape(10, 20)
        self.room = Room("archive", self.tape)

    def submit(self, principal="reader", **changes):
        return self.room.submit(principal, request(**changes))

    def view(self):
        return self.room.view("reader")

    def test_exact_threshold_moves_one_instance_and_records_the_full_check(self):
        before = self.view()
        self.assertEqual(before["owner"], "mo")
        self.assertEqual(before["version"], 0)
        result = self.submit()
        self.assertEqual(result, {
            "status": "committed", "replayed": False,
            "event": {
                "world_id": "archive", "version": 1, "request_id": "r1",
                "actor_id": "lin", "item_id": "cylinder-7",
                "definition_id": "tide-cylinder@1", "kind": "loan_granted",
                "ruleset": "echo-lab@1", "face": 10, "bonus": 2, "target": 12,
                "total": 12, "owner_before": "mo", "owner_after": "lin",
            },
        })
        self.assertEqual(self.view()["owner"], "lin")
        self.assertEqual(self.view()["version"], 1)
        self.assertEqual(self.view()["events"], [result["event"]])
        self.assertEqual(before["events"], [])

    def test_valid_miss_uses_the_only_attempt_even_with_fresh_request(self):
        tape = Tape(9, 20)
        self.room = Room("archive", tape)
        result = self.submit()
        self.assertEqual(result["status"], "committed")
        self.assertEqual(result["event"]["kind"], "loan_declined")
        self.assertEqual(self.view()["owner"], "mo")
        self.assertEqual(self.view()["version"], 1)
        self.assertTrue(self.submit()["replayed"])
        self.assertEqual(self.submit(request_id="r2", expected_version=1)["code"], "visit_closed")
        self.assertEqual(tape.draws, 1)
        self.assertEqual(len(self.view()["events"]), 1)

    def test_all_twenty_faces_follow_the_declared_boundary(self):
        for face in range(1, 21):
            with self.subTest(face=face):
                room = Room("archive", Tape(face))
                event = room.submit("reader", request())["event"]
                self.assertEqual(event["face"], face)
                self.assertEqual(event["total"], face + 2)
                self.assertEqual(room.view("reader")["owner"], "lin" if face >= 10 else "mo")

    def test_foreign_actor_world_and_privilege_do_not_spend_a_draw(self):
        before = self.view()
        for principal, changes in [
            ("visitor", {}), ("dm", {}), ("reader", {"actor_id": "mo"}),
            ("reader", {"world_id": "elsewhere"}),
        ]:
            self.assertEqual(self.submit(principal, **changes), {"status": "rejected", "code": "forbidden"})
        self.assertEqual(self.room.view("visitor"), {"status": "rejected", "code": "forbidden"})
        self.assertEqual(self.view(), before)
        self.assertEqual(self.tape.draws, 0)

    def test_unknown_item_definition_and_stale_version_are_not_actions(self):
        before = self.view()
        for changes, code in [
            ({"item_id": "cylinder-8"}, "unknown_item"),
            ({"item_id": "tide-cylinder"}, "unknown_item"),
            ({"expected_version": 2}, "version_conflict"),
        ]:
            self.assertEqual(self.submit(**changes)["code"], code)
        self.assertEqual(self.view(), before)
        self.assertEqual(self.tape.draws, 0)
        self.assertEqual(self.submit()["status"], "committed")

    def test_client_cannot_supply_result_rule_or_identity(self):
        invalid = [None, [], {}, "borrow", {**request(), "action": "patch"}]
        for key in request():
            invalid.append({k: v for k, v in request().items() if k != key})
        for key in ("face", "principal", "dc", "result", "owner", "bonus", "approved", "ruleset"):
            invalid.append(request(**{key: 10}))
        for value in (True, False, -1, 0.0, "0", None, [], {}, 2**53):
            invalid.append(request(expected_version=value))
        for value in ("", "r" * 49, None, "r1\n", "  ", 0, True, [], {"id": "r1"}):
            invalid.append(request(request_id=value))
        for body in invalid:
            with self.subTest(body=body):
                result = self.room.submit("reader", body)
                self.assertEqual(result, {"status": "rejected", "code": "invalid_request"})
        self.assertEqual(self.view()["version"], 0)
        self.assertEqual(self.tape.draws, 0)

    def test_replay_precedes_version_check_but_requires_current_authority(self):
        first = self.submit()
        self.assertEqual(self.submit("visitor")["code"], "forbidden")
        self.assertEqual(self.submit(actor_id="mo")["code"], "forbidden")
        reordered = dict(reversed(request().items()))
        self.assertEqual(self.room.submit("reader", reordered), first | {"replayed": True})
        self.assertEqual(self.submit(expected_version=1)["code"], "request_conflict")
        self.assertEqual(self.submit(item_id="other")["code"], "request_conflict")
        self.assertEqual(self.submit(request_id="r2")["code"], "version_conflict")
        self.assertEqual(self.submit(request_id="r2", expected_version=1)["code"], "visit_closed")
        self.assertEqual(self.tape.draws, 1)
        self.assertEqual(len(self.view()["events"]), 1)

    def test_output_and_input_objects_are_not_write_handles(self):
        body = request()
        result = self.room.submit("reader", body)
        body["actor_id"] = "mo"
        result["event"]["face"] = 20
        view = self.view()
        view["events"][0]["owner_after"] = "mo"
        view["events"].clear()
        replay = self.submit()
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["event"]["face"], 10)
        self.assertEqual(self.view()["events"][0]["owner_after"], "lin")

    def test_invalid_or_unavailable_random_source_publishes_nothing(self):
        for faces in [(), (True,), (0,), (21,), ("10",), (10.0,), (None,)]:
            with self.subTest(faces=faces):
                room = Room("archive", Tape(*faces))
                before = room.view("reader")
                self.assertEqual(room.submit("reader", request()), {"status": "error", "code": "draw_unavailable"})
                self.assertEqual(room.view("reader"), before)

    def test_identical_seed_data_and_commands_are_isolated_across_worlds(self):
        other = Room("harbor", Tape(1))
        self.submit()
        self.assertEqual(other.view("reader")["owner"], "mo")
        self.assertEqual(other.submit("reader", request(world_id="harbor"))["event"]["kind"], "loan_declined")
        self.assertEqual(self.view()["owner"], "lin")
        self.assertEqual(Room("archive", Tape(10)).submit("reader", request())["event"], self.view()["events"][0])

    def test_competing_threads_get_one_commit_and_no_second_draw(self):
        for same_key in (False, True):
            tape = Tape(*([10] * 8))
            competing_draw = Event()

            def delayed_draw():
                face = tape()
                if tape.draws > 1:
                    competing_draw.set()
                # Yield inside the critical section. Correctness depends on counts, not speed.
                competing_draw.wait(timeout=0.05)
                return face

            room = Room("archive", delayed_draw)
            barrier = Barrier(8)

            def send(i):
                barrier.wait(timeout=5)
                return room.submit("reader", request(request_id="r" + str(1 if same_key else i)))

            with ThreadPoolExecutor(max_workers=8) as group:
                results = list(group.map(send, range(8)))
            self.assertEqual(sum(r.get("replayed") is False for r in results), 1)
            if same_key:
                self.assertEqual(sum(r.get("replayed") is True for r in results), 7)
            else:
                self.assertEqual(sum(r.get("code") == "version_conflict" for r in results), 7)
            self.assertEqual(len(room.view("reader")["events"]), 1)
            self.assertEqual(tape.draws, 1)
