"""构建和复盘 11 轮隔离试跑。只读游戏文件，不安装或启动客户端。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

from client import formation_pack,upgrade_pack,veteran_pack
from client.check_duo import inspect_long
from client.duel_pack import ROOT,_build_trial

REFERENCE=ROOT/"runs/PairDuel-59.zip"
REFERENCE_SHA="ce1f400195e985a70ca5cca9515fddc4415ca75978895dd3d658b1e21d9cbbe6"
V58_HEADER=b'local longTrial="2bc7e2b74665530554792e8c80bdf9553de5180cb6a7591d0012fe4ad90c3327"'
V57_HEADER=b'local longTrial="d7240c5dad3d1de89e91b5ab4d3985b8c7f2b854337100cddd5d7c81a25a9e29"'
V56_HEADER=b'local longTrial="773c607be57ca2cbbe13fb1792147f0de8f4e24dd52558f0e030acb813408767"'
V55_HEADER=b'local longTrial="0a3e5683a11ffd530fdd9ce5166f87ba7df6bd2b8a512d3f43be65bec91cb835"'
V54_HEADER=b'local longTrial="55d89a8db42410248f359ebbe7bba1ef9b4049cec7cb9b5892e5c3ff4fb39488"'
V53_HEADER=b'local longTrial="8856afd3f05b2eea7139c0e4ba92ac9f2ab8c45e0335f629de183905ecedd4be"'
V52_HEADER=b'local longTrial="6865490b6c2640af2b576993bee5ef9b24f34e94bec2f03c5ad233cd79c03242"'
V51_HEADER=b'local longTrial="0230e4b9d114f1aac3a7f74357aa8cee929ec78013ee2020c519f0711d96eab7"'
V50_HEADER=b'local longTrial="97efe392a7d47185db037bfd5a227c63fea7958da9045e7e57fb93d38d398b36"'
V49_HEADER=b'local longTrial="e57a9974aa591252696e365b3b9bb5324b490f6d72605742c277509d40fea662"'
V47_HEADER=b'local longTrial="d5c3d8da16037f2695463cdfcc20e08cd96b495a8e04a8923d6711e5b04a21f6"'
V46_HEADER=b'local longTrial="3bb75c3dcaa73c794ff6b6688b662f2a811981890d01de50afd7be79ef3e4f99"'
V45_HEADER=b'local longTrial="988713e34a0c038267afb59396552490e02c990d55c86db0280f36b2b96c3fe9"'
V44_HEADER=b'local longTrial="b65cfd7752a0759f32f460a6a486beb2ac4b33c605df3554512a36de64785706"'
V43_HEADER=b'local longTrial="fc32b76eea50488ac62b9a14cc31ddeaf4d3e8a4b6c624cc7b7c83c1f205be46"'
V42_HEADER=b'local longTrial="d7eb8db5bd576895e5b58c376df9360fd6b5bfce90e155ab98b1b9bf07ff1fd8"'
V41_HEADER=b'local longTrial="50ed245a4bcbc06ce7ef1ca6084186269b2d8938a080021cc916094296bd4bd5"'
V40_HEADER=b'local longTrial="d38f3f2e75658ea31f0c872687618a4e8eba3d2c6f377bb824236c6f68e63d8b"'
V39_HEADER=b'local longTrial="05e40093940507e1978f4d0c8b062b30639734548c26c73ed383b996fe20647f"'
V38_HEADER=b'local longTrial="5642d3c887b72d997adc30e72926104e1dcdefa9bf9d83a0f33f4bf2e8276605"'
V37_HEADER=b'local longTrial="7f2e0dc8b455c73e0ade05d24b5df46d7ba61d2157b8591878cd34be20d59d6b"'
V36_HEADER=b'local longTrial="86b9dd9b80b06f5ba5350230a582c35a3f067e54751ef41b12a2bf7afea29926"'
V34_HEADER=b'local longTrial="e6687ca8a26dff3b45eb6d5b17d18722b77871194d4fae833d793f974109467d"'
V33_HEADER=b'local longTrial="cd570abeb10057285bd5bac10956b420406bbf814ec9601bb25c2151f3b4ce5e"'
V32_HEADER=b'local longTrial="4fa0e5167e59488ccf4d34552e826eebf6f4626d80707c739d904a1414009235"'
V31_HEADER=b'local longTrial="3d0935ceb8de535078aae5cf0f877a9161651ee570e48a1d1d4668fe84b25c6b"'
V30_HEADER=b'local longTrial="3d537e4396ea05aee84bb55e54841774e8b3674f504ab1090d328c152b3f3043"'
V28_HEADER=b'local longTrial="84f500d94150dd117d5788e2cb0ab9abe0318f79766a5d9adac4fbd46555ad19"'
V26_HEADER=b'local longTrial="9945d4b2384f71c46384db0d17de842a53ab32364b6b1690a3d08fe461ca813f"'
PRIOR_HEADER=b'local longTrial="77de9d25bff1e5a5b66691eba7dc6e3375bad6d7f2f66f63abbe60b5722c46b5"'
BODY="PairTrial/PairTrial.lua"
CHANGE="PairTrial/PairTrialChange.lua"
STAGES=("setup","host","launch")


def _reference(header: bytes=b"") -> dict[str,bytes]:
    path,expected=REFERENCE,REFERENCE_SHA
    if header==PRIOR_HEADER:
        path=ROOT/"runs/PairDuel-24.zip"
        expected="d99c551edf4e13b57804c94de0b75bd496368bec2b537dfee1586f62361036bb"
    elif header==V26_HEADER:
        path=ROOT/"runs/PairDuel-26.zip"
        expected="9f7e709432cd64bbdfc607d8a60a31633fab364378c8a3ec3c3af0b3c376eaa6"
    elif header==V28_HEADER:
        path=ROOT/"runs/PairDuel-28.zip"
        expected="7a98f9c4fc55e11e01f8218cd8d642e559f513263348000d4f04a34bb11626a2"
    elif header==V30_HEADER:
        path=ROOT/"runs/PairDuel-30.zip"
        expected="c3c8a9e49850291079312a9c077f1e70e538d42d71d5d8c988d2ecf3dcff7b14"
    elif header==V31_HEADER:
        path=ROOT/"runs/PairDuel-31.zip"
        expected="564ed5e3a9aa6a9496960b24f84dd457782d627fa77f0509f803668566d60ca3"
    elif header==V32_HEADER:
        path=ROOT/"runs/PairDuel-32.zip"
        expected="067a7f2bf09b2770eb4383b329f6f4fce732cf4a8a5f48813707703b1225ea16"
    elif header==V33_HEADER:
        path=ROOT/"runs/PairDuel-33.zip"
        expected="a2bdeed31ce2070969d92dc1d74a9f5a9b7a9177788c4ce3eae3b12f274b32b6"
    elif header==V34_HEADER:
        path=ROOT/"runs/PairDuel-34.zip"
        expected="21437e23585d20368024b07eec5e77cd450a4e143d6608faaf87e0e47f9945ca"
    elif header==V36_HEADER:
        path=ROOT/"runs/PairDuel-36.zip"
        expected="dc5193957dc8acd967f518fe7ec7482e0c4a1ef3cd4bf8fc3d8d781002b70be8"
    elif header==V37_HEADER:
        path=ROOT/"runs/PairDuel-37.zip"
        expected="3c79c2518d2478ea8b9f2c10d980766efcfef163cf018f0ffe9cb6fb3e371155"
    elif header==V38_HEADER:
        path=ROOT/"runs/PairDuel-38.zip"
        expected="51bd42c3ffe33bd09ab83020dd3c8db80be331e5a570063b37425caf8c1e18ac"
    elif header==V39_HEADER:
        path=ROOT/"runs/PairDuel-39.zip"
        expected="248d23b743bb59a13dd30c54bc71572ba39ef699fbdd2281e44ce52a72e4d8e9"
    elif header==V40_HEADER:
        path=ROOT/"runs/PairDuel-40.zip"
        expected="0242534557107c3db9cb6bca7179a1cef1923003263e80c9bf69cf908bc5d136"
    elif header==V41_HEADER:
        path=ROOT/"runs/PairDuel-41.zip"
        expected="3b157d8971fda500b89fe36cf395c6f3d54e6778d9114a27dd5f416471f6ae4f"
    elif header==V42_HEADER:
        path=ROOT/"runs/PairDuel-42.zip"
        expected="f2b47dddc81de6ecd244c7f8f0f2f740e5a4da2bc2a282dcdcb4ac97e62be3b1"
    elif header==V43_HEADER:
        path=ROOT/"runs/PairDuel-43.zip"
        expected="cb37b8efb62f7a6c59ec311238ca943603a5972ba08635310624290a2cf10d08"
    elif header==V44_HEADER:
        path=ROOT/"runs/PairDuel-44.zip"
        expected="54e767a68787b2c1caa969c759583f96fd4a7dd902e400002f37a5c0e1af9553"
    elif header==V45_HEADER:
        path=ROOT/"runs/PairDuel-45.zip"
        expected="f3b9b41e810c58b3a5ff8303375399a105e4af0450aa65e694ae5eb5b77d832e"
    elif header==V46_HEADER:
        path=ROOT/"runs/PairDuel-46.zip"
        expected="000483267cd66074359f6ae5c280f3c0f1f81e09de334cc72d4fd0d5613a50a8"
    elif header==V47_HEADER:
        path=ROOT/"runs/PairDuel-47.zip"
        expected="eb19cb86cd0d4bf94ae58888d0842f22b932febd28ae8cc1976e256608a08052"
    elif header==V49_HEADER:
        path=ROOT/"runs/PairDuel-49.zip"
        expected="71ad42cc664e6c6a680460045f1f99e5650461bd16a3d779766ba41cd470c525"
    elif header==V50_HEADER:
        path=ROOT/"runs/PairDuel-50.zip"
        expected="a38d3146dbf41805b272c9f2526e0fa9774e3dc7e6e29d1dc2c5f2b9b733f56b"
    elif header==V51_HEADER:
        path=ROOT/"runs/PairDuel-51.zip"
        expected="42e5f2cf00af866fac75f30a2f01c17f12a53c89e49e4fadec74b953413b3b83"
    elif header==V52_HEADER:
        path=ROOT/"runs/PairDuel-52.zip"
        expected="a19c78ccf0508a8267bc4d196915dfde12725aa1244463b8eab45eac081323b8"
    elif header==V53_HEADER:
        path=ROOT/"runs/PairDuel-53.zip"
        expected="63b8bfb6e00947d5afe15867ada86885f2f3271dfb2d12056368df3b682157d5"
    elif header==V54_HEADER:
        path=ROOT/"runs/PairDuel-54.zip"
        expected="043df00bb35e83bf436205dea4872192b9ffe268e740dc746ee54628e7ff6a0c"
    elif header==V55_HEADER:
        path=ROOT/"runs/PairDuel-55.zip"
        expected="c189742d4561c552f225133e8d39b9002be967610a50b7a091e71d8a8677af2c"
    elif header==V56_HEADER:
        path=ROOT/"runs/PairDuel-56.zip"
        expected="a497639966e4f2ffd967738ec25cb683d5de9a5660b58434fc6a9f72b6ffa89b"
    elif header==V57_HEADER:
        path=ROOT/"runs/PairDuel-57.zip"
        expected="028703837d3cc282eb3190ba62fa0ec5290537e04c5d6d83c4da242de3e03f09"
    elif header==V58_HEADER:
        path=ROOT/"runs/PairDuel-58.zip"
        expected="67795b5c922a5d6eed20b7c45ba0e4056acea44a47bd0ff36d130fd59c057a63"
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise ValueError("unverified baseline")
    with zipfile.ZipFile(path) as z:
        return {name:z.read(name) for name in z.namelist()}


def verify_pilot(path: Path) -> None:
    """只允许轮数和对应会话摘要变化，比较解压后的全部内容。"""
    with zipfile.ZipFile(path) as z:
        with z.open(BODY) as script:
            original=_reference(script.readline(128).rstrip(b"\n"))
        if sorted(z.namelist())!=sorted(original):
            raise ValueError("unexpected pilot members")
        for name,data in original.items():
            info=z.getinfo(name)
            if info.file_size>len(data):
                raise ValueError("unexpected pilot length")
            if name!=BODY and z.read(info)!=data:
                raise ValueError("pilot component changed")
        header,_,body=z.read(BODY).partition(b"\n")
    digest=hashlib.sha256(body+b"\0"+original[CHANGE]).hexdigest()
    if header!=f'local longTrial="{digest}"'.encode():
        raise ValueError("pilot session digest changed")
    initial=original[BODY].partition(b"\n")[2]
    if (body.count(b"\ntrial.rounds=11\n")!=1 or
            body.replace(b"\ntrial.rounds=11\n",b"\ntrial.rounds=150\n")!=initial):
        raise ValueError("pilot policy or preset changed")


def build_pilot(game: Path,target: Path) -> None:
    _reference()
    _build_trial(game,target,None,formation_pack.verified(game),veteran_pack.verified(game),
                 upgrade_pack.verified(game),rounds=11)
    verify_pilot(target)


def check_pilot(lines: list[str],archive: Path) -> dict[str,object]:
    """验证新热座记录与完整试跑。来源保留为模拟或未核实。"""
    verify_pilot(archive)
    steps: list[str]=[]
    records: list[list[str]]=[]
    simulated=False
    for line in lines:
        if "SIMULATED_API_ONLY" in line:
            simulated=True
        events=re.findall(r"DUEL1\||PAIR[0-9]+\|",line)
        if not events:
            continue
        if len(events)!=1 or events[0] not in ("DUEL1|","PAIR5|"):
            raise ValueError("mixed protocols")
        event=events[0]
        value=line.partition(event)[2].strip()
        if event=="DUEL1|":
            if records or len(steps)>=len(STAGES) or value!=STAGES[len(steps)]:
                raise ValueError("unexpected menu step")
            steps.append(value)
        elif tuple(steps)!=STAGES:
            raise ValueError("missing menu launch")
        else:
            records.append(value.split("|"))
    audit=inspect_long(lines,archive)
    if (audit.first_turn!=1 or audit.rounds!=11 or audit.seat_snapshots!=22
            or audit.victory is not None or audit.unconfirmed is not None or audit.retention_pending):
        raise ValueError("pilot did not reach a clean 11-round cutoff")
    opening: list[dict[str,object]]=[]
    for seat in ("0","1"):
        first=[r for r in records if r[1:3]==["1",seat]]
        done=[r[4] for r in first if r[3]=="observed"]
        cities=[r for r in first if r[3]=="snapshot"]
        ids=[r for r in first if r[3]=="identity"]
        if len(ids)!=1 or len(cities)!=1 or done.count("found")!=1 or "build" not in done:
            raise ValueError("missing first city or production feedback")
        city=cities[0]
        opening.append(dict(seat=int(seat),civilization=ids[0][4],leader=ids[0][5],
                            city=int(city[4]),tech=city[6],civic=city[10],production=city[14],
                            observed=done))
    return dict(scope="isolated-startup-protocol",source="simulated" if simulated else "unverified",
                menu=steps,opening=opening,rounds=audit.rounds,hands=audit.seat_snapshots,
                confirmed=audit.total_observed,actions=audit.requests,training_eligible=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--build",type=Path,metavar="GAME")
    modes.add_argument("--check",type=Path,metavar="LOG")
    parser.add_argument("archive",type=Path)
    args=parser.parse_args()
    try:
        if args.build:
            build_pilot(args.build,args.archive)
            print(hashlib.sha256(args.archive.read_bytes()).hexdigest())
        else:
            print(json.dumps(check_pilot(args.check.read_text(encoding="utf-8-sig").splitlines(),
                                         args.archive),ensure_ascii=False,indent=2))
    except (ValueError,KeyError,OSError,zipfile.BadZipFile) as exc:
        parser.error(str(exc))
