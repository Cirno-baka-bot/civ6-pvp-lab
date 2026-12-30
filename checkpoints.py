"""把已提交的代码和本机实验数据配对保存。读取时只创建新分支和新目录。"""
import argparse
from collections.abc import Iterator
import hashlib
import json
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
VAULT=ROOT.parent/"pvp-lab-vault"


def label(name: str) -> str:
    if not re.fullmatch("[a-z0-9][a-z0-9_-]{0,47}",name):
        raise ValueError("名称仅接受小写字母、数字、下划线和连字符，首位必须为字母或数字")
    return name


def git(*args: str) -> str:
    return subprocess.run(["git",*args],cwd=ROOT,check=True,capture_output=True,
                          encoding="utf8").stdout.strip()


def files(root: Path) -> Iterator[str]:
    runs=root/"runs"
    for entry in sorted(runs.iterdir()):
        if entry.is_symlink() or entry.is_junction():
            continue
        if entry.is_file():
            if entry.suffix in {".json",".zip",".log"} and entry.name not in {"history-79.json","observer.json"}:
                yield entry.relative_to(root).as_posix()
        elif re.fullmatch(r"local-[0-9]+[a-z]",entry.name):
            for base,dirs,names in entry.walk():
                dirs[:]=sorted(d for d in dirs if d not in {"original","prev"}
                               and not (base/d).is_junction() and not (base/d).is_symlink())
                for name in sorted(names):
                    path=base/name
                    if path.is_symlink():
                        continue
                    if (path.suffix in {".csv",".log",".json",".lua",".png",".jpg",".html"}
                            or base.name=="auto" and re.fullmatch(r"AutoSave_\d+\.Civ6Save",name)):
                        yield path.relative_to(root).as_posix()


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def save(name: str) -> None:
    tag="save/"+label(name)
    if git("status","--porcelain") or git("tag","--list",tag):
        raise ValueError("请先提交源码改动，存档必须使用新名称")
    commit=git("rev-parse","HEAD")
    target=VAULT/name
    target.mkdir(parents=True,exist_ok=False)
    data=target/"artifacts.zip"
    with ZipFile(data,"x",ZIP_DEFLATED,compresslevel=1) as z:
        for key in files(ROOT):
            z.write(ROOT/key,key)
    with ZipFile(data) as z:
        if z.testzip() is not None or not z.namelist():
            raise ValueError("实验数据归档失败")
        for key in z.namelist():
            if hashlib.sha256(z.read(key)).hexdigest()!=digest(ROOT/key):
                raise ValueError("实验数据发生变化 "+key)
    if git("status","--porcelain") or git("rev-parse","HEAD")!=commit:
        raise ValueError("保存期间代码变化")
    git("tag","-a",tag,commit,"-m","配套实验数据 SHA256 "+digest(data))
    bundle=target/"source.bundle"
    git("bundle","create",str(bundle),"--all")
    git("bundle","verify",str(bundle))
    report={"commit":commit,"archive":digest(data),"bundle":digest(bundle)}
    (target/"manifest.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(tag,commit,target)


def _extract(z: ZipFile,key: str,dest: Path) -> None:
    payload=z.read(key)
    with dest.open("xb") as f:
        f.write(payload)
    if digest(dest)!=hashlib.sha256(payload).hexdigest():
        raise ValueError("恢复校验失败 "+key)
    stamp=datetime(*z.getinfo(key).date_time).timestamp()
    os.utime(dest,(stamp,stamp))


def restore(name: str,branch: str) -> None:
    folder=VAULT/label(name)
    target=ROOT.parent/("pvp-lab-"+label(branch))
    tag="refs/tags/save/"+name
    if target.exists() or git("branch","--list","lab/"+branch):
        raise ValueError("请用新的分支名，不会覆盖原目录")
    info=json.loads((folder/"manifest.json").read_text(encoding="utf8"))
    data=folder/"artifacts.zip"
    if (git("rev-parse",tag+"^{}")!=info["commit"] or digest(data)!=info["archive"]
            or git("tag","-l","save/"+name,"--format=%(contents:subject)")!="配套实验数据 SHA256 "+info["archive"]
            or digest(folder/"source.bundle")!=info["bundle"]):
        raise ValueError("存档校验失败")
    with ZipFile(data) as z:
        for key in z.namelist():
            if not key.startswith("runs/") or any(part in {"",".",".."} for part in key.split("/")) or "\\" in key or ":" in key:
                raise ValueError("归档路径不合法")
        git("worktree","add","-b","lab/"+branch,str(target),tag)
        for key in z.namelist():
            dest=target/key
            dest.parent.mkdir(parents=True,exist_ok=True)
            _extract(z,key,dest)
        print("lab/"+branch,target,len(z.namelist()))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    commands.add_parser("save").add_argument("name")
    load=commands.add_parser("restore")
    load.add_argument("name")
    load.add_argument("branch")
    args=parser.parse_args()
    if args.command=="save":
        save(args.name)
    else:
        restore(args.name,args.branch)
