"""在隔离计算客机拟合访问权重。留出地图只用于报告。"""
import argparse
import hashlib
import json
from pathlib import Path

from border_fit import Border
from border_history_fit import border_cases
from client import train_border,vm_check
from client.train_volley import _train
from code_probe import DLL_SHA256,MOD_DIGESTS

ROOT=vm_check.ROOT


def source(game: Path) -> bytes:
    base=train_border.verified(game,ROOT/"runs/border-01.json",ROOT/"runs/explore-02.json")
    data=train_border.fields(game,train_border.TRAIN)
    code=[(ROOT/name).read_text(encoding="utf8") for name in
          ("explore_fit.py","border_fit.py","border_history_fit.py")]
    finish="""
result=fit_history(data,base)
result["guest"]=dict(uid=os.getuid(),cores=len(os.sched_getaffinity(0)),nice=os.nice(0),
    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=round(time.monotonic()-start,4))
print(json.dumps(result))
"""
    return "\n".join([vm_check._SETUP,*code,"data="+repr(data),"base="+repr(base),finish]).encode()


def review(game: Path,path: Path) -> dict[str,dict[str,dict[str,dict[str,int]]]]:
    model=json.loads(path.read_bytes())
    if (model["scope"]!="border-history" or model["source_sha256"]!=hashlib.sha256(source(game)).hexdigest()
            or model["dll"]!=DLL_SHA256 or model["mods"]!=MOD_DIGESTS):
        raise ValueError("unexpected border training data")
    result: dict[str,dict[str,dict[str,dict[str,int]]]]={}
    for name,args in train_border.fields(game,train_border.HELD).items():
        field=Border(*args)
        result[name]={}
        for label in ("base","weights"):
            train_border.literal(model[label])
            result[name][label]=border_cases(field,model[label])
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    report=args.target.with_suffix(".review.json")
    if report.exists():
        raise FileExistsError(report)
    _train(source(args.game),args.target)
    result=review(args.game,args.target)
    with report.open("x",encoding="utf8") as stream:
        json.dump(result,stream,indent=2)
