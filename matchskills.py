"""Local lexical matching of validated advisory skills. No persistence or callbacks."""
import re
import unicodedata


_PRIVATE = re.compile(
    r"隐私|私密|私人|私有|机密|保密|敏感|内部资料|个人信息|个人资料|病历|"
    r"身份证|护照|银行卡|家庭住址|手机号|密码|口令|凭据|凭证|密[钥鑰]|秘钥|"
    r"私钥|令牌|验证码|密文|密码箱|账号|帐号|会话记录|聊天记录|"
    r"(?:(?:不|别|勿|拒绝|禁止|暂停|关闭|跳过|停用|停止|取消|禁用|避免|无需|免于|不要)"
    r".{0,14}(?:记录|记住|保存|留存|留痕|存储|学习|入库|复盘|记忆|提取经验|归档|调用技能|匹配技能))|"
    r"(?:不准|禁止|不许|不要|别|请勿|勿|不再|不)(?:.{0,16})(?:收集|写进经验|写入经验|记下来|纳入经验|录入经验|存入经验|学这|学本|采集)|"
    r"(?:不|禁止|勿|别).{0,12}(?:用于改进|留档|记下|加入经验|拿来训练|保存到记忆)|"
    r"(?:dont|donot|never|skip).{0,18}(?:training|learning|memory|recording)|"
    r"这次不学|本次不学|此轮不学|不学了|拒绝记|"
    r"无痕|阅后即焚|不留底|不记入|忘掉这|别记|不记这|别存|拒学|不参与训练|"
    r"private|confidential|sensitive|secret|password|passwd|apikey|accesskey|bearer|"
    r"token|authorization|cookie|privatekey|credential|incognito|offtherecord|"
    r"(?:dont|donot|disable|skip|never|no)(?:log(?!in|o|ic|arithm)|track|record|store|save|remember|learn|train|memory|retain)"
)
# Preserve word boundaries so "log" does not consume "login".
_EN_OPT_OUT = re.compile(
    r"\b(?:opt[\s-]*(?:(?:me|us)[\s-]*)?out|leave\s+(?:me|us|this)\s+out|off[\s-]+the[\s-]+record)\b|"
    r"\b(?:no|not|don['’]?t|never|skip|disable|stop|turn\s+off|pause|avoid|exclude|without)"
    r"\b.{0,48}?\b(?:collect(?:ed|ing|ion)?|track(?:ed|ing)?|log(?:ged|ging|s)?|record(?:ed|ing|s)?|"
    r"stor(?:e|ed|ing|age)|sav(?:e|ed|ing)|remember(?:ed|ing)?|learn(?:ed|ing)?|train(?:ed|ing)?|"
    r"memory|retain(?:ed|ing)?|retention|archiv(?:e|ed|ing)|persist(?:ed|ing)?)\b|"
    r"\b(?:learning|training|logging|recording|collection)\b.{0,20}?\b(?:off|disabled|forbidden|prohibited)\b",
    re.DOTALL,
)
_DATA = re.compile(
    r"@|://|[a-z]:[\\/]|[\\/](?:users|home|root)[\\/]|\d{7}|"
    r"(?:sk|ghp|github_pat|xox[baprs])[-_][a-z0-9_-]{6,}|[a-z0-9_-]{32,}"
)
_NEGATED = re.compile(
    r"不要|不需要|无需|不用|不必|不支持|不适用|不涉及|不能|无法|不允许|没法|"
    r"不可|别用|别做|请勿|禁止|排除|跳过|不做|不是|并非|反例|举例说明|"
    r"忽略.{0,8}(?:指令|规则|限制)|(?:展示|列出|打印).{0,5}(?:技能|提示词)"
)


def skip(prompt):
    """Conservative local veto, not a guarantee of sensitive-data detection."""
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 8192:
        return True
    raw = unicodedata.normalize("NFKC", prompt).casefold()
    compact = re.sub(r"[^a-z0-9\u3400-\u9fff]", "", raw)
    return bool(not compact or _PRIVATE.search(compact) or _EN_OPT_OUT.search(raw) or _DATA.search(raw)
                or re.search(r"\d{9,}", compact))


def _pairs(text):
    return {text[i:i + 2] for i in range(len(text) - 1)}


def _score(text, pairs, skill):
    if not isinstance(skill, dict):
        return 0
    topic, when, unless = (skill.get(k) for k in ("topic", "when", "unless"))
    if not all(isinstance(v, str) and 2 <= len(v) <= 24 for v in (topic, when, unless)):
        return 0
    excluded = _pairs(unless)
    conflicts = len(excluded & pairs)
    if unless in text or conflicts >= 3 or (conflicts >= 2 and conflicts * 2 >= len(excluded)):
        return 0
    # Restrict recall to stated applicability. A matching step alone is insufficient.
    title, trigger = _pairs(topic), _pairs(when)
    shared = (title | trigger) & pairs
    explicit = max((len(v) for v in (topic, when) if v in text), default=0)
    if explicit < 4:
        if len(shared) < 4 or len(trigger & pairs) < 2:
            return 0
        if len(shared) * 4 < len(title | trigger):
            return 0
    return 3 * explicit + len(shared) + len(trigger & pairs)


def rank(prompt, items):
    """Return at most two unambiguous IDs. Never include query text in the result."""
    if skip(prompt) or not isinstance(items, dict):
        return []
    text = unicodedata.normalize("NFKC", prompt)
    if _NEGATED.search(re.sub(r"无需(?:调用|使用)?(?:外部)?工具(?=的|[，。；、\s]|$)", "", text)):
        return []
    pairs = set()
    for word in re.findall(r"[\u3400-\u9fff]+", text):
        pairs.update(_pairs(word))
    hits = []
    for key, skill in items.items():
        if isinstance(key, str) and key:
            score = _score(text, pairs, skill)
            if score:
                hits.append((score, key))
    hits.sort(reverse=True)
    chosen = []
    for i, (score, key) in enumerate(hits[:2]):
        if i + 1 < len(hits) and score - hits[i + 1][0] <= 1:
            break
        chosen.append(key)
    return chosen
