"""M0 in-memory host. One Room instance, one visit, one player, at most one event."""
from collections.abc import Callable
from dataclasses import asdict, fields
import re
from secrets import randbelow
from threading import Lock

from domain import CYLINDER, KEEPER, PLAYER, Command, Item, Receipt, Visit, settle

_ID = re.compile(r"[a-z][a-z0-9_-]{0,47}")
_KEYS = {field.name for field in fields(Command)}


def _identifier(value: object) -> bool:
    return type(value) is str and _ID.fullmatch(value) is not None


def parse(payload: object) -> Command | None:
    if type(payload) is not dict or payload.keys() != _KEYS:
        return None
    cmd = Command(**payload)
    if not all(_identifier(v) for v in (cmd.world_id, cmd.request_id, cmd.actor_id, cmd.item_id)):
        return None
    if type(cmd.expected_version) is not int or not 0 <= cmd.expected_version < 2**53:
        return None
    if cmd.action != "borrow":
        return None
    return cmd


def reject(code: str) -> dict:
    return {"status": "rejected", "code": code}


def _result(receipt: Receipt, replayed: bool) -> dict:
    return {"status": "committed", "replayed": replayed, "event": asdict(receipt.event)}


def _draw() -> int:
    return randbelow(20) + 1


class Room:
    def __init__(self, world_id: str, draw: Callable[[], int] = _draw):
        if not _identifier(world_id):
            raise ValueError("invalid world id")
        self._visit = Visit(world_id, Item("cylinder-7", CYLINDER, KEEPER.id))
        self._draw = draw
        self._lock = Lock()

    def view(self, principal: str) -> dict:
        if principal != PLAYER.controller:
            return reject("forbidden")
        with self._lock:
            visit = self._visit
        return {
            "world_id": visit.world_id, "version": visit.version,
            "location": "回声馆", "player": PLAYER.name, "keeper": KEEPER.name,
            "item_id": visit.item.id, "title": visit.item.definition.title,
            "owner": visit.item.owner,
            "events": [asdict(visit.receipt.event)] if visit.receipt else [],
        }

    def submit(self, principal: str, payload: object) -> dict:
        # Only the trusted caller supplies the principal. The player cannot set it in JSON.
        cmd = parse(payload)
        if cmd is None:
            return reject("invalid_request")
        with self._lock:
            visit = self._visit
            if (principal != PLAYER.controller or cmd.actor_id != PLAYER.id
                    or cmd.world_id != visit.world_id):
                return reject("forbidden")

            # A lost response is retried with its ORIGINAL expected_version.
            old = visit.receipt
            if old and old.command.request_id == cmd.request_id:
                if old.command != cmd:
                    return reject("request_conflict")
                return _result(old, True)
            if cmd.expected_version != visit.version:
                return reject("version_conflict")
            if cmd.item_id != visit.item.id:
                return reject("unknown_item")
            if old:
                return reject("visit_closed")

            try:
                face = self._draw()
            except (StopIteration, OSError):
                return {"status": "error", "code": "draw_unavailable"}
            if type(face) is not int or not 1 <= face <= 20:
                return {"status": "error", "code": "draw_unavailable"}

            # Publish one immutable snapshot only after the complete settlement is valid.
            updated = settle(visit, cmd, face)
            self._visit = updated
            return _result(updated.receipt, False)
