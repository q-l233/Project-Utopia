"""Only a local test driver. Each invocation creates a fresh synthetic visit."""
import argparse
import json
import sys

from core import Room, reject

PRINCIPAL = "reader"
REQUEST = {
    "world_id": "archive", "request_id": "r1", "expected_version": 0,
    "actor_id": "lin", "action": "borrow", "item_id": "cylinder-7",
}


def demo(room):
    before = room.view(PRINCIPAL)
    illegal = room.submit(PRINCIPAL, REQUEST | {"actor_id": "mo"})
    after_illegal = room.view(PRINCIPAL)
    committed = room.submit(PRINCIPAL, REQUEST)
    retry = room.submit(PRINCIPAL, REQUEST)
    return {
        "before": before, "illegal": illegal, "after_illegal": after_illegal,
        "committed": committed, "retry": retry, "after": room.view(PRINCIPAL),
    }


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def handle(room, line):
    line = line.removesuffix("\n")
    try:
        if len(line) > 4096:
            return reject("invalid_request")
        body = json.loads(line, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return reject("invalid_request")
    if body == {"query": "view"}:
        return room.view(PRINCIPAL)
    return room.submit(PRINCIPAL, body)


def main():
    parser = argparse.ArgumentParser(description="回声馆 · 单次来访的本地实验")
    parser.add_argument("--face", type=int, choices=range(1, 21), help="实验固定骰面，默认随机")
    parser.add_argument("--stream", action="store_true", help="逐行读取 JSON，进程内保留一次来访")
    args = parser.parse_args()
    room = Room("archive") if args.face is None else Room("archive", lambda: args.face)
    if args.stream:
        for line in sys.stdin:
            print(json.dumps(handle(room, line), ensure_ascii=False), flush=True)
    else:
        print(json.dumps(demo(room), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
