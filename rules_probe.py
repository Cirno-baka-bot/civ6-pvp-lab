"""按本机游戏缓存核对历史档。只检查已列条件，不提供训练候选或结算。"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from observer import _collect, _label_map, _write_page
from saves import unpack


@dataclass(frozen=True)
class _Rule:
    parents: tuple[str, ...]
    trait: str | None = None
    population: int | None = None
    related: tuple[str, ...] = ()


def _leaders(header: bytes, civs: set[str]) -> dict[str, str]:
    """仅识别本批档头中相邻的领袖名与文明说明标签。"""
    pairs = re.findall(rb"LOC_(LEADER_[A-Z0-9_]+)_NAME\x00.{0,95}?"
                       rb"LOC_(CIVILIZATION_[A-Z0-9_]+)_DESCRIPTION\x00", header, re.S)
    found = {c.decode(): l.decode() for l, c in pairs}
    if len(found) != len(pairs) or found.keys() != civs:
        raise ValueError("档头领袖与文明字段缺失或重复")
    return found


def _check(rules: dict[str, _Rule], key: str, done: set[str], traits: set[str],
           population: int | None) -> tuple[str, ...]:
    """列出样本与表中直接条件的差异。空结果不代表可生产。"""
    if key not in rules:
        raise ValueError(f"缓存缺少项目 {key}")
    rule = rules[key]
    missing = [p for p in rule.parents if p not in done]
    if rule.trait and rule.trait not in traits:
        missing.append(rule.trait)
    if rule.population is not None and (population is None or population < rule.population):
        missing.append(f"人口<{rule.population}")
    return tuple(missing)


def _catalogue(db: sqlite3.Connection) -> dict[str, _Rule]:
    parents: dict[str, list[str]] = {k: [] for k, in db.execute(
        "SELECT TechnologyType FROM Technologies UNION ALL SELECT CivicType FROM Civics")}
    for key, parent in db.execute("SELECT Technology, PrereqTech FROM TechnologyPrereqs UNION ALL "
                                  "SELECT Civic, PrereqCivic FROM CivicPrereqs"):
        if key not in parents or parent not in parents:
            raise ValueError("研究前置引用不存在")
        parents[key].append(parent)
    rules = {key: _Rule(tuple(sorted(values))) for key, values in parents.items()}
    extra: dict[str, list[str]] = defaultdict(list)
    for key, item in db.execute("SELECT Building,PrereqBuilding FROM BuildingPrereqs UNION ALL "
                                "SELECT Unit,PrereqBuilding FROM Unit_BuildingPrereqs UNION ALL "
                                "SELECT ProjectType,PrereqProjectType FROM ProjectPrereqs"):
        extra[key].append(item)
    for key, tech, civic, trait, pop, district, resource, building in db.execute("""
        SELECT UnitType,PrereqTech,PrereqCivic,TraitType,PrereqPopulation,PrereqDistrict,
               StrategicResource,NULL FROM Units UNION ALL
        SELECT BuildingType,PrereqTech,PrereqCivic,TraitType,NULL,PrereqDistrict,NULL,NULL
               FROM Buildings UNION ALL
        SELECT DistrictType,PrereqTech,PrereqCivic,TraitType,NULL,NULL,NULL,NULL
               FROM Districts UNION ALL
        SELECT ProjectType,PrereqTech,PrereqCivic,NULL,NULL,PrereqDistrict,PrereqResource,
               RequiredBuilding FROM Projects"""):
        needs = tuple(k for k in (tech, civic) if k)
        if key in rules or not set(needs) <= parents.keys():
            raise ValueError(f"类型重复或研究前置缺失 {key}")
        related = tuple(k for k in (district, resource, building, *sorted(extra[key])) if k)
        rules[key] = _Rule(needs, trait, pop, related)
    return rules


def _traits(db: sqlite3.Connection, civ: str, leader: str) -> dict[str, list[dict[str, str | None]]]:
    if not db.execute("SELECT 1 FROM CivilizationLeaders WHERE CivilizationType=? AND LeaderType=?",
                      (civ, leader)).fetchone():
        raise ValueError("档头与 CivilizationLeaders 不符")
    result: dict[str, list[dict[str, str | None]]] = {}
    for trait, in db.execute("SELECT TraitType FROM CivilizationTraits WHERE CivilizationType=? "
                             "UNION SELECT TraitType FROM LeaderTraits WHERE LeaderType=?", (civ, leader)):
        result[trait] = [dict(row) for row in db.execute("""
            SELECT t.ModifierId, m.ModifierType, m.OwnerRequirementSetId, m.SubjectRequirementSetId,
                   a.Name, a.Value FROM TraitModifiers t JOIN Modifiers m USING(ModifierId)
                   LEFT JOIN ModifierArguments a USING(ModifierId)
                   WHERE t.TraitType=? ORDER BY t.ModifierId,a.Name""", (trait,))]
    return result


def _markers(db: sqlite3.Connection) -> None:
    checks: list[tuple[str, list[tuple[object, ...]]]] = [
        ("SELECT ModifierId,Value FROM ModifierArguments WHERE Name='Amount' AND ModifierId IN "
         "('TRAIT_EXTRALIGHTCAVALRY','TRAIT_EXTRASAKAHORSEARCHER') ORDER BY ModifierId",
         [("TRAIT_EXTRALIGHTCAVALRY", "0"), ("TRAIT_EXTRASAKAHORSEARCHER", "0")]),
        ("SELECT Cost,OuterDefenseHitPoints,OuterDefenseStrength FROM Buildings "
         "WHERE BuildingType='BUILDING_WALLS'", [(80, 50, 0)]),
        ("SELECT Cost FROM Districts WHERE DistrictType='DISTRICT_DAM'", [(54,)]),
        ("SELECT Cost,PrereqDistrict FROM Buildings WHERE BuildingType='BUILDING_GILDED_Shipyard'",
         [(250, "DISTRICT_HARBOR")]),
        ("SELECT EraScore FROM Moments WHERE MomentType IN ('MOMENT_PLAYER_MET_ALL_MAJORS',"
         "'MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD')", [(15,), (15,)]),
    ]
    for sql, expected in checks:
        if [tuple(row) for row in db.execute(sql)] != expected:
            raise ValueError(f"缓存与本轮 Mod 样例不一致 {sql}")


def _audit(game: Path, folder: Path, cache: Path, out: Path) -> None:
    loc, gameplay = cache / "DebugLocalization.sqlite", cache / "DebugGameplay.sqlite"
    history = _collect(game, folder, loc)
    civs = history["civs"]
    leaders: dict[str, str] = {}
    for path in sorted(folder.glob("AutoSave_*.Civ6Save")):
        header, _ = unpack(path.read_bytes())
        found = _leaders(header, set(civs))
        if leaders and found != leaders:
            raise ValueError(f"领袖变更 {path.name}")
        leaders = found
    with gameplay.open("rb") as stream:
        fingerprint = hashlib.file_digest(stream, "sha256").hexdigest()
    with closing(sqlite3.connect(gameplay.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        _markers(db)
        rules = _catalogue(db)
        traits = {c: _traits(db, c, leaders[c]) for c in civs}
        replacements = dict(db.execute("SELECT CivUniqueDistrictType,ReplacesDistrictType FROM DistrictReplaces "
                                       "UNION ALL SELECT CivUniqueUnitType,ReplacesUnitType FROM UnitReplaces "
                                       "UNION ALL SELECT CivUniqueBuildingType,ReplacesBuildingType FROM BuildingReplaces"))
    counts: Counter[str] = Counter()
    observed: set[str] = set()
    for key, rule in rules.items():
        category = key.partition("_")[0]
        counts[category] += 1
        if category in {"TECH", "CIVIC"}:
            counts[category+"_edges"] += len(rule.parents)
    for t, frame in enumerate(history["f"], 1):
        for civ, player in zip(civs, frame["s"], strict=True):
            own = set(traits[civ])
            done = set(player["tech"]["done"] + player["civic"]["done"])
            if not done <= rules.keys():
                raise ValueError("存档包含缓存未定义的研究")
            for tree in ("tech", "civic"):
                for key in player[tree]["q"][:1]:
                    missing = _check(rules, key, done, own, None)
                    if missing:
                        raise ValueError(f"第 {t} 档 {civ} {key} 与直接前置不符 {missing}")
                    counts[tree+"_heads"] += 1
                    observed.add(key)
            for city in player["cities"]:
                counts["cities"] += 1
                if not city["q"]:
                    counts["empty"] += 1
                for index, key in enumerate(city["q"]):
                    missing = _check(rules, key, done, own, city["pop"])
                    if missing:
                        raise ValueError(f"第 {t} 档 {civ} {city['name']} {key} 与表不符 {missing}")
                    counts["heads" if index == 0 else "tails"] += 1
                    counts["trait"] += int(bool(rules[key].trait))
                    counts["population"] += int(rules[key].population is not None)
                    counts["research_required"] += int(bool(rules[key].parents))
                    observed.add(key)
    names = set(leaders.values())
    for key in observed:
        names.update(rules[key].related + rules[key].parents)
        if key in replacements:
            names.add(replacements[key])
    labels = _label_map(game, loc, names)
    if names - labels.keys():
        raise ValueError(f"缺少本机名称 {names - labels.keys()}")
    evidence: dict[str, object] = {"leaders": [labels[leaders[c]] for c in civs], "names": labels,
                "rules": {k: asdict(rules[k]) for k in sorted(observed)},
                "replaces": {k: v for k, v in replacements.items() if k in observed}}
    with gameplay.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != fingerprint:
            raise ValueError("核对期间缓存变动")
    out.mkdir(exist_ok=False)
    with (out / "audit.json").open("x", encoding="utf8") as stream:
        json.dump({"gameplay_sha256": fingerprint, "counts": counts, "leaders": leaders,
                   "direct_traits": traits, "evidence": evidence}, stream, ensure_ascii=False, indent=2)
    print(dict(counts))
    _write_page(history, out / "列国纪.html", evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for param in ("game", "saves", "cache", "out"):
        parser.add_argument(param, type=Path)
    args = parser.parse_args()
    _audit(args.game, args.saves, args.cache, args.out)
