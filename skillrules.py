"""Fixed wording for the most common skill patterns, so they always read the same."""
import re

ELEM = {"自然": "Nature", "科学": "Science", "精神": "Spirit", "魔性": "Demonic", "超人": "Superhuman"}
STAT = {"会心ダメージ": "Crit DMG", "会心率": "Crit Rate", "会心": "Crit", "CRT": "CRT", "ATK": "ATK", "アタック": "ATK", "DEF": "DEF", "SPD": "SPD",
        "HP": "HP", "SP": "SP", "命中率": "Accuracy", "命中": "Accuracy", "回避率": "Evasion", "回避": "Evasion", "状態異常耐性": "Ailment RES", "状態異常": "Ailment"}
AIL = {"混乱": "Confuse", "麻痺": "Paralyze", "毒": "Poison", "猛毒": "Deadly Poison", "火傷": "Burn", "出血": "Bleed", "暗闇": "Blind", "呪い": "Curse",
       "封印": "Seal", "睡眠": "Sleep", "魅了": "Charm", "気絶": "Stun", "スタン": "Stun", "凍結": "Freeze", "挑発": "Taunt", "眠り": "Sleep", "石化": "Petrify"}
FLAT = {"ダメージブースト": "Damage Boost", "防御無視": "Ignore DEF", "DEF無視": "Ignore DEF", "吸血": "Lifesteal", "HP吸収": "HP Drain", "HPドレイン": "HP Drain", "アタックブースト": "ATK Boost", "シールド貫通": "Shield Pierce", "自傷": "Self-damage",
        "被回復効果デバフ": "Healing Received Debuff", "最大HPデバフ": "Max HP Debuff", "最大HPバフ": "Max HP Buff", "カウンター": "Counter",
        "ダメージカット": "Damage Cut", "被ダメージ軽減": "Damage Reduction", "被ダメージ増加": "Damage Taken Up", "再生": "Regen", "シールド": "Shield"}
N = r"(\d+(?:\.\d+)?)"
TARGET = r"(?:(ランダムな?|ランダム)?(敵|味方)(?:(\d+)体|(全体))|(自身|自分))?(?:に対して|に対し|に|へ|の|を|:)?"
TIME = r"\s*(?:\(\s*(?:(\d+)\s*(?:T|ターン)|(永続))\s*\))?"
alt = lambda d: "|".join(sorted(map(re.escape, d), key=len, reverse=True))
E, S, A, F = alt(ELEM), alt(STAT), alt(AIL), alt(FLAT)
RULES = [
    (re.compile(rf"{TARGET}({E})(?:属性)?(?:で|の)?\s*{N}%\s*(?:で|の)?(?:威力で)?(?:攻撃(?:する)?|ダメージ)?"), lambda g: f"{g[6]}% {ELEM[g[5]]} attack"),
    (re.compile(rf"{TARGET}({E})(?:属性)?攻撃\s*{N}%"), lambda g: f"{g[6]}% {ELEM[g[5]]} attack"),
    (re.compile(rf"{TARGET}({S})(バフ|デバフ)\s*([+-]?){N}(%?){TIME}(?:を?付与)?"),
     lambda g: f"{STAT[g[5]]} {'Buff' if g[6] == 'バフ' else 'Debuff'} {g[8]}{g[9]}{time(g[10], g[11])}"),
    (re.compile(rf"{TARGET}({A})(?:を|状態)?\s*{N}%{TIME}(?:を?付与)?{TIME}"), lambda g: f"{AIL[g[5]]} {g[6]}%{time(g[7] or g[9], g[8] or g[10])}"),
    (re.compile(rf"{TARGET}({F})\s*-?{N}%{TIME}(?:を?付与)?"), lambda g: f"{FLAT[g[5]]} {g[6]}%{time(g[7], g[8])}"),
]
HITS = re.compile(rf"ランダムな?(?:敵に)?{N}回({E})\s*{N}%\s*攻撃|ランダムな?(?:敵に)?({E})\s*{N}%\s*攻撃{N}回")

VS = {"デバフ": "debuffed enemies", "バフ": "buffed enemies", "状態異常": "enemies with ailments"}
MORE = "最大HP|最大SP"
stat = lambda x: {"最大HP": "Max HP", "最大SP": "Max SP"}.get(x) or STAT[x]
SIMPLE = [
    (rf"({A}|{S}|デバフ|バフ)特攻{N}%", lambda m: f"Bonus DMG {m[2]}% vs {VS.get(m[1]) or ('enemies with ' + AIL[m[1]] if m[1] in AIL else STAT[m[1]])}"),
    (rf"{N}回までの累積1回につき{N}%(?:威力)?(?:増加|アップ|UP)", lambda m: f"+{m[2]}% power per stack (max {m[1]})"),
    (rf"{N}回までの(?:威力累積|累積の?威力){N}%", lambda m: f"+{m[2]}% power per stack (max {m[1]})"),
    (rf"{N}回まで(?:の)?累積、?1回につき{N}%(?:威力)?(?:増加|アップ|UP|上昇)", lambda m: f"+{m[2]}% power per stack (max {m[1]})"),
    (rf"自身のボルテージ【(\w+)】1つにつき(?:自身の)?({MORE}|{S})(?:を|が){N}(%?)アップ\(最大{N}まで累積\)", lambda m: f"{stat(m[2])} +{m[3]}{m[4]} per own [{m[1]}] Voltage (max {m[5]})"),
    (rf"自身の({MORE}|{S})を1ターン(?:毎|ごと)に{N}(%?)上昇(?:する)?\(最大{N}%?アップ\)", lambda m: f"{stat(m[1])} +{m[2]}{m[3]} each turn (max +{m[4]}{m[3]})"),
    (rf"対象のシールドを{N}%貫通(?:する)?", lambda m: f"Pierces {m[1]}% of shields"),
    (rf"敵の?バフを?{N}つ解除", lambda m: f"Remove {m[1]} enemy buff{'s' * (m[1] != '1')}"),
    (rf"バフを?{N}つ解除", lambda m: f"Remove {m[1]} buff{'s' * (m[1] != '1')}"),
    (rf"自身(?:の|に|へ)?(?:かかっている|かかってる|の)?デバフを?{N}つ解除", lambda m: f"Remove {m[1]} own debuff{'s' * (m[1] != '1')}"),
    (r"自身(?:の|に|へ)?(?:かかっている|かかってる|の)?デバフを?(?:全解除|すべて解除|全て解除)", lambda m: "Remove all own debuffs"),
    (r"(?:敵の)?バフ(?:を)?(?:全解除|すべて解除|全て解除)", lambda m: "Remove all buffs"),
    (r"(?:攻撃対象|敵対象|対象)が少ない(?:ほど|程)、?威力(?:が)?(?:アップ|上昇|UP)", lambda m: "Stronger with fewer targets"),
    (rf"敵に与えたダメージの{N}%HP(?:を)?回復", lambda m: f"Heal {m[1]}% of damage dealt"),
]
SIMPLE = [(re.compile(a), b) for a, b in SIMPLE]

def time(turns, forever):
    return f" ({turns}T)" if turns else " (permanent)" if forever else ""

def rule(p):
    """English for a skill part, or None if no rule fits. p must be NFKC text."""
    m = HITS.fullmatch(p)
    if m:
        n, e, pc = (m[1], m[2], m[3]) if m[1] else (m[6], m[4], m[5])
        return f"{n} random hits: {pc}% {ELEM[e]} attack"
    for rx, out in SIMPLE:
        m = rx.fullmatch(p)
        if m:
            return out(m)
    for rx, out in RULES:
        m = rx.fullmatch(p)
        if m:
            rnd, side, count, whole, me = m.groups()[:5]
            who = ""
            if me:
                who = "Self"
            elif side:
                foe = side == "敵"
                who = ("All " if whole else f"{count} ") + (("enemy" if foe else "ally") if count == "1" else ("enemies" if foe else "allies"))
                who = who.replace(" ", " random ", 1) if rnd else who
            body = out(m.groups())
            return f"{who}: {body}" if who else body
