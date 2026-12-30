"""从推荐图双席热座档只读核对使者，独立对照引擎发放、外交和生产表。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct

from client.live_summary import _verify_generation, _verify_modding, _verify_save
from production_probe import _rows, _rule, credit
from saves import read_match, unpack

Pair = tuple[int, int]
_ENTRIES = struct.Struct("<64i")
_HEADER = re.compile(rb"\x12\x00\x00\x00([\x00-\x04])\x00\x00\x00.{8}\x40\x00\x00\x00", re.S)
_PAIRS = tuple((s, minor) for s in range(2) for minor in range(2, 5))


def _tokens(data: bytes) -> dict[Pair, int]:
    """只核对两大文明和三城邦的第二组双向定点数。第一组可能滞后一回合。"""
    tables: dict[int, tuple[int, ...]] = {}
    for match in _HEADER.finditer(data):
        start = match.start()
        if (data[start+276:start+280] != struct.pack("<I", 64)
                or data[start+536:start+544] != struct.pack("<II", 5, 64)):
            continue
        seat = match[1][0]
        if seat in tables:
            raise ValueError("duplicate influence section")
        tables[seat] = _ENTRIES.unpack_from(data, start+280)
    if set(tables) != set(range(5)):
        raise ValueError("missing influence section")
    result: dict[Pair, int] = {}
    for s, minor in _PAIRS:
        raw = tables[s][minor]
        if raw < 0 or raw % 256 or tables[minor][s] != raw:
            raise ValueError("unmatched influence counters")
        result[s, minor] = raw // 256
    return result


def _history(folder: Path) -> list[dict[Pair, int]]:
    read_match(folder / "auto")
    history: list[dict[Pair, int]] = []
    for path in sorted((folder / "auto").glob("AutoSave_*.Civ6Save")):
        blob = path.read_bytes()
        _verify_save(blob, True)
        history.append(_tokens(unpack(blob)[1]))
    return history


def _check_counts(history: list[dict[Pair, int]], influence: list[dict[str, str]],
                  diplomacy: list[dict[str, str]]) -> int:
    """按回合和接收方核对，保留同回合连续派两名使者。"""
    given: Counter[tuple[int, int, int]] = Counter()
    for row in diplomacy:
        if row["Action"] == "Gave Influence":
            given[int(row["Game Turn"]),int(row["Initiator"]),int(row["Recipient"])] += 1
    expected: Counter[Pair] = Counter()
    changes: dict[int, Counter[Pair]] = {}
    previous = 0
    matched = 0
    for row in influence:
        t = int(row["Turn"])
        s, minor = int(row["Origin Civ"]), int(row["Destination Civ"])
        if t < previous or not 1 <= t <= len(history) or (s, minor) not in _PAIRS:
            raise ValueError("unexpected influence event")
        if row["Event"] == f"Token used by {s}":
            given[t,s,minor] -= 1
            expected[s,minor] += 1
            changes.setdefault(t, Counter())[s,minor] += 1
            matched += 1
        elif row["Event"] != f"Unique Bonus received by {s}":
            raise ValueError("unsupported influence event")
        if int(row["Total Tokens Given"]) != expected[s,minor]:
            raise ValueError("wrong running total")
        previous = t
    if not matched or any(given.values()):
        raise ValueError("diplomatic record mismatch")
    running: Counter[Pair] = Counter()
    for turn, saved in enumerate(history, 1):
        if saved != {key: running[key] for key in _PAIRS}:
            raise ValueError(f"unexpected influence at turn {turn}")
        if turn in changes:
            running.update(changes[turn])
    return matched


def _audit(folder: Path) -> dict[str, object]:
    lines = (folder / "Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if any("SIMULATED_API_ONLY" in line for line in lines):
        raise ValueError("fixture")
    _verify_generation(lines)
    _verify_modding((folder / "Modding.log").read_text(encoding="utf8",errors="replace"))
    if sum(s.split() == ["Map","Script:","SetStartBias","for","CIVILIZATION_BRUSSELS","2"]
           for s in lines) != 1:
        raise ValueError("city state identity changed")
    history = _history(folder)
    events = [s.split("PAIR5|")[1].split("|") for s in lines if s.startswith("PairTrial: PAIR5|")]
    if not events or events[0][:4] != ["1","1","0","session"] or any(
            int(row[0]) != i for i,row in enumerate(events,1)):
        raise ValueError("broken event sequence")
    if [int(r[1]) for r in events if r[2:] == ["0","start"]] != list(range(1,len(history)+1)):
        raise ValueError("wrong save series")
    diplomacy = _rows(folder / "DiplomacySummary.csv")
    grants = _check_counts(history, _rows(folder / "Game_Influence.csv"), diplomacy)
    war = [int(r["Game Turn"]) for r in diplomacy if r["Action"] == "At War"
           and {r["Initiator"],r["Recipient"]} == {"0","2"}]
    if len(history) < 26 or (war and min(war) <= 25):
        raise ValueError("requires peaceful opening with Brussels")
    queue = _rows(folder / "City_BuildQueue.csv")
    bonus = _rule()
    samples: list[dict[str, object]] = []
    for seat, city, name, t in ((0,65536,"ADDIS_ABABA",23),(0,131073,"MEKELE",23),
                                (1,65536,"BABYLON_STK",22)):
        snap, = [r for r in events if r[1:5] == [str(t),str(seat),"snapshot",str(city)]]
        item, progress, _, base = snap[-4:]
        before, after = [r for r in queue if r["City"] == "LOC_CITY_NAME_"+name
                         and r["Game Turn"] in (str(t),str(t+1))]
        count = history[t-1][seat,2]
        overflow = int(before["Overflow"].removesuffix(".0"))
        predicted = credit(item,city==65536,int(base),overflow,bonus if count else 0)
        if (item != "DISTRICT_CAMPUS" or after["Current Item"] != item
                or int(after["Game Turn"]) != t+1 or float(after["Production Added"]) != predicted
                or float(after["Current Production"]) != int(progress)+predicted):
            raise ValueError("unexplained campus production")
        samples.append(dict(turn=t,city=name,tokens=count,panel=int(base),overflow=overflow,
                            credited=predicted))
    return dict(saves=len(history),comparisons=len(history)*len(_PAIRS),grants=grants,
                first_war=min(war,default=None),campuses=samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(_audit(parser.parse_args().folder),indent=2))
