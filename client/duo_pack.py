"""在工作区打包会下令的双席短程试验，不部署到游戏。"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from client.opening_pack import CLIENT, ROOT, _policy_literal, _trial_literal, scenario
from client.strike_pack import module
from client.volley_pack import lua_module, paired_module, verified_weights
from client import train_advance, train_builder, train_cards, train_district, train_explore, train_strategy, train_support
from client import train_border,train_team,train_governor,session_rules,study,train_contact,contact_pack
from client import formation_pack,veteran_pack,upgrade_pack,train_rally
from code_probe import DLL_SHA256, MOD_DIGESTS


def scripts(first: dict[str, object], second: dict[str, object], edges: list[str],
            game_seed: int, map_seed: int, rounds: int, support: list[int]) -> tuple[str,str]:
    return _scripts(first,second,edges,game_seed,map_seed,rounds,support,None)


def _scripts(first: dict[str, object], second: dict[str, object], edges: list[str],
             game_seed: int, map_seed: int, rounds: int, support: list[int],
             ranged: list[float] | None, expansion: bool=False,
             cards: list[float] | None=None, builder: list[int] | None=None,
             districts: list[int] | None=None, campaign: list[int] | None=None,
             joint: list[float] | None=None,
             strategy: tuple[list[float],list[str]] | None=None, *, long_game: bool=False,
             choice_seed: int=0, explore: list[int] | None=None, border: list[int] | None=None,
             team: list[int] | None=None, governor: list[int] | None=None,
             shot_seat: int | None=None,contact: list[int] | None=None,duel: bool=False,
             formation: list[int] | None=None,veteran: str | None=None,
             upgrade: list[int] | None=None,rally: tuple[int,int] | None=None,
             mixed: str="") -> tuple[str,str]:
    if mixed and (shot_seat is not None or not duel or upgrade is None or not ranged or len(ranged)!=19):
        raise ValueError("mixed trial requires the full symmetric duel")
    if upgrade is not None and (not duel or not expansion):
        raise ValueError("upgrades require a duel with city budgets")
    if veteran is not None and not duel:
        raise ValueError("veteran requires verified duel")
    if formation is not None and (not duel or contact is None):
        raise ValueError("formation requires duel and contact models")
    if duel and not long_game:
        raise ValueError("duel preset requires the long trial")
    if contact is not None and (not long_game or joint is None):
        raise ValueError("contact order requires long trial with melee support")
    if shot_seat is not None and (type(shot_seat) is not int or shot_seat not in (0,1)
                                  or not long_game or ranged is None or len(ranged)!=19):
        raise ValueError("paired test requires a last-shot seat in a long trial")
    ranged_module=paired_module if shot_seat is not None else lua_module
    if governor is not None and not long_game:
        raise ValueError("governor trial requires long mode")
    if team is not None and explore is None:
        raise ValueError("team search requires exploration")
    if border is not None and explore is None:
        raise ValueError("border search requires exploration")
    if explore is not None and not long_game:
        raise ValueError("exploration requires long trial")
    if strategy is not None and campaign is None:
        raise ValueError("strategy requires campaign mode")
    if joint is not None and campaign is None:
        raise ValueError("support requires campaign mode")
    if campaign is not None and (not expansion or cards is None or ranged is None):
        raise ValueError("campaign requires expansion, cards and volley")
    if districts is not None and not expansion:
        raise ValueError("district trial requires expansion mode")
    if builder is not None and not expansion:
        raise ValueError("builder trial requires expansion mode")
    if cards is not None and not expansion:
        raise ValueError("policy trial requires expansion mode")
    if type(choice_seed) is not int or not 0<=choice_seed<2**31 or (choice_seed and not long_game):
        raise ValueError("choice seed requires long trial and a nonnegative 31-bit integer")
    if long_game:
        if type(rounds) is not int or not 11<=rounds<=150:
            raise ValueError("long trial supports 11 to 150 rounds")
        if any(item is None for item in (strategy,joint,builder,districts)):
            raise ValueError("long trial requires all controllers")
    elif ranged is not None and len(ranged)==19:
        raise ValueError("exchange trial requires long mode")
    elif type(rounds) is not int or not 1<=rounds<=10:
        raise ValueError("trial supports one to ten rounds")
    trial = _trial_literal(edges,game_seed,map_seed,0)
    change = f"local trialGame,trialMap={game_seed},{map_seed}\n" + (CLIENT/"duo_change.lua").read_text(encoding="utf8")
    body = "\n".join([
        "local trial=" + trial, f"trial.rounds={rounds}", "trial.campaign=true" if campaign is not None else "",
        f"trial.choice={choice_seed}" if long_game else "",
        *(["trial.reviewIdle=true","trial.government=true","trial.counsel=true"] if long_game else []),
        *(["trial.lastShot=true"] if ranged is not None and len(ranged)==19 else []),
        *([f"trial.shotSeat={shot_seat}"] if shot_seat is not None else []),
        *(["trial.study=true","trial.people=true"] if long_game else []),
        *(["trial.settler=true"] if long_game else []),
        *(["trial.instantFound=true"] if duel else []),
        "local policies={[0]="+_policy_literal(first)+",[1]="+_policy_literal(second)+"}"
        if strategy is None else "local policies={[0]={},[1]={}}",
        "local policy,decide",
        "local rank=(function()", (CLIENT/"opening_rank.lua").read_text(encoding="utf8"), "end)()",
        "local function makeDecide(policy)", (CLIENT/"opening_decide.lua").read_text(encoding="utf8"), "end",
        "local scout,allowed,openLand=(function()",
        "local exploreWeights="+(train_explore.literal(explore) if explore is not None else "nil"),
        "local teamWeights="+(train_explore.literal(team) if team is not None else "nil"),
        (CLIENT/"duo_scout.lua").read_text(encoding="utf8"), "end)()",
        "local joint",
        "local strike=(function()", module(support), "end)()",
        "local fight=(function()", (CLIENT/"duo_fight.lua").read_text(encoding="utf8"), "end)()",
        "joint=(function()\n"+train_support.module(joint)+"\nend)()" if joint is not None else "",
        "local volley=nil" if ranged is None else "local volley=(function()\n"+
        (mixed or "local mixedRank,mixedWeights=nil,nil\n")+ranged_module(ranged)+"\nend)()",
        (CLIENT/"trial_actions.lua").read_text(encoding="utf8"),
        "local veteran=(function()\n"+veteran_pack.module(veteran)+"\nend)()" if veteran else "local veteran=nil",
        "local rankContact=(function()\n"+train_contact.module(contact)+"\nend)()\n"+
        (formation_pack.module(formation) if formation is not None else "local rankPartial=nil\n")+
        "local orderedAttack=(function()\n"+(CLIENT/"duo_contact.lua").read_text(encoding="utf8")+"\nend)()"
        if contact is not None else "local orderedAttack=nil",
        "local checkSession=(function()\n"+session_rules.module()+"\nend)()" if long_game else "local checkSession=nil",
        "local duel=(function()\n"+(CLIENT/"duel_rules.lua").read_text(encoding="utf8")+"\nend)()"
        if duel else "local duel=nil",
        "local counsel=(function()\n"+(CLIENT/"duo_counsel.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game else "local counsel=nil",
        "local people=(function()\n"+(CLIENT/"duo_people.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game else "local people=nil",
        "local congress=(function()\n"+(CLIENT/"duo_congress.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game and duel else "local congress=nil",
        "local governors=(function()\n"+train_governor.literal(governor)+"\nlocal orderScore=(function()\n"+
        (CLIENT/"governor_order.lua").read_text(encoding="utf8")+"\nend)()\n"+
        (CLIENT/"duo_governor.lua").read_text(encoding="utf8")+"\nend)()"
        if governor is not None else "local governors=nil",
        "local government=(function()\n"+(CLIENT/"duo_government.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game else "local government=nil",
        "local borderWeights="+(train_border.literal(border) if border is not None else "nil"),
        "local pantheon=(function()\n"+(CLIENT/"duo_pantheon.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game else "local pantheon=nil",
        "local advance=(function()\n"+train_advance.rank(campaign)+"\nend)()"
        if campaign is not None else "local advance=nil",
        f"local rallyWeights={{{rally[0]},{rally[1]}}}" if rally else "local rallyWeights=nil",
        "local march=(function()\n"+(CLIENT/"duo_march.lua").read_text(encoding="utf8")+"\nend)()"
        if campaign is not None else "local march=nil",
        "local campaign=(function()\n"+(CLIENT/"duo_campaign.lua").read_text(encoding="utf8")+"\nend)()"
        if campaign is not None else "local campaign=nil",
        "local builder=(function()\n"+train_builder.module(builder)+"\nend)()" if builder is not None else "local builder=nil",
        "local districts=(function()\n"+train_district.module(districts)+"\nend)()"
        if districts is not None else "local districts=nil",
        "local cards=(function()\n"+train_cards.module(cards)+"\nend)()" if cards is not None else "local cards=nil",
        "local strategy=(function()\n"+train_strategy.module(*strategy)+"\nend)()"
        if strategy is not None else "local strategy=nil",
        "local study=(function()\n"+(CLIENT/"duo_study.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game else "local study=nil",
        "local settler=(function()\n"+(CLIENT/"settler_rank.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game else "local settler=nil",
        "local economy,productionSeeds=(function()\n"+(CLIENT/"duo_economy.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game and duel and upgrade is not None else "local economy=nil",
        "local empire=(function()\n"+(CLIENT/"duo_empire.lua").read_text(encoding="utf8")+"\nend)()"
        if expansion else "local empire=nil",
        "local upgrade=(function()\nlocal bestUpgrade=(function()\n"+upgrade_pack.module(upgrade)+
        "\nend)()\n"+(CLIENT/"duo_upgrade.lua").read_text(encoding="utf8")+"\nend)()"
        if upgrade is not None else "local upgrade=nil",
        "local _,sampleResources=(function()\n"+(CLIENT/"resource_view.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game and duel and upgrade is not None else "local sampleResources=nil",
        "local captureMemory=(function()\n"+(CLIENT/"seat_memory.lua").read_text(encoding="utf8")+"\nend)()"
        if long_game and duel and upgrade is not None else "local captureMemory=nil",
        (CLIENT/"duo_guest.lua").read_text(encoding="utf8")])
    if long_game:
        digest=hashlib.sha256((body+"\0"+change).encode()).hexdigest()
        body='local longTrial="'+digest+'"\n'+body
    else:
        body="local longTrial=nil\n"+body
    return body,change


def build(game: Path, model: Path, target: Path, game_seed: int, map_seed: int, rounds: int, strike: Path) -> None:
    _build(game,model,target,game_seed,map_seed,rounds,strike,None)


def _build(game: Path, model: Path, target: Path, game_seed: int, map_seed: int, rounds: int,
           strike: Path, volley: Path | None, expansion: bool=False, cards: Path | None=None,
           builder: Path | None=None, districts: Path | None=None, campaign: Path | None=None,
           joint: Path | None=None, strategy: Path | None=None, *, long_game: bool=False, choice_seed: int=0,
           explore: Path | None=None, border: Path | None=None, team: Path | None=None,
           governor: Path | None=None, exchange: Path | None=None, shot_seat: int | None=None,
           contact: tuple[Path,Path] | None=None,duel: bool=False,formation: list[int] | None=None,
           veteran: str | None=None,upgrade: list[int] | None=None) -> None:
    if team is not None and explore is None:
        raise ValueError("team search requires exploration")
    if target.suffix!=".zip" or target.resolve().parent!=(ROOT/"runs").resolve():
        raise ValueError("only runs/*.zip")
    if long_game:
        session_rules.verify(game)
        study.verify(game)
    first, edges = scenario(game,model,1)
    second, other = scenario(game,model,2)
    if edges!=other:
        raise ValueError("rules changed between seat configurations")
    combat = json.loads(strike.read_text(encoding="utf8"))
    if combat.get("dll")!=DLL_SHA256 or combat.get("mods")!=MOD_DIGESTS:
        raise ValueError("combat build mismatch")
    weights=verified_weights(game,volley) if volley else None
    if exchange is not None:
        from client.check_exchange import verified
        if not long_game or volley is None:
            raise ValueError("exchange requires a long trial and its baseline")
        weights=verified(game,volley,exchange)
        if len(weights)!=19:
            raise ValueError("only the last-shot candidate was qualified")
    mixed=""
    if duel and upgrade is not None and shot_seat is None:
        from client.mixed_pack import _module
        mixed=_module(game)
    policy_weights=train_cards.verified(game,cards) if cards is not None else None
    body,change = _scripts(first,second,edges,game_seed,map_seed,rounds,combat["support"],weights,expansion,
                           policy_weights,train_builder.verified(game,builder) if builder is not None else None,
                           train_district.verified(game,districts) if districts is not None else None,
                           train_advance.verified(game,campaign) if campaign is not None else None,
                           train_support.verified(game,joint) if joint is not None else None,
                           train_strategy.verified(game,strategy) if strategy is not None else None,
                           long_game=long_game,choice_seed=choice_seed,shot_seat=shot_seat,duel=duel,
                           formation=formation,veteran=veteran,upgrade=upgrade,mixed=mixed,
                           rally=train_rally.verified(game) if duel and upgrade is not None else None,
                           contact=contact_pack.verified(game,*contact) if contact else None,
                           explore=train_explore.verified(game,explore) if explore is not None else None,
                           team=train_team.verified(game,team,explore,True) if team and explore else None,
                           governor=train_governor.verified(game,governor) if governor is not None else None,
                           border=train_border.verified(game,border,explore) if border is not None else None)
    files={"PairTrial.modinfo":(CLIENT/"PairTrial.modinfo").read_bytes()}
    if duel:
        from client.duel_pack import frontend
        files=frontend(game,game_seed,map_seed)
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for name,raw in files.items():
            z.writestr("PairTrial/"+name,raw)
        z.writestr("PairTrial/PairTrial.xml","<Context></Context>\n")
        z.writestr("PairTrial/PairTrial.lua",body)
        z.writestr("PairTrial/PairTrialChange.lua",change)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("model",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--game-seed",type=int,required=True)
    parser.add_argument("--map-seed",type=int,required=True)
    parser.add_argument("--rounds",type=int,required=True)
    parser.add_argument("--long-game",action="store_true",help="完整控制器专用，11 到 150 轮，最长一小时")
    parser.add_argument("--choice-seed",type=int,default=0,help="长局万神殿探索序号，独立于地图和游戏种子")
    parser.add_argument("--explore",type=Path,help="长局陆地探路模型，限已核验版本")
    parser.add_argument("--border",type=Path,help="启用相邻边境宣战与交战后寻城，只供隔离双席测试")
    parser.add_argument("--strike",type=Path,required=True)
    parser.add_argument("--volley",type=Path,help="额外启用已核对的远程首击模型")
    parser.add_argument("--expansion",action="store_true",help="多城生产与开拓者试验，输出 PAIR2")
    parser.add_argument("--cards",type=Path,help="多城试验中启用免费换卡，输出 PAIR3")
    parser.add_argument("--builder",type=Path,help="在多城试验中启用建造者和陆地改良")
    parser.add_argument("--districts",type=Path,help="多城试验中启用区域选址和排产")
    parser.add_argument("--campaign",type=Path,help="双席进军、宣战和攻城试验，仅限隔离热座")
    parser.add_argument("--support",type=Path,help="在双席攻城试验中联合判断远程与近战目标")
    parser.add_argument("--strategy",type=Path,help="按本席解锁、剩余成本与现有部队联动科文和生产")
    args=parser.parse_args()
    _build(args.game,args.model,args.target,args.game_seed,args.map_seed,args.rounds,args.strike,args.volley,
           args.expansion,args.cards,args.builder,args.districts,args.campaign,args.support,args.strategy,
           long_game=args.long_game,choice_seed=args.choice_seed,explore=args.explore,border=args.border)
