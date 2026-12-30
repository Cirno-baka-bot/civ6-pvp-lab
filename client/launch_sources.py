"""只读本机热座界面回调，用固定版本在隔离测试环境检查启动顺序。"""
import hashlib
from pathlib import Path
import re


def launch_sources(game: Path) -> str:
    front=game/"Base/Assets/UI/FrontEnd"
    mp=front/"Multiplayer"
    toolkit=game.parent.parent/"workshop/content/289070/3804214074/FrontEnd/UI/StagingRoom/StagingRoom.lua"
    ready=("OnReadyButton","SetLocalReady")
    sources: list[str]=[]
    for file,digest,names in [
        (front/"MainMenu.lua","e3e4a92efe63d09c3ffefd49f1a8c09767751ea192395e5ffcec6552fdcfdce9",("OnHotSeat",)),
        (mp/"LobbyTypes.lua","7e6c96d412bbdae196e22b99b58d49d91fa57ae1585c1c49b28fabd19a84c167",
         ("ServerTypeForMPLobbyType","GameModeTypeForMPLobbyType")),
        (mp/"HostGame.lua","2b6c07e3ceebd07998b4912710d6417c1bdbeedafba6ad196de966b791b337a2",("OnConfirmClick","HostGame")),
        (front/"LoadScreen.lua","80d452b093e2afd019946b4eb6bac3081d41e8a8c2fc6f4d7a166ee9d7c87854",
         ("OnActivateButtonClicked","RegisterButtonCallbacks","OnLoadGameViewStateDone")),
        (mp/"StagingRoom.lua","e05b89a60e9d79cf2161e196cd0e0ce8e3a236443070359dc1cf9393c563133e",ready),
        (toolkit,"e11a262248d298d257a37c64d5588603d2381e4955fe1d3a688ea549475b1757",ready)]:
        raw=file.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError("changed hotseat callback source "+file.name)
        source=raw.decode("utf-8-sig").replace("\r\n","\n")
        blocks: list[str]=[]
        if file.name=="LobbyTypes.lua":
            definition,=re.findall(r"^MPLobbyTypes = \{.*?^\};",source,re.M|re.S)
            blocks.append(definition)
        for name in names:
            function,=re.findall(r"^function "+name+r"\(.*?^end[ \t]*$",source,re.M|re.S)
            blocks.append(re.sub(r"\s*:\s*(?:number|string|table|boolean)\b","",function))
        sources.append("\n".join(blocks))
    return "\n".join(sources[:4])+"\n--ROOM--\n"+"\n--ROOM--\n".join(sources[4:])
