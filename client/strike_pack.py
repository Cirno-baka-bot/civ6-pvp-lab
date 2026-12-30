"""从已验证的训练输出生成只读测试包。"""
import argparse
import json
from pathlib import Path
import zipfile

from code_probe import DLL_SHA256, MOD_DIGESTS, Q, verify_inputs
from strike_fit import bins, reference

ROOT = Path(__file__).resolve().parent


def module(support: list[int]) -> str:
    if (not isinstance(support, list) or len(support) != 24
            or any(type(i) is not int or not 0 <= i < 144 for i in support)):
        raise ValueError("invalid roll index")
    lines = ["local support={" + ",".join(map(str, support)) + "}",
             "local frequency={" + ",".join(map(str, reference())) + "}", "local damage={"]
    for d in range(-20, 21):
        hits = bins(d*Q)[0]
        lines.append(f"[{d}]=" + "{" + ",".join(map(str, hits)) + "},")
    lines.extend(["}", (ROOT / "strike.lua").read_text(encoding="utf8")])
    return "\n".join(lines)


def build(game: Path, model: Path, target: Path) -> None:
    verify_inputs(game)
    if target.resolve().parent != (ROOT.parent / "runs").resolve() or target.suffix != ".zip":
        raise ValueError("only workspace runs/*.zip")
    data = json.loads(model.read_text(encoding="utf8"))
    if data.get("dll") != DLL_SHA256 or data.get("mods") != MOD_DIGESTS:
        raise ValueError("different rules fingerprint")
    probe = (ROOT.parent / "seat_probe.lua").read_text(encoding="utf8")
    sample = (ROOT / "strike_sample.lua").read_text(encoding="utf8")
    script = ("local probe=(function()\n" + probe + "\nend)()\nlocal strike=(function()\n"
              + module(data["support"]) + "\nend)()\n" + sample)
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(ROOT / "StrikeCheck.modinfo", "StrikeCheck/StrikeCheck.modinfo")
        archive.writestr("StrikeCheck/StrikeCheck.lua", script)
        archive.writestr("StrikeCheck/StrikeCheck.xml", "<Context></Context>\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    build(args.game, args.model, args.target)
