"""只读导出指定历史局的双席观战数据。原始存档及玩家身份不进入网页。"""

import argparse
import json
from pathlib import Path
import re
import sqlite3
import struct
import xml.etree.ElementTree as ET

from code_probe import MOD_DIGESTS, verify_inputs
from known_probe import _Tree, _players
from saves import LIMIT, unpack
from state_probe import _catalog, _groups, _objects, _parse

_CIVS = ("ENGLAND", "SCYTHIA", "POLAND", "GAUL", "RUSSIA", "MAYA")
_START = ("LONDON", "POKROVKA", "KRAKOW", "ADUATUCA", "ST_PETERSBURG", "NARANJO")
_PATH = Path(__file__).resolve().parent


def _cities(data: bytes, catalog: dict[int, str]) -> dict[tuple[int, int], str]:
    result: dict[tuple[int, int], str] = {}
    for seat, (start, end) in enumerate(zip(_groups(data, 15)[:6], _groups(data, 22)[:6], strict=True)):
        entries = list(_objects(data, start, end, 51, catalog))
        for (uid, p), stop in zip(entries, [x-12 for _, x in entries[1:]]+[end] if entries else [], strict=True):
            owner = struct.unpack_from("<I", data, p+8)[0]
            matches = list(re.finditer(rb"LOC_CITY_NAME_[A-Za-z0-9_]+", data[p:stop]))
            if owner != seat or len(matches) != 1:
                raise ValueError("无法唯一识别城市名或所属席位")
            tag = matches[0].group()
            if struct.unpack_from("<I", data, p+matches[0].start()-4)[0] != len(tag):
                raise ValueError("城名长度异常")
            result[seat, uid] = tag.decode("ascii")
    return result


def _tree(t: _Tree) -> dict[str, object]:
    return {"q": t.queue, "n": len(t.completed), "done": sorted(t.completed),
            "v": t.progress_q8[t.queue[0]] if t.queue else None,
            "boost": bool(t.queue and t.queue[0] in t.boosted)}


def _label_map(game: Path, loc: Path, keys: set[str]) -> dict[str, str]:
    tags = {k if k.startswith("LOC_") else "LOC_"+k+"_NAME": k for k in keys}
    db = sqlite3.connect(loc.resolve().as_uri()+"?mode=ro", uri=True)
    try:
        result = {tags[k]: v for k, v in db.execute(
            "select Tag, Text from LocalizedText where Language='zh_Hans_CN'") if k in tags}
    finally:
        db.close()
    files = sorted((game / "DLC").glob("*/Text/*.xml"))
    files.append(game.parents[1] / "workshop/content/289070/3475173328/Stringtext.xml")
    for file in files:
        if not any(k not in result for k in keys):
            break
        raw = file.read_bytes()
        if b"zh_Hans_CN" not in raw or not any(t.encode() in raw for t, k in tags.items() if k not in result):
            continue
        for el in ET.fromstring(raw).iter():
            tag = el.get("Tag")
            if tag in tags and el.get("Language") == "zh_Hans_CN" and el.findtext("Text"):
                result.setdefault(tags[tag], str(el.findtext("Text")))
    return {k: re.sub(r"\[[^]]+\]", "", v).split("|")[0] for k, v in result.items()}


def _collect(game: Path, folder: Path, loc: Path) -> dict[str, object]:
    verify_inputs(game)
    catalog = _catalog(game)
    paths = sorted(folder.glob("AutoSave_*.Civ6Save"))
    if len(paths) != 79:
        raise ValueError("只支持已核验的 79 份历史自动档")
    keys = {"CIVILIZATION_"+c for c in _CIVS}
    frames: list[dict[str, object]] = []
    kinds: dict[str, int] = {"": 0}
    previous: list[tuple[int, int, int, int, int]] = []
    origin: dict[int, str] = {}
    for n, path in enumerate(paths, 1):
        if path.name != f"AutoSave_{n:04d}.Civ6Save" or path.stat().st_size > LIMIT:
            raise ValueError("档号或大小不符")
        h, data = unpack(path.read_bytes())
        mods = {s.decode() for s in re.findall(rb"\x00([0-9]{9,11})\x00", h)}
        if (mods != set(MOD_DIGESTS) or b"RULESET_EXPANSION_2" not in h or b"GAMESPEED_ONLINE" not in h
                or any(("CIVILIZATION_"+c).encode() not in h for c in _CIVS)):
            raise ValueError("历史存档配置不匹配")
        state, players = _parse(data, catalog), _players(data, catalog)
        names = _cities(data, catalog)
        tiles: list[tuple[int, int, int, int, int]] = []
        edits: list[tuple[int, ...]] = []
        for j, tile in enumerate(state.tiles):
            district = state.districts.get(j)
            raw = (tile.terrain, tile.feature or "", tile.improvement or "", district.kind if district else "")
            t, f, m, d = (kinds.setdefault(k, len(kinds)) for k in raw)
            item = (t, f, m, d, tile.owner if tile.owner is not None else -1)
            tiles.append(item)
            if not previous or previous[j] != item:
                edits.append((j, *item))
        previous = tiles
        sides: list[dict[str, object]] = []
        for s in range(6):
            p = players[s]
            keys.update(p.tech.queue+p.civic.queue)
            keys.update(p.tech.completed | p.civic.completed)
            cities: list[dict[str, object]] = []
            for j, (seat, cid, pop) in state.cities.items():
                if s != seat:
                    continue
                label = names[s, cid]
                origin.setdefault(s, label)
                keys.add(label)
                prod = p.cities[cid]
                keys.update(prod.queue)
                value = prod.progress_q8[prod.queue[0]] if prod.queue else None
                cities.append({"at": j, "name": label, "pop": pop, "q": prod.queue, "v": value})
            if len(cities) != len(p.cities):
                raise ValueError("城市生产记录数不符")
            units = [[idx, u.kind, u.plot, u.damage] for (owner, idx), u in state.units.items() if owner == s]
            keys.update(u.kind for (owner, _), u in state.units.items() if owner == s)
            sides.append({"tech": _tree(p.tech), "civic": _tree(p.civic), "cities": cities, "units": units})
        frames.append({"s": sides, "map": edits})
    if any(origin[s] != "LOC_CITY_NAME_"+name for s, name in enumerate(_START)):
        raise ValueError("开局城名与六席映射不符")
    keys.update(k for k in kinds if k)
    labels = _label_map(game, loc, keys)
    labels.setdefault("DISTRICT_WONDER", "奇观")
    if keys-labels.keys():
        raise ValueError(f"中文名称缺失 {sorted(keys-labels.keys())}")
    return {"f": frames, "k": list(kinds), "names": labels, "civs": ["CIVILIZATION_"+c for c in _CIVS]}


def _render(archive: Path, out: Path) -> None:
    data = json.loads(archive.read_text(encoding="utf8"))
    _write_page(data, out, None)


def _write_page(data: dict[str, object], out: Path, evidence: dict[str, object] | None) -> None:
    template = (_PATH / "observer.template.html").read_text(encoding="utf8")
    if template.count("__HISTORY__") != 1 or template.count("__EVIDENCE__") != 1:
        raise ValueError("观战数据位置异常")
    if "__CARTOGRAPHY__" in template:
        template = template.replace("__CARTOGRAPHY__", (_PATH / "cartography.js").read_text("utf8"))
        icons = (_PATH / "runs/pictograms.json").read_text("utf8")
        json.loads(icons)
        template = template.replace("__ICONS__", icons.replace("<", "\\u003c"))
    for marker, payload in (("__EVIDENCE__", evidence), ("__HISTORY__", data)):
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        template = template.replace(marker, raw.replace("<", "\\u003c"))
    with out.open("x", encoding="utf8") as file:
        file.write(template)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--read", nargs=3, type=Path, metavar=("GAME", "SAVES", "LOC"))
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    if args.read:
        result = _collect(*args.read)
        with args.archive.open("x", encoding="utf8") as stream:
            json.dump(result, stream, ensure_ascii=False, separators=(",", ":"))
    if args.html:
        _render(args.archive, args.html)
