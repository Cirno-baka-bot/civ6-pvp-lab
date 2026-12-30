"""从已审查的本机文件读取研究前置，规划器只过滤界面允许的项目。"""
import argparse
from dataclasses import dataclass
from graphlib import TopologicalSorter
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from code_probe import verify_inputs


@dataclass(frozen=True)
class Research:
    parents: dict[str, frozenset[str]]
    dynamic: frozenset[str]

    def needed(self, goals: set[str], done: set[str]) -> set[str]:
        """收集尚未满足的固定前置，已完成的赠送科技不用补前置。"""
        if not (goals | done) <= self.parents.keys():
            raise ValueError("unknown research")
        pending = list(goals - done)
        seen: set[str] = set()
        while pending:
            name = pending.pop()
            if name in self.dynamic:
                raise ValueError("requires runtime prerequisites")
            if name not in seen:
                seen.add(name)
                pending.extend(self.parents[name] - done)
        return seen

    def next_options(self, goals: set[str], done: set[str], allowed: set[str]) -> list[str]:
        """返回通向目标的候选，不代替游戏的可选性判断。"""
        if not allowed <= self.parents.keys():
            raise ValueError("unknown candidate")
        remaining = self.needed(goals, done)
        return sorted(name for name in remaining & allowed if self.parents[name] <= done)


def mod_edges(folder: Path, edges: set[tuple[str, str]]) -> None:
    """只解析两个核对过的前置变化，绝不执行第三方 SQL。"""
    update = (folder / "KublaiKhan_Vietnam.sql").read_text(encoding="utf-8-sig")
    delete = (folder / "updataFourMonth.sql").read_text(encoding="utf-8-sig")
    replacements = re.findall(
        r'(?m)^UPDATE TechnologyPrereqs SET PrereqTech="(TECH_\w+)" WHERE Technology="(TECH_\w+)"'
        r' and\s+PrereqTech="(TECH_\w+)";', update)
    removals = re.findall(
        r"""(?m)^DELETE FROM TechnologyPrereqs WHERE Technology='(TECH_\w+)' and PrereqTech="(TECH_\w+)";""",
        delete)
    if len(replacements) != 1 or len(removals) != 1:
        raise ValueError("unexpected research edits")
    new, child, old = replacements[0]
    if (child, old) not in edges or (child, new) in edges or removals[0] not in edges:
        raise ValueError("mod preconditions not met")
    edges.remove((child, old))
    edges.add((child, new))
    edges.remove(removals[0])


def load(game: Path) -> Research:
    verify_inputs(game)
    base = game / "Base/Assets/Gameplay/Data"
    xp = game / "DLC/Expansion2/Data"
    changes = ET.parse(xp / "Expansion2_RemoveData.xml")
    graph: dict[str, frozenset[str]] = {}
    random: set[str] = set()
    for table, key, parent, count, links in (
        ("Technologies", "Technology", "PrereqTech", 77, 94),
        ("Civics", "Civic", "PrereqCivic", 61, 80),
    ):
        names: set[str] = set()
        edges: set[tuple[str, str]] = set()
        for part, doc in enumerate([ET.parse(base / f"{table}.xml"), changes,
                                    ET.parse(xp / f"Expansion1_{table}.xml"),
                                    ET.parse(xp / f"Expansion2_{table}.xml")]):
            if part == 1:
                removed = {r.attrib["Type"] for r in doc.findall("./Types/Delete")} & names
                names -= removed
                edges = {(x, y) for x, y in edges if x not in removed and y not in removed}
            for row in doc.findall(f"./{table}/*"):
                if row.tag == "Update" and row.find(f"./Set/{key}Type") is None:
                    patch = row.find("Set")
                    if patch is not None and key+"Type" not in patch.attrib:
                        continue
                if row.tag != "Row" or row.attrib[key+"Type"] in names:
                    raise ValueError(f"unsupported {table} edit")
                names.add(row.attrib[key+"Type"])
            for row in doc.findall(f"./{key}Prereqs/*"):
                edge = (row.attrib[key], row.attrib[parent])
                if row.tag == "Delete" and edge in edges:
                    edges.remove(edge)
                elif row.tag == "Row" and edge not in edges:
                    edges.add(edge)
                else:
                    raise ValueError(f"unexpected edge {edge}")
            for row in doc.findall(f"./{table}_XP2/Row"):
                if row.get("RandomPrereqs") == "true" or row.get("HiddenUntilPrereqComplete") == "true":
                    random.add(row.attrib[key+"Type"])
        if key == "Technology":
            mod_edges(game.parent.parent / "workshop/content/289070/3475004450", edges)
        if (len(names), len(edges)) != (count, links) or any(
                x not in names or y not in names for x, y in edges):
            raise ValueError(f"unexpected {table} graph: {len(names)} nodes, {len(edges)} edges")
        graph.update({name: frozenset(y for x, y in edges if x == name) for name in names})
    if not random <= graph.keys() or len(random) != 14:
        raise ValueError("unverified dynamic nodes")
    tuple(TopologicalSorter(graph).static_order())
    return Research(graph, frozenset(random))


def audit(tree: Research) -> dict[str, int]:
    """逐个目标从空集合开始，输入静态可选集，核验可达性。"""
    fixed = set(tree.parents) - tree.dynamic
    steps = 0
    for target in sorted(fixed):
        done: set[str] = set()
        required = tree.needed({target}, done)
        while target not in done:
            allowed = {k for k in fixed - done if tree.parents[k] <= done}
            options = tree.next_options({target}, done, allowed)
            if not options or tree.next_options({target}, done, set()):
                raise ValueError(f"invalid frontier for {target}")
            done.add(options[0])
            steps += 1
        if done != required:
            raise ValueError(f"extra research for {target}")
    return dict(fixed=len(fixed), dynamic=len(tree.dynamic), steps=steps,
                edges=sum(map(len, tree.parents.values())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    args = parser.parse_args()
    tree = load(args.game)
    print(json.dumps(audit(tree)))
    for name in ("TECH_CELESTIAL_NAVIGATION", "TECH_ADVANCED_BALLISTICS"):
        print(name, sorted(tree.parents[name]))
