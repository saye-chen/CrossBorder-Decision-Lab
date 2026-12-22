"""Business intent is separate from tool ownership. No case identifiers or expected answers."""

import re
from load_materials import source, catalog, digest, plan

WORK = dict(
    CIDM="数据与证据工作流",
    CIM="核心流程",
    PIPM="WP2 工作流",
    SPPQ="工作流",
    LTMA="核心流程",
    PPFC="九步工作流",
    LIFD="九层工作流",
    PLCO="九步工作流",
    AAMO="核心工作流",
    CAPM="九步工作流",
    VLB="执行工作流",
    MBCM="十层工作流",
    CIG="核心流程",
    COPO="工作流",
    ECAE="标准工作流",
    LCCA="四级迁移",
)
SIGNALS = {
    "PPFC": "现金|回本|保本|财务|预算|贡献|利润|毛利|资金",
    "AAMO": "广告|投放|投流|买量|停投|ROAS",
    "SPPQ": "供应商|工厂|MOQ|起订|采购交期|来料",
    "LIFD": "库存|可售|补货|断货|安全线|到货",
    "CIG": "反馈|客诉|用户分群|复购|评价|差评",
    "PIPM": "样品|漏水|质量缺陷|产品规格|功能故障|产品验收",
    "LTMA": "准入|侵权|认证|禁售|合规",
    "LCCA": "跨国|本地化|迁移|进.{1,6}站|新市场",
    "CIDM": "上市|退出|品类|进入市场|追加投资|立项",
    "MBCM": "促销|活动|品牌|大促|达人.{0,12}(费|预算)",
    "CAPM": "达人|红人|联盟|KOL",
    "CIM": "竞品|竞争对手|对手价格",
    "ECAE": "随机|因果|增量检验|对照组",
    "PLCO": "详情页|Listing|商品页",
    "VLB": "镜头|脚本拆解|视频拆解",
}


# Bounded additions for common operational English, not a general translator.
EN_SIGNALS = {
    "PPFC": r"\b(?:cash flow|cash runway|working capital|break[ -]even|contribution margin|profit margin)\b",
    "AAMO": r"\b(?:paid ads?|advertising|ads|ad (?:spend|budget|campaigns?)|ROAS)\b",
    "LIFD": r"\b(?:inventory|stockouts?|replenishment|safety stock)\b",
    "SPPQ": r"\b(?:supplier|factory)\s+(?:delays?|lead times?|capacity)\b",
    "LTMA": r"\b(?:market access|import clearance|compliance (?:review|requirements?))\b",
}

# Punctuation and explicit contrast phrases delimit scopes. A prohibition on
# performing a business action, or an absent prerequisite, is NOT an exclusion.
CLAUSE = re.compile(
    r"[。；！？!?,，;\n]+|\.(?=\s|$)|(?:但是|不过|而是|但)(?=\S)|"
    r"\b(?:but|however|instead|and please|and then)\b|"
    r"\band\s+(?=(?:do not|don['’]t|no need to)\b)",
    re.I,
)
CN_EXCLUDE = (
    r"(?:(?:不需要|不必|不用|无需|无须|不要|请勿|别)\s*"
    r"(?:另行|额外|单独|专门|再)?|不\s*(?:另行|额外|单独|专门|再))\s*"
    r"(?:做|给出|提供)?\s*(?:讨论|分析|判断|检查|核对|审核|评估|复核|考虑|处理|纳入|研究)"
)
EN_EXCLUDE = (
    r"\b(?:do not|don['’]t|no need to|not asking (?:you )?to)\s+"
    r"(?:separately\s+)?(?:assess(?:ing)?|review(?:ing)?|evaluat(?:e|ing)|"
    r"analy[sz](?:e|ing)|discuss(?:ing)?|calculat(?:e|ing)|audit(?:ing)?|"
    r"check(?:ing)?|consider(?:ing)?)\b"
)
CONDITIONAL = re.compile(r"如果|假如|若|即使|除非|一旦|\b(?:if|unless|provided that)\b", re.I)
SCOPE_START = re.compile(
    rf"^\s*(?:请|本次|这次|please\b)?\s*(?:{CN_EXCLUDE}|{EN_EXCLUDE})",
    re.I,
)
BEFORE = re.compile(
    rf"(?:{CN_EXCLUDE})(?:\s*(?:本次|这次|任何|关于|有关|相关|[：:]))*\s*$|"
    rf"(?:{EN_EXCLUDE})(?:\s+(?:the|any|a|an|our|current|separate|further))*\s*[:：]?\s*$",
    re.I,
)
SOFT_BEFORE = re.compile(
    r"(?:不需要|不必|不用|无需|无须)\s*"
    r"(?:另行|额外|单独|专门|再)?\s*(?:做|给出|提供)?\s*$"
)
ADVICE_AFTER = re.compile(r"^\s*的?\s*(?:建议|分析|复核|评估|判断|意见)")
OUT_OF_SCOPE_AFTER = re.compile(
    r"^\s*(?:的?\s*(?:建议|分析|评估|决策))?\s*"
    r"(?:不在(?:本次|这次)?范围内|不纳入(?:本次|这次))|"
    r"^\s*(?:(?:analysis|review|advice|recommendations?)\s+)?"
    r"(?:(?:is|are)\s+)?(?:out of scope|not requested|not required)\b",
    re.I,
)
COPY_ONLY = re.compile(
    r"^\s*(?:请\s*)?(?:(?:只(?:需|要|做)?|仅(?:需|做)?|单纯)\s*"
    r"(?:翻译|润色|校对|改写)|(?:翻译|润色|校对|改写)\s*[:：])|"
    r"^\s*(?:please\s+)?(?:(?:only|just)\s+(?:translate|proofread|rewrite|polish|copyedit)\b|"
    r"(?:translate|proofread|rewrite|copyedit)\s*(?:only\b|[:：]))",
    re.I,
)


# Bare negative requests must occupy the entire clause. A question about
# not reviewing something, or a shortfall, still needs that domain.
SHORT_EXCLUSION = re.compile(
    r"^\s*(?:本次|这次|此次)?\s*不(?:再|另)?(?:分析|讨论|评估|核对|复核|研究|考虑|审查)\s*$"
)
SUBJECT_END = re.compile(r"^\s*(?:的)?(?:情况|部分|问题|策略|建议|数据|表现|风险)?\s*$")


def business_signals(question):
    """Return bounded business hints, honoring a narrow set of explicit exclusions."""
    found, excluded = {}, set()
    for clause in CLAUSE.split(question):
        excluded_scope = SCOPE_START.match(clause)
        for code, expr in SIGNALS.items():
            pattern = (
                rf"(?:{expr})|(?:{EN_SIGNALS[code]})" if code in EN_SIGNALS else expr
            )
            for match in re.finditer(pattern, clause, re.I):
                before, after = clause[: match.start()], clause[match.end() :]
                if not CONDITIONAL.search(before) and (
                    (excluded_scope and match.start() >= excluded_scope.end())
                    or (SHORT_EXCLUSION.fullmatch(before) and SUBJECT_END.fullmatch(after))
                    or BEFORE.search(before)
                    or (SOFT_BEFORE.search(before) and ADVICE_AFTER.match(after))
                    or OUT_OF_SCOPE_AFTER.match(after)
                ):
                    excluded.add(code)
                else:
                    found.setdefault(code, match.group())
    # A factual mention elsewhere isn't permission to revive an excluded domain.
    # The case's own tools and an explicit owner declaration are separate inputs.
    return {code: phrase for code, phrase in found.items() if code not in excluded}


def dispatch(task, question, tools, extra=()):
    if not isinstance(question, str) or not question.strip():
        raise ValueError("operating question required")
    if COPY_ONLY.match(question):
        raise ValueError("copy-only request has no operating route")
    hits = business_signals(question)
    # Accounting for purchase lots needs sourcing evidence. A separate market
    # admission decision need not delegate procurement authority.
    primary = set(tools)
    if task == "lots" and "LTMA" in hits:
        primary.discard("SPPQ")
    owners = plan(sorted(primary | set(hits) | set(extra)))
    return dict(
        owners=owners,
        signals=hits,
        tools=sorted(tools),
        materials=plan(sorted(set(owners) | set(tools))),
    )


def chapter(code, name="SKILL.md"):
    if name != "SKILL.md":
        raise ValueError("invalid entry")
    folder = catalog()[code]["path"].split("/")[0]
    body = source(folder + "/" + name)
    header = body.split("---", 2)[1].strip()
    if "name: " + folder not in header.splitlines():
        raise ValueError("entry mismatch " + code)
    sections = re.split(r"(?m)^## ", body)[1:]
    matches = ["## " + s.strip() for s in sections if s.splitlines()[0] == WORK[code]]
    if len(matches) != 1:
        raise ValueError("workflow mismatch " + code)
    return header.splitlines()[0] + "\n" + matches[0]
