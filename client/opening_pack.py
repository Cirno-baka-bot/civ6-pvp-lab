"""组装隔离测试机限定的开局包。只写工作区，不安装。"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from random import Random
import re
import zipfile

from client.train_opening import ROOT, inputs
from code_probe import DLL_SHA256, MOD_DIGESTS
from research_path import load

CLIENT = ROOT / "client"


def scenario(game: Path, model: Path, run: int) -> tuple[dict[str, object], list[str]]:
    paths, source = inputs(game)
    data = json.loads(model.read_text(encoding="utf8"))
    if (data["source_sha256"] != hashlib.sha256(source).hexdigest() or data["dll"] != DLL_SHA256
            or data["mods"] != MOD_DIGESTS or data["scope"] != "research-order-only"):
        raise ValueError("training inputs changed")
    weights = data["weights"]
    if (not isinstance(weights,list) or len(weights)!=8 or any(
            type(w) not in (int,float) or not math.isfinite(w) or abs(w)>100 for w in weights)):
        raise ValueError("invalid weights")
    rng = Random(run)
    policy: dict[str, object] = {"weights": weights, "draw": rng.randrange(2**30)}
    for domain in ("tech", "civic"):
        pool = sorted(k for k in paths if k.startswith(domain.upper()+"_"))
        policy[domain] = sorted(rng.sample(pool,6))
    graph = load(game)
    edges = sorted(x+">"+y for x,v in graph.parents.items() for y in v)
    return policy, edges


def _policy_literal(policy: dict[str, object]) -> str:
    values = [f"{key}=" + json.dumps(policy[key],allow_nan=False).replace("[","{").replace("]","}")
              for key in ("weights","tech","civic","draw")]
    return "{" + ",".join(values) + "}"


def _trial_literal(edges: list[str], game_seed: int, map_seed: int, seat: int) -> str:
    if (any(type(i) is not int or not 0<i<2**31 for i in (game_seed,map_seed))
            or type(seat) is not int or seat not in (0,1)):
        raise ValueError("invalid isolated trial identifiers")
    if any(not re.fullmatch(r"[A-Z0-9_]+>[A-Z0-9_]+", edge) for edge in edges):
        raise ValueError("malformed edge")
    return "{" + f"game={game_seed},map={map_seed},seat={seat},edges=" + json.dumps(",".join(edges)) + "}"


def script(policy: dict[str, object], edges: list[str], game_seed: int, map_seed: int, seat: int) -> str:
    return "\n".join([
        "local policy=" + _policy_literal(policy),
        "local trial=" + _trial_literal(edges,game_seed,map_seed,seat),
        "local rank=(function()", (CLIENT/"opening_rank.lua").read_text(encoding="utf8"), "end)()",
        "local decide=(function()", (CLIENT/"opening_decide.lua").read_text(encoding="utf8"), "end)()",
        (CLIENT/"trial_actions.lua").read_text(encoding="utf8"),
        (CLIENT/"opening_guest.lua").read_text(encoding="utf8")])


def build(game: Path, model: Path, target: Path, game_seed: int, map_seed: int, seat: int, run: int) -> None:
    if target.suffix!=".zip" or target.resolve().parent != (ROOT/"runs").resolve():
        raise ValueError("only new runs/*.zip accepted")
    policy, edges = scenario(game, model, run)
    body = script(policy,edges,game_seed,map_seed,seat)
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(CLIENT/"OpeningTrial.modinfo", "OpeningTrial/OpeningTrial.modinfo")
        archive.writestr("OpeningTrial/OpeningTrial.xml","<Context></Context>\n")
        archive.writestr("OpeningTrial/OpeningTrial.lua",body)
    print(json.dumps(policy))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--game-seed", type=int, required=True)
    parser.add_argument("--map-seed", type=int, required=True)
    parser.add_argument("--seat", type=int, required=True)
    parser.add_argument("--run", type=int, required=True)
    args = parser.parse_args()
    build(args.game,args.model,args.target,args.game_seed,args.map_seed,args.seat,args.run)
