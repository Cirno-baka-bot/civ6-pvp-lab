"""本机 XP2 静态分析的数值复核。仅用合成输入，不读取对局或调用游戏。"""

import argparse
from collections import Counter
import hashlib
from itertools import accumulate
import math
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

DLL_SHA256 = "4de40abf7c739f53c1f3f825863ace84dc220e5a42d87620e56fceaf3fbd4dc8"
WORD = 65536
Q = 256
MOD_DIGESTS = {
    "3344571433": "c5941152f6be92f62418223f49614fa224b401696bdf46c410ea190fea3233e8",
    "3475004450": "052d9df480e46e05935c885c6239580e39f2c2a69eb695ef5ca4d1d6b0614986",
    "3475173328": "80d13396153d724cb980b4fd44c0947d9d5586df8cae4471ef6d00efab86adf2",
    "2673025199": "cde1e8b3a8433aee3eb609230b07ef10196585e403c41317d515936fa3274d47",
    "3804214074": "3a12cb179bcc4fc83d47c106b295da7888ac4c21ba08b69dade50d4e95961af1",
    "3259466135": "2eef18b96ffcafc5d52a08be1c3be188a82ff8d3d4e8d9284d8afe2922dfa1fc",
}


def mod_digest(folder: Path) -> str:
    """按相对路径和文件内容固定本轮脚本快照，不执行第三方代码。"""
    suffixes = {".modinfo", ".lua", ".sql", ".xml"}
    files = sorted(p for p in folder.rglob("*") if p.suffix.lower() in suffixes and p.is_file())
    if not files:
        raise ValueError(f"没有找到 Mod 文件：{folder.name}")
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(folder).as_posix().encode("utf-8") + b"\0")
        with path.open("rb") as file:
            digest.update(hashlib.file_digest(file, "sha256").digest())
    return digest.hexdigest()


def verify_build(binary: Path) -> None:
    """版本不一致时拒绝沿用本次 DLL 分析结论。"""
    with binary.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != DLL_SHA256:
            raise ValueError("DLL 已变化，请重新检查代码路径")


def verify_inputs(root: Path) -> None:
    """核对基础 XML 样例参数。不能代替 Mod 加载后的完整数据库。"""
    verify_build(root / "DLC/Expansion2/Binaries/Win64/GameCore_XP2_FinalRelease.dll")
    workshop = root.parent.parent / "workshop/content/289070"
    for mod, expected_digest in MOD_DIGESTS.items():
        if mod_digest(workshop / mod) != expected_digest:
            raise ValueError(f"Mod {mod} 脚本已变化，请复核后再使用本轮结论")
    data = root / "Base/Assets/Gameplay/Data"
    parameters = ET.parse(data / "GlobalParameters.xml")
    expected = {
        "COMBAT_BASE_DAMAGE": "24", "COMBAT_MAX_EXTRA_DAMAGE": "12",
        "COMBAT_MINIMUM_DAMAGE": "1",
        "COMBAT_POWER_SCALING": "0.04", "COMBAT_RIVER_DEFENSE": "5",
        "COMBAT_MAX_HIT_POINTS": "100", "COMBAT_WOUNDED_DAMAGE_MULTIPLIER": "10",
        "CITY_GROWTH_THRESHOLD": "15", "CITY_GROWTH_MULTIPLIER": "8",
        "CITY_GROWTH_EXPONENT": "1.5", "CITY_FOOD_CONSUMPTION_PER_POPULATION": "2",
        "GAME_COST_ESCALATION": "1000",
    }
    for key, value in expected.items():
        rows = parameters.findall(f"./GlobalParameters/*[@Name='{key}']")
        if len(rows) != 1 or rows[0].get("Value") != value:
            raise ValueError(f"基础参数已变化：{key}")
    warrior = ET.parse(data / "Units.xml").find("./Units/Row[@UnitType='UNIT_WARRIOR']")
    campus = ET.parse(data / "Districts.xml").find("./Districts/Row[@DistrictType='DISTRICT_CAMPUS']")
    speed = ET.parse(data / "GameSpeeds.xml").findtext(
        "./GameSpeeds/Row[GameSpeedType='GAMESPEED_ONLINE']/CostMultiplier"
    )
    if warrior is None or warrior.get("Combat") != "20" or speed != "50":
        raise ValueError("勇士或联机速度参数已变化")
    if (campus is None or campus.get("Cost") != "54" or campus.get("CostProgressionParam1") != "40"
            or campus.get("CostProgressionModel") != "COST_PROGRESSION_NUM_UNDER_AVG_PLUS_TECH"):
        raise ValueError("学院参数已变化")


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def wound_q8(hp: int) -> int:
    """普通单位无减免时的伤势扣减，返回 1/256 战力单位。"""
    if not 1 <= hp <= 100:
        raise ValueError("样例要求 1 至 100 HP")
    fraction = _f32((100 - hp) * _f32(0.01))
    return int(fraction * Q) * 10


def _damage_rolls(delta_q8: int) -> tuple[int, ...]:
    """普通单击的十二档伤害，按额外伤害从小到大排列。"""
    if abs(delta_q8) > 20 * Q:
        raise ValueError("仅复核正负 20 战力以内的无额外效果样例")
    exponent_q8 = (delta_q8 * int(_f32(0.04) * Q)) // Q
    factor = _f32(math.exp(exponent_q8 / Q))
    return tuple(math.floor(_f32(_f32((24 + k) * factor) + 0.5)) for k in range(12))


def damage_counts(delta_q8: int) -> Counter[int]:
    """普通非致死单击，统计 65536 种等权高位输入各自对应的伤害。"""
    counts: Counter[int] = Counter()
    for k, damage in enumerate(_damage_rolls(delta_q8)):
        # [ceil(k*65536/12), ceil((k+1)*65536/12)) 映射到第 k 档。
        weight = ((k + 1) * WORD + 11) // 12 - (k * WORD + 11) // 12
        counts[damage] += weight
    return counts


def _equal_strength_pairs() -> Counter[tuple[int, int]]:
    """同战力连续抽样的精确频数，键为守方承伤、攻方承伤，尚未裁决双亡。"""
    # 将第一次抽样后的状态拆成高低各 16 位。低位贡献的频数只需计算一次。
    multiplier = 0x41C64E6D
    offsets: list[int] = [0] * WORD
    for low in range(WORD):
        offsets[((multiplier * low + 0x3039) >> 16) % WORD] += 1
    # 高位只会循环平移上述分布。拼接两份以便跨零点作区间计数。
    prefix = list(accumulate(offsets * 2, initial=0))
    edges = [(i * WORD + 11) // 12 for i in range(13)]
    rows: list[list[int]] = [[0] * 12 for _ in range(12)]
    for high in range(WORD):
        shift = (-multiplier * high) % WORD
        row = rows[high * 12 // WORD]
        for j in range(12):
            row[j] += prefix[shift + edges[j + 1]] - prefix[shift + edges[j]]
    return Counter({(24 + i, 24 + j): n for i, row in enumerate(rows) for j, n in enumerate(row)})


def _surviving_hp(attacker_hp: int, defender_hp: int, hit: int, counter: int) -> tuple[int, int]:
    """普通近战已知两次伤害后，按攻、守顺序返回剩余血量，阵亡记 0。"""
    if not (1 <= attacker_hp <= 100 and 1 <= defender_hp <= 100 and
            0 <= hit <= 100 and 0 <= counter <= 100):
        raise ValueError("仅接受存活的普通单位与 0 至 100 的伤害")
    attacker = attacker_hp - counter
    defender = defender_hp - hit
    if attacker <= 0 and defender <= 0:
        return (1, 0) if attacker >= defender else (0, 1)
    return max(0, attacker), max(0, defender)


def _production_q8(remaining: int, carried: int, item: int, neutral: int) -> tuple[int, int]:
    """普通有目标、倍率为一的生产样例，返回剩余需求和新溢出。全用 1/256 锤。"""
    if min(remaining, carried, item, neutral) < 0:
        raise ValueError("只复核非负生产量")
    left = max(0, remaining - carried - item)
    return left, max(0, min(item, neutral) - remaining)


def _research_q8(remaining: int | None, carried: int, income: int) -> tuple[int | None, int]:
    """有效单项或空队列的常规增量分支。剩余需求和溢出以 1/256 计。"""
    if min(carried, income) < 0 or (remaining is not None and remaining <= 0):
        raise ValueError("研究增量要求非负，有目标时须仍有需求")
    available = carried + income
    if remaining is None:
        return None, available
    return max(0, remaining - available), max(0, available - remaining)


def _food_q8(net: int, multiplier: int) -> int:
    """扣除人口消耗后的净粮，正值才应用已算好的增长系数。"""
    if multiplier < 0:
        raise ValueError("样例不接受负增长系数")
    return (net * multiplier) // Q if net > 0 else net


def district_cost(completed: int, eligible: int, placed: int, progress: int) -> int:
    """学院联机成本样例，传入已筛选的完成总数、种类数、同类数和较高进度百分数。"""
    if min(completed, eligible, placed) < 0 or not 0 <= progress <= 100:
        raise ValueError("数量不能为负，进度应为 0 至 100")
    avg_q8 = int(_f32(completed / eligible) * Q) if eligible else 0
    discount = avg_q8 >= Q and (avg_q8 - placed * Q) * 100 >= Q
    base = 54 * 60 // 100 if discount else 54
    scaled = base + (base * 1000 // 100 - base) * progress // 100
    return max(1, scaled * 50 // 100)


def growth_food(population: int) -> int:
    """联机速度基础升人口阈值，不含住房与宜居度对实际增长的影响。"""
    if population < 1:
        raise ValueError("人口应为正数")
    n = population - 1
    raw = (15 + 8 * n) * Q + int(_f32(n ** 1.5) * Q)
    return raw * 50 // (100 * Q)


def report() -> str:
    """按单次随机调用的等权高位输入统计，不假定两次调用独立。"""
    lines = [
        "# XP2 单项规则复核", "",
        f"FinalRelease SHA-256  `{DLL_SHA256}`。基础 XML、六项 Mod 脚本指纹已核对，未执行游戏或 Mod。",
        "以下是代码分支的合成算例。未读存档、未加载旧模型。", "",
        "## 勇士单次近战", "",
        "攻方满血，守方 80 HP 平地，无伤势减免和其他修正。每行枚举同一随机函数的高 16 位输入空间。",
        "等权输入是边缘概率的前提，不代表任意对局下一击的条件分布。", "",
        "|地形|承伤方|造成伤害方减承伤方战力|扣血范围|期望扣血|扣血至少 30|",
        "|---|---|---:|---:|---:|---:|",
    ]
    details: list[str] = []
    for terrain, bonus in (("渡河", 5), ("无河", 0)):
        diff = wound_q8(80) - bonus * Q
        for side, delta in (("守方", diff), ("攻方", -diff)):
            counts = damage_counts(delta)
            avg = sum(d * count for d, count in counts.items()) / WORD
            p30 = sum(count for d, count in counts.items() if d >= 30) / WORD
            lines.append(f"|{terrain}|{side}|{delta / Q:g}|{min(counts)}–{max(counts)}|{avg:.4f}|{p30:.4%}|")
            details.extend(["", f"### {terrain}，{side}扣血", "",
                            "|扣血|输入数|占比|", "|---:|---:|---:|"])
            for d in range(min(counts), max(counts) + 1):
                details.append(f"|{d}|{counts[d]}|{counts[d] / WORD:.4%}|")
    pairs = _equal_strength_pairs()
    survived = sum(n for (hit, counter), n in pairs.items() if _surviving_hp(20, 20, hit, counter)[0])
    tied = sum(n for (hit, counter), n in pairs.items() if hit == counter)
    lines.extend(["", "## 20 血对 20 血，同战力普通近战", "",
                  "条件为两次随机抽样连续、首个 32 位状态等权、无其他效果。两击均致死时比较超额伤害。",
                  f"共 {pairs.total():,} 个状态，伤害相等 {tied:,} 个，均由攻方留 1 血。",
                  f"攻方存活 {survived:,} 个（{survived / pairs.total():.6%}），"
                  f"守方存活 {pairs.total() - survived:,} 个（{1 - survived / pairs.total():.6%}）。",
                  "此为条件分布，未从存档取得随机状态。", "",
                  "## 局部结算对照", "",
                  "当前项目尚差 10，旧溢出 4。生产按额外倍率 1、正常允许结转，研究按常规单项。",
                  "|本次投入|生产中性口径|生产新溢出|科技或市政新溢出|",
                  "|---:|---:|---:|---:|"])
    for amount, neutral in ((8, 8), (15, 12), (12, 15)):
        production = _production_q8(10 * Q, 4 * Q, amount * Q, neutral * Q)
        research = _research_q8(10 * Q, 4 * Q, amount * Q)
        lines.append(f"|{amount}|{neutral}|{production[1] / Q:g}|{research[1] / Q:g}|")
    lines.extend(["", "生产中性口径取第二次产出计算值，研究不使用该列。"
                  "样例隔离各分支，未把这些数值合并为同一城市的完整回合。",
                  f"增长系数 50% 时，净粮 +3 和 −3 分别传入 {_food_q8(3 * Q, Q // 2) / Q:g}"
                  f" 和 {_food_q8(-3 * Q, Q // 2) / Q:g}。", "",
                  "## 联机速度，基础学院与升人口阈值", "",
                  "学院样例取科技、市政较高进度为 10%，符合条件的种类为 3，已完成总数为 4。",
                  f"同类已放置 1 个时为 {district_cost(4, 3, 1, 10)} 锤，"
                  f"已放置 2 个时为 {district_cost(4, 3, 2, 10)} 锤。未计其他特效或已锁定成本。",
                  "", "当前人口 1 至 6 的基础升级粮食阈值依次为 "
                  + "、".join(str(growth_food(p)) for p in range(1, 7)) + "。", "",
                  "## 各档概率"])
    return "\n".join(lines + details) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="本机游戏根目录")
    parser.add_argument("--out", type=Path, help="报告路径，必须是新文件")
    args = parser.parse_args()
    try:
        verify_inputs(args.game)
        if args.out is None:
            print(report())
        else:
            if args.out.resolve().is_relative_to(args.game.resolve()):
                parser.error("不得写入游戏目录")
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("x", encoding="utf-8") as output:
                output.write(report())
    except (OSError, ValueError, ET.ParseError) as exc:
        parser.error(str(exc))
