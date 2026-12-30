"""核对本机热座所引用的简体中文标签、规则表和工坊覆盖，仅输出统计与缺项。"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
from xml.etree import ElementTree as ET

from client.live_summary import _verify_modding
from code_probe import MOD_DIGESTS, verify_inputs
from production_probe import DB

_LANG="zh_Hans_CN"
_FILE="LocalizedText - Loading "
_GPN="InGame/GreatPersonNames/GreatPersonNames.sql"
_SOURCES=("3475173328","3475004450","2673025199")
_TEXT=re.compile(r"\(\s*'((?:[^']|'')*)'\s*,\s*'zh_Hans_CN'\s*,\s*'((?:[^']|'')*)'\s*\)",re.S)
_PAIR=re.compile(r"\(\s*'((?:[^']|'')*)'\s*,\s*'((?:[^']|'')*)'\s*\)",re.S)


def _xml(catalog: dict[str,str],path: Path) -> None:
    for row in ET.parse(path).findall("./LocalizedText/*"):
        if row.tag=="Update":
            tag=row.find("Where")
            if tag is None or set(tag.attrib)!={"Tag"}:
                raise ValueError("unreviewed text update")
            key=tag.attrib["Tag"]
            if key in catalog:
                catalog[key]=row.findtext("Set/Text") or ""
        elif row.tag=="Delete" and set(row.attrib)=={"Tag"}:
            catalog.pop(row.attrib["Tag"],None)
        elif row.tag in ("Row","Replace"):
            if row.get("Language",row.get("language"))==_LANG:
                catalog[row.attrib["Tag"]]=row.findtext("Text") or ""
        else:
            raise ValueError(f"unreviewed text operation {path.name}")


def _literals(catalog: dict[str,str],path: Path,gpn: bool) -> int:
    # No SQL is executed. Only the reviewed string-literal forms are indexed.
    src="\n".join(s for s in path.read_text(encoding="utf-8-sig").splitlines()
                  if not s.strip().startswith("--"))
    if gpn:
        if "TeamPVPGPN" not in src or "AND Text = '号码菌'" not in src:
            raise ValueError("changed great person override")
        if catalog.get("LOC_GREAT_PERSON_INDIVIDUAL_IMHOTEPI_NAME")!="号码菌":
            return 0
        values=re.search(r"REPLACE INTO TeamPVPGPN\(Tag, Text\)\s+VALUES\s+(.+?);",src,re.S)
        if not values or _PAIR.sub("",values[1]).replace(",","").strip():
            raise ValueError("unreviewed great person names")
        pairs=_PAIR.findall(values[1])
    else:
        pairs=_TEXT.findall(src)
        if len(pairs)!=src.count("'zh_Hans_CN'"):
            raise ValueError("unreviewed language expression "+path.name)
    for tag,value in pairs:
        if tag.startswith("LOC_"):
            catalog[tag]=value.replace("''","'")
    return sum(tag.startswith("LOC_") for tag,_ in pairs)


def _sources(game: Path,log: str) -> tuple[dict[str,str],dict[str,object]]:
    _verify_modding(log)
    root=game.parents[1]/"workshop/content/289070"
    roots=[*(game/"DLC").iterdir(),*(root/i for i in MOD_DIGESTS)]
    with closing(sqlite3.connect(DB.with_name("DebugLocalization.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
        base=dict(db.execute("SELECT Tag,Text FROM LocalizedText WHERE Language=?",(_LANG,)))
    catalog=base.copy()
    counts: Counter[str]=Counter()
    missing: list[str]=[]
    actions=log.split("Map Script: ")[1].splitlines()
    strings=[i for i,line in enumerate(actions) if line.endswith(_FILE+"Stringtext.xml")]
    if (len(strings)!=3 or "Loading secretSocieties.sql" not in "\n".join(actions[strings[0]:strings[1]])
            or "InGameActionsUpdateText (UpdateText)" not in actions[strings[1]-2]
            or "Loading Monopolies.sql" not in "\n".join(actions[strings[1]:strings[2]])):
        raise ValueError("string source order not established")
    for i,line in enumerate(actions):
        if _FILE not in line:
            continue
        counts["requested"]+=1
        rel=line.split(_FILE,1)[1].strip()
        if not re.fullmatch(r"[a-zA-Z0-9_ ./()-]+",rel) or ".." in PurePosixPath(rel).parts or rel.startswith("/"):
            raise ValueError("unsafe relative path")
        if "en_US" in rel:
            counts["english_only"]+=1
            continue
        paths=[r/rel for r in roots if (r/rel).is_file()]
        if rel=="Stringtext.xml":
            paths=[root/_SOURCES[strings.index(i)]/rel]
        if not paths:
            missing.append(rel)
            continue
        if len(paths)!=1:
            raise ValueError("ambiguous "+rel)
        path,=paths
        if path.suffix==".xml":
            _xml(catalog,path)
            counts["xml"]+=1
        elif path.suffix==".sql":
            counts["sql_literals"]+=_literals(catalog,path,rel==_GPN)
            counts["sql"]+=1
        else:
            raise ValueError("unexpected text source")
    return catalog,dict(files=dict(counts),absent_files=missing,base=len(base),indexed=len(catalog),
                        overrides=sum(catalog[k]!=v for k,v in base.items() if k in catalog))


def _quote(name: str) -> str:
    return '"'+name.replace('"','""')+'"'


def _references(db: sqlite3.Connection,catalog: dict[str,str]) -> dict[str,object]:
    """统计所有实际单元格中以 LOC_ 开头的标签，不把空描述当作缺失翻译。"""
    tables: dict[str,dict[str,int]]={}
    missing: dict[str,set[str]]=defaultdict(set)
    keys: set[str]=set()
    for table, in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        columns=[r[1] for r in db.execute("PRAGMA table_info("+_quote(table)+")")]
        if not columns:
            continue
        query="SELECT "+",".join(map(_quote,columns))+" FROM "+_quote(table)
        tags: set[str]=set()
        for record in db.execute(query):
            for column,value in zip(columns,record,strict=True):
                if isinstance(value,str) and value.startswith("LOC_"):
                    tags.add(value)
                    if not catalog.get(value):
                        missing[value].add(table+"."+column)
        if tags:
            keys.update(tags)
            tables[table]=dict(total=len(tags),resolved=sum(bool(catalog.get(k)) for k in tags))
    return dict(tables=tables,total=len(keys),resolved=len(keys)-len(missing),
                missing={k:sorted(v) for k,v in sorted(missing.items())})


def _links(db: sqlite3.Connection,lines: list[str]) -> dict[str,object]:
    """按实机身份和招募回执列出直接效果、附加效果和第一层条件。"""
    players: dict[int,tuple[str,str]]={}
    people: set[str]=set()
    for line in lines:
        if not line.startswith("PairTrial: PAIR5|"):
            continue
        fields=line.split("|")
        if fields[4]=="identity":
            seat=int(fields[3])
            if seat in players or seat not in (0,1) or len(fields)!=7:
                raise ValueError("ambiguous seat")
            players[seat]=(fields[5],fields[6])
        elif fields[4:6]==["observed","recruit"]:
            people.add(fields[6])
    if set(players)!={0,1}:
        raise ValueError("missing seat identity")
    links: dict[str,list[str]]={}
    for civ,leader in players.values():
        for table,col,key in (("CivilizationTraits","CivilizationType",civ),("LeaderTraits","LeaderType",leader)):
            rows=db.execute(f"SELECT TraitType FROM {table} WHERE {col}=? ORDER BY TraitType",(key,)).fetchall()
            if not rows:
                raise ValueError("unrecognized civilization or leader")
            for trait, in rows:
                links[trait]=[m for m, in db.execute(
                    "SELECT ModifierId FROM TraitModifiers WHERE TraitType=? ORDER BY ModifierId",(trait,))]
    for person in sorted(people):
        for mode in ("Birth","Action"):
            links[person+"."+mode]=[m for m, in db.execute(
                f"SELECT ModifierId FROM GreatPersonIndividual{mode}Modifiers "
                "WHERE GreatPersonIndividualType=? ORDER BY ModifierId",(person,))]
    details: dict[str,dict[str,object]]={}
    pending={m for ids in links.values() for m in ids}
    while pending:
        mid=pending.pop()
        if mid in details:
            continue
        rule,=db.execute("SELECT ModifierType,CollectionType,EffectType,OwnerRequirementSetId,"
                         "SubjectRequirementSetId FROM Modifiers JOIN DynamicModifiers USING(ModifierType) "
                         "WHERE ModifierId=?",(mid,))
        args=dict(db.execute("SELECT Name,Value FROM ModifierArguments WHERE ModifierId=?",(mid,)))
        if "ModifierId" in args:
            pending.add(args["ModifierId"])
        checks: dict[str,list[tuple[object,...]]]={}
        for kind,key in zip(("owner","subject"),rule[3:],strict=True):
            if key:
                checks[kind]=db.execute(
                    "SELECT RequirementSetId,RequirementSetType,RequirementId,RequirementType,Inverse,Name,Value "
                    "FROM RequirementSets JOIN RequirementSetRequirements USING(RequirementSetId) "
                    "JOIN Requirements USING(RequirementId) LEFT JOIN RequirementArguments USING(RequirementId) "
                    "WHERE RequirementSetId=? ORDER BY RequirementId,Name",(key,)).fetchall()
        details[mid]=dict(rule=rule,arguments=args,checks=checks)
    return dict(players=players,links=links,details=dict(sorted(details.items())))


def _audit(game: Path,folder: Path) -> dict[str,object]:
    verify_inputs(game)
    catalog,sources=_sources(game,(folder/"Modding.log").read_text(encoding="utf8",errors="replace"))
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        refs=_references(db,catalog)
        match=_links(db,(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines())
        effects: dict[str,int]={}
        for table,col in (("Modifiers","ModifierType"),("Requirements","RequirementType"),
                          ("DynamicModifiers","EffectType")):
            effects[col]=db.execute(f"SELECT COUNT(DISTINCT {col}) FROM {table}").fetchone()[0]
        capabilities=db.execute("SELECT GameCapability FROM GameCapabilities "
                                "WHERE GameCapability='CAPABILITY_DIPLOMACY_DEALS'").fetchall()
    return dict(sources=sources,gameplay=refs,match=match,rule_kinds=effects,global_report_enabled=bool(capabilities),
                gameplay_sha256=hashlib.sha256(DB.read_bytes()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit(args.game,args.folder),indent=2))
