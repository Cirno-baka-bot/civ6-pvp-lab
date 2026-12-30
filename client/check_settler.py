"""整图留出复验。新旧方法使用相同的起点、邻格顺序、地形和己方城市。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from client.train_explore import HELD,inputs
from client.check_team import EXTRA
from client.train_settler import ROOT,load,module
from settler_fit import Ground,Route,Step,LIMIT

HUGE=("DLC/Expansion2/Maps/EarthMaps/TSLWorldMapHuge_XP2.Civ6Map",)


def script(weights: list[int] | None) -> str:
    code=module(weights) if weights else (ROOT/"client/settler_rank.lua").read_text(encoding="utf8")
    return "local controller=(function()\n"+code+"\nend)()\n"+"""
local count=0
for line in io.lines() do
    local wanted=tonumber(line:match("^%d+"))
    local menu={}
    for row in line:gmatch(":([%d,]+)") do
        local values={}
        for n in row:gmatch("%d+") do values[#values+1]=tonumber(n) end
        local id=table.remove(values,1)
        assert(#values==7)
        menu[#menu+1]={id=id,factors=values}
    end
    assert(controller.select(menu).id==wanted)
    count=count+1
end
print(count)
"""


def compare(field: Ground,weights: list[int] | None,radius: int,program: Path) -> dict[str,object]:
    batch: list[str]=[]
    checks=0
    def flush() -> None:
        nonlocal checks
        if not batch:
            return
        result=subprocess.run(["texlua",str(program)],input="\n".join(batch)+"\n",text=True,
                              timeout=20,capture_output=True)
        if result.returncode or result.stdout.strip()!=str(len(batch)):
            raise ValueError("Lua decision mismatch "+result.stdout[-180:]+result.stderr[-180:])
        checks+=len(batch)
        batch.clear()
    def trace(now: int,options: list[Step],pick: int) -> None:
        batch.append(str(pick)+"".join(":"+",".join(map(str,(i,*v))) for i,v in options))
        if len(batch)>=8192:
            flush()
    rows: list[tuple[int,int,int]]=[]
    missed=0
    examples: dict[str,object]={}
    for i in sorted(field.land):
        for homes in field.origins(i):
            trial=Route(field,homes,radius)
            lower=trial.shortest()
            if lower is None:
                missed+=1
                continue
            old=trial.walk(None)
            new=trial.walk(weights,trace,search=weights is None)
            a,b=trial.cost(old),trial.cost(new)
            if min(a,b)<lower:
                raise ValueError("shorter than legal land graph")
            rows.append((lower,a,b))
            if a!=b:
                name="faster" if a>b else "slower"
                if name not in examples or abs(a-b)>examples[name]["margin"]:
                    examples[name]=dict(homes=homes,old=old,new=new,lower=lower,margin=abs(a-b))
    flush()
    if not rows:
        raise ValueError("empty evaluation")
    def stats(index: int) -> dict[str,int]:
        return dict(cost=sum(row[index] for row in rows),reached=sum(row[index]<=LIMIT for row in rows),
                    shortest=sum(row[index]==row[0] for row in rows))
    return dict(cases=len(rows),excluded=missed,old=stats(1),new=stats(2),checks=checks,examples=examples,
                faster=sum(a>b for _,a,b in rows),slower=sum(b>a for _,a,b in rows))


def run(game: Path,model: Path,out: Path,search: bool=False) -> None:
    if out.exists() or out.resolve().parent!=(ROOT/"runs").resolve() or out.suffix!=".json":
        raise ValueError("expected new runs/*.json")
    model_hash=hashlib.sha256(model.read_bytes()).hexdigest()
    weights=load(game,model)
    names=HELD+EXTRA
    if search:
        weights=None
        names+=HUGE
    files={n:hashlib.sha256((game/n).read_bytes()).hexdigest() for n in names}
    maps=inputs(game,names)
    report: dict[str,object]={}
    passed=True
    with TemporaryDirectory() as tmp:
        program=Path(tmp)/"check.lua"
        program.write_text(script(weights),encoding="utf8")
        for radius in (3,2):
            by_map={name:compare(Ground(*parts),weights,radius,program) for name,parts in maps.items()}
            for name,row in by_map.items():
                print(radius,name,row["cases"],row["old"],row["new"],row["faster"],row["slower"],flush=True)
            report[str(radius)]=by_map
            passed=(passed and all(r["old"]["reached"]<=r["new"]["reached"] for r in by_map.values())
                    and sum(r["old"]["cost"]-r["new"]["cost"] for r in by_map.values())>0)
    if (model_hash!=hashlib.sha256(model.read_bytes()).hexdigest()
            or any(hashlib.sha256((game/n).read_bytes()).hexdigest()!=v for n,v in files.items())):
        raise ValueError("input changed")
    data=dict(source_model_sha256=model_hash,policy="visible_path" if search else "linear",
              check_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              maps=files,results=report,passed=passed,games=0)
    with out.open("x",encoding="utf8") as f:
        json.dump(data,f,indent=2)
    print("passed",passed)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("game","model","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--search",action="store_true")
    args=parser.parse_args()
    run(args.game,args.model,args.out,args.search)
