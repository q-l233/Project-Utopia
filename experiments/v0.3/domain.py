"""Original one-visit experiment. No I/O, dice source, protocol or framework."""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Character:
    id: str
    name: str
    controller: str | None
    listening: int


@dataclass(frozen=True)
class Definition:
    id: str
    title: str
    target: int


@dataclass(frozen=True)
class Item:
    id: str
    definition: Definition
    owner: str


PLAYER = Character("lin", "林芦", "reader", 2)
KEEPER = Character("mo", "迟墨", None, 0)
CYLINDER = Definition("tide-cylinder@1", "潮汐音筒", 12)
RULESET = "echo-lab@1"


@dataclass(frozen=True)
class Command:
    world_id: str
    request_id: str
    expected_version: int
    actor_id: str
    action: str
    item_id: str


@dataclass(frozen=True)
class Event:
    world_id: str
    version: int
    request_id: str
    actor_id: str
    item_id: str
    definition_id: str
    kind: str
    ruleset: str
    face: int
    bonus: int
    target: int
    total: int
    owner_before: str
    owner_after: str

    def __post_init__(self):
        # In Python, True == 1 and 2.0 == 2. Neither is a valid integer receipt field.
        values = (self.version, self.face, self.bonus, self.target, self.total)
        if any(type(value) is not int for value in values):
            raise ValueError("non-integer event evidence")


@dataclass(frozen=True)
class Receipt:
    command: Command
    event: Event


@dataclass(frozen=True)
class Visit:
    world_id: str
    item: Item
    receipt: Receipt | None = None

    @property
    def version(self) -> int:
        return self.receipt.event.version if self.receipt else 0

    def __post_init__(self):
        if self.receipt is None:
            if self.item.owner != KEEPER.id:
                raise ValueError("unsettled loan has no custodian")
            return
        cmd, event = self.receipt.command, self.receipt.event
        if (cmd.world_id != self.world_id or cmd.item_id != self.item.id
                or event != check(cmd, self.item.definition, event.face)
                or self.item.owner != event.owner_after):
            raise ValueError("inconsistent settlement")


def check(cmd: Command, definition: Definition, face: int) -> Event:
    """Calculate one *candidate* event. This function cannot publish anything."""
    if type(face) is not int or not 1 <= face <= 20:
        raise ValueError("invalid d20")
    if (cmd.action != "borrow" or cmd.actor_id != PLAYER.id
            or type(cmd.expected_version) is not int or cmd.expected_version != 0):
        raise ValueError("inapplicable command")
    total = face + PLAYER.listening
    granted = total >= definition.target
    return Event(
        world_id=cmd.world_id, version=cmd.expected_version + 1, request_id=cmd.request_id,
        actor_id=PLAYER.id, item_id=cmd.item_id, definition_id=definition.id,
        kind="loan_granted" if granted else "loan_declined", ruleset=RULESET,
        face=face, bonus=PLAYER.listening, target=definition.target, total=total,
        owner_before=KEEPER.id, owner_after=PLAYER.id if granted else KEEPER.id,
    )


def settle(visit: Visit, command: Command, face: int) -> Visit:
    """Pure transition for an already authorized visit. No additional draw on validation."""
    if visit.receipt or command.world_id != visit.world_id or command.item_id != visit.item.id:
        raise ValueError("inapplicable command")
    event = check(command, visit.item.definition, face)
    item = replace(visit.item, owner=event.owner_after)
    return Visit(visit.world_id, item, Receipt(command, event))
