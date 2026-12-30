"""只处理一份完整的 StrikeCheck 记录，拒绝拼接多个席位。"""
import argparse
import json
from pathlib import Path
import re

from research_path import Research, load


def options(tree: Research, log: str, goals: set[str]) -> dict[str, object]:
    if log.count("STRIKE1|") != 1 or not goals:
        raise ValueError("expected one diagnostic and at least one goal")
    record = log.split("STRIKE1|")[1].splitlines()
    if not record:
        raise ValueError("empty diagnostic")
    match = re.fullmatch(r"snapshot\|([0-9]+)\|([0-9]+)\|([^|]+)\|end", record[0])
    if not match:
        raise ValueError("missing, refused or incomplete snapshot")
    turn, seat, text = match.groups()
    completed: set[str] | None = None
    current: dict[str, str] = {}
    seen: set[str] = set()
    allowed: set[str] = set()
    queues: set[str] = set()
    for field in text.split(";"):
        tag, sep, payload = field.partition(":")
        if not sep:
            raise ValueError("malformed field")
        if tag == "D":
            done = payload.split(",") if payload else []
            if completed is not None or len(set(done)) != len(done):
                raise ValueError("duplicate history")
            completed = set(done)
        elif tag in ("T", "V"):
            name, active, enabled, progress, cost = payload.split(":")
            prefix = "TECH_" if tag == "T" else "CIVIC_"
            if (not name.startswith(prefix) or name not in tree.parents or name in seen
                    or active not in ("0", "1") or enabled not in ("0", "1")
                    or not all(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", n) for n in (progress, cost))):
                raise ValueError("invalid research field")
            seen.add(name)
            if active == "1":
                if tag in current:
                    raise ValueError("ambiguous current project")
                current[tag] = name
            if enabled == "1":
                allowed.add(name)
        elif tag in ("TQ", "VQ"):
            if tag in queues or (payload and not re.fullmatch(r"[0-9]+(?:,[0-9]+)*", payload)):
                raise ValueError("invalid queue")
            queues.add(tag)
        elif tag not in ("U", "C", "F", "M"):
            raise ValueError("unknown snapshot field")
    if completed is None or len(queues) != 2 or (completed & seen) - tree.dynamic:
        raise ValueError("inconsistent completed or queued research")
    return dict(turn=int(turn), seat=int(seat), current=current,
                remaining=len(tree.needed(goals, completed)),
                candidates=tree.next_options(goals, completed, allowed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("log", type=Path)
    parser.add_argument("goal", nargs="+")
    args = parser.parse_args()
    print(json.dumps(options(load(args.game), args.log.read_text(encoding="utf-8-sig"), set(args.goal))))
