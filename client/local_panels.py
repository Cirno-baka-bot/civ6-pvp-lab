"""在内存核对本机专用热座菜单。只读游戏、工坊和实验包，不安装或发布。"""
import argparse
import hashlib
from pathlib import Path

from client.duel_pack import verify
from client.first_trial import _reference

POPUP_SHA="55868b7342de4b549b1fb12db95f219fdae9788b236783c6f1fd509083d2e8df"


def _extend(source: str, original: Path) -> bytes:
    marker=f'include("{original.name}")'
    if source.count(marker)!=1:
        raise ValueError("expected a single local panel reference")
    native=original.read_text(encoding="utf-8-sig")
    return source.replace(marker,"do\n"+native+"\nend\n").encode()


def local_panels(game: Path) -> dict[str,bytes]:
    """对已核验的长局包生成同名加载所需内容。不得把本机菜单放入发布包。"""
    verify(game)
    ui=game/"Base/Assets/UI"
    toolkit=game.parent.parent/"workshop/content/289070/3804214074"
    popup=ui/"Popups/PlayerChange.lua"
    if hashlib.sha256(popup.read_bytes()).hexdigest()!=POPUP_SHA:
        raise ValueError("unexpected hotseat handoff panel")
    files={k.removeprefix("PairTrial/"):v for k,v in _reference().items()}
    manifest=files["PairTrial.modinfo"].decode()
    for key,panel in (
        ("PairDuelHostGame.lua",ui/"FrontEnd/Multiplayer/HostGame.lua"),
        ("PairDuelStagingRoom.lua",toolkit/"FrontEnd/UI/StagingRoom/StagingRoom.lua"),
        ("PairTrialChange.lua",popup),
    ):
        if manifest.count(key)!=3 or panel.name in files:
            raise ValueError("ambiguous panel mapping")
        files[panel.name]=_extend(files.pop(key).decode(),panel)
        manifest=manifest.replace(key,panel.name)
    files["PairTrial.modinfo"]=manifest.encode()
    return files


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    for name,expected in local_panels(args.game).items():
        actual=(args.folder/name).read_bytes()
        if actual.replace(b"\r\n",b"\n")!=expected:
            parser.error("panel mismatch "+name)
        print(name,hashlib.sha256(actual).hexdigest())
