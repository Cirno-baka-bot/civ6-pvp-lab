"""创建独立的只读界面诊断包，拒绝覆盖已有目录。"""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def build(target: Path) -> None:
    """将既有席位查询函数和观测脚本打包到单个 UI 上下文。"""
    manifest = ROOT / "SeatLab.modinfo"
    files = [e.text for e in ET.parse(manifest).findall("./Files/File")]
    if files != ["SeatLab.xml", "SeatLab.lua"]:
        raise ValueError("Unexpected UI manifest")
    body = (ROOT.parent / "seat_probe.lua").read_text(encoding="utf8")
    observer = (ROOT / "observe.lua").read_text(encoding="utf8")
    script = "local probe=(function()\n" + body + "\nend)()\n" + observer
    target.mkdir(exist_ok=False)
    for source in (manifest, ROOT / "SeatLab.xml"):
        (target / source.name).write_bytes(source.read_bytes())
    (target / "SeatLab.lua").write_text(script, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    build(parser.parse_args().target)
