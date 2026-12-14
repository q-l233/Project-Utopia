"""A frozen object can still be constructed with inconsistent values."""
from dataclasses import replace
import unittest

from domain import CYLINDER, Command, Item, Visit, settle
from test_room import request


class WorldTests(unittest.TestCase):
    def setUp(self):
        self.start = Visit("archive", Item("cylinder-7", CYLINDER, "mo"))
        self.cmd = Command(**request())

    def test_rule_has_no_side_effects_and_old_snapshot_survives(self):
        after = settle(self.start, self.cmd, 10)
        self.assertEqual(after, settle(self.start, self.cmd, 10))
        self.assertIs(after.item.definition, self.start.item.definition)
        self.assertEqual(self.start.item.owner, "mo")
        self.assertEqual(after.item.owner, "lin")
        self.assertEqual(self.start.version, 0)
        with self.assertRaises(ValueError):
            settle(after, self.cmd, 12)

    def test_reject_inconsistent_ownership_or_receipt(self):
        with self.assertRaises(ValueError):
            Visit("archive", replace(self.start.item, owner="lin"))
        after = settle(self.start, self.cmd, 10)
        bad = [{"kind": "loan_declined"}, {"face": 1}, {"owner_after": "mo"},
               {"request_id": "r2"}, {"total": 14}, {"actor_id": "mo"},
               {"version": 2}, {"ruleset": "other"}, {"definition_id": "tide-cylinder@2"}]
        for changes in bad:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                event = replace(after.receipt.event, **changes)
                replace(after, receipt=replace(after.receipt, event=event))

    def test_pure_step_rejects_invalid_input_even_if_called_independently(self):
        for face in (0, True, 21, 1.0):
            with self.assertRaises(ValueError):
                settle(self.start, self.cmd, face)
        for changes in [{"actor_id": "mo"}, {"expected_version": 1}, {"world_id": "w2"},
                        {"action": "patch"}, {"item_id": "cylinder-8"}]:
            with self.assertRaises(ValueError):
                settle(self.start, replace(self.cmd, **changes), 10)

    def test_domain_does_not_treat_booleans_or_floats_as_versions_or_integer_evidence(self):
        visit = settle(self.start, self.cmd, 10)
        for value in (False, 0.0):
            with self.subTest(value=value), self.assertRaises(ValueError):
                settle(self.start, replace(self.cmd, expected_version=value), 10)
        for changes in [{"version": True}, {"bonus": 2.0}, {"total": 12.0}, {"target": 12.0}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                changed = replace(visit.receipt.event, **changes)
                replace(visit, receipt=replace(visit.receipt, event=changed))
