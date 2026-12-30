"""双战士局部对打。分别对照实机包在三项、四项首手菜单下用的权重。"""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

from client import contact_pack,formation_pack
from client.first_trial import BODY,V58_HEADER,_reference
from contact_fit import Setup,arena
import fast_contact as cpu
import gpu_contact as gpu


def _cases(start: int,options: int,count: int) -> list[Setup]:
    """同一留出段内，按首手可选攻击数量分组，两个血量范围等量。"""
    if start%4 or start<190000000 or options not in (3,4) or count%2 or not 2<=count<=gpu.MAX:
        raise ValueError("invalid holdout")
    cases=[arena(start+2*i+4-options) for i in range(count)]
    if any(4-int(case.absent>=0)!=options for case in cases):
        raise ValueError("unexpected attack menu")
    return cases


def _models(game: Path) -> dict[int,list[int]]:
    body=_reference(V58_HEADER)[BODY]
    base=contact_pack.verified(game,contact_pack.MODEL,contact_pack.REPORT)
    partial=formation_pack.verified(game)
    if contact_pack.embedded(body)!=base or formation_pack.embedded(body)!=partial:
        raise ValueError("pack and trained policies disagree")
    return {4:base,3:partial}


def _experiment(game: Path,log: gpu.Journal) -> None:
    models=_models(game)
    lookup=cpu.tables()
    with TemporaryDirectory() as tmp,gpu.Device(lookup) as dev:
        exe=cpu.compile_kernel(Path(tmp))
        log.record("ready",device=dev.name,models=models,table=hashlib.sha256(lookup).hexdigest(),
                   program=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   controller=hashlib.sha256(_reference(V58_HEADER)[BODY]).hexdigest())
        frozen: dict[int,list[int]]={}
        for options,old in models.items():
            result=gpu.train(dev,log,64,8192,initial=old)
            frozen[options]=result["weights"]
            log.record("freeze",options=options,weights=frozen[options],bouts=result["local_bouts"])
        for options,old in models.items():
            new=frozen[options]
            passed=True
            for start in (190000000,200000000):
                cases=_cases(start,options,65536)
                dev.upload(gpu.pack(cases))
                traces=dev.traces(new,old)
                expected,_=cpu.evaluate(exe,lookup,cases,new,old)
                if traces!=expected:
                    raise ValueError("different CPU and GPU actions or outcomes")
                score=gpu.score(traces)
                passed=passed and score["score"]-score["half95"]>0.5
                log.record("holdout",options=options,start=start,
                           trace=hashlib.sha256(traces).hexdigest(),**score)
            log.record("screen",options=options,passed=passed,deployed=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("journal",type=Path)
    args=parser.parse_args()
    with gpu.Journal(args.journal) as journal:
        _experiment(args.game,journal)
