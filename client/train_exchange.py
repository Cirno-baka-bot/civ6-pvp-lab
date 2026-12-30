"""用已核对的本机模型作为起点，在计算虚拟机中训练固定阵地射击策略。"""
import argparse
import hashlib
from pathlib import Path

from client.train_volley import ROOT,_train
from client.vm_check import _SETUP
from client.volley_pack import verified_weights


def source(game: Path,baseline: Path,*,single: bool=False) -> bytes:
    weights=verified_weights(game,baseline)
    digest=hashlib.sha256(baseline.read_bytes()).hexdigest()
    files=[(ROOT/file).read_text(encoding="utf8") for file in ("code_probe.py","volley_fit.py","exchange_fit.py")]
    return "\n".join([_SETUP,*files,f"model=train_exchange({weights!r},64,160,single={single!r})",
                      f"model['single']={single!r}",
                      f"model['baseline_sha256']={digest!r}","""
model['guest']=dict(kernel=os.uname().release,uid=os.getuid(),cores=len(os.sched_getaffinity(0)),
    nice=os.nice(0),peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    seconds=round(time.monotonic()-start,4))
print(json.dumps(model))
"""]).encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("game","baseline","target"):
        parser.add_argument(arg,type=Path)
    parser.add_argument("--single",action="store_true")
    args=parser.parse_args()
    _train(source(args.game,args.baseline,single=args.single),args.target)
