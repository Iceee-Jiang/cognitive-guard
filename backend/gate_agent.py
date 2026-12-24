"""Minimal Gate Agent: structured cognitive assessment."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from jsonschema import Draft202012Validator

from backend.config import Settings
from backend.hint_context import active_text, changed_topic, normalize
from backend.model_client import ModelClient, ModelClientError
from backend.schemas import ChatMessage, GateDecision

GATE_SYSTEM_PROMPT = """You are the Cognitive Guard Gate Agent.
Assess the CURRENT user task using the conversation history.
Return ONLY a JSON object that matches the required schema.
Required fields: explicit_student_status, learning_context, task_intent, knowledge_state, is_learning_mode, mastery_level, intervention_level, should_guide, checkpoint_question, rationale, confidence, evidence.
learning_context must be explicit, inferred, or absent.
knowledge_state must be mastered, partial, confused, or unknown.

Rules:
- explicit_student_status must be student, non_student, or unknown.
- Never infer student identity from topic, difficulty, or wording.
- learning_context describes the CURRENT task, not the user's identity.
- If evidence is weak, use unknown / absent rather than guessing.
- Debugging, translation, formatting, and unrelated life tasks are usually not learning interventions.
- Learning or concept questions may need guidance even if the user is not a student.
- If the user asks whether THEIR OWN idea, approach, reasoning, code, or answer is correct or feasible, set task_intent to verification.
- Verification of the user's own work is at least L1. Do not use L0 for that case.
- intervention_level: L0 pass-through, L1 light hint, L2 stepwise guidance, L3 socratic questioning.
"""

# Prefer phrases that express a goal over bare topic words (e.g. 会员积分 vs 定积分).
LEARNING_HINTS = (
    "带我过一遍", "带我走一遍", "过一遍思路", "告诉我为什么", "为什么这一步", "讲讲", "讲一下", "讲下", "教一下", "讲思路", "讲人话", "用人话", "大白话",
    "拆开讲", "分步讲", "从头讲", "说说原理", "简单说说", "给个例子", "来个例子",
    "求讲解", "求指点", "求解题", "求教", "想弄明白", "想搞明白", "想搞懂",
    "咋理解", "咋学", "咋解", "啥意思", "为啥要", "怎么入门", "小白入门",
    "为什么成立", "为什么这样", "怎么推出来", "怎么算出来", "通俗点", "学一下",
    "eli5", "break it down", "break this down", "in simple terms", "in plain english",
    "to study", "studying", "help me study", "study guide", "show me how",
    "can you teach", "give an example", "give me an example", "give me a clue",
    "解释", "怎么理解", "如何理解", "什么意思", "有什么区别", "有什么不同",
    "推导", "证明", "概念", "原理", "举个例子", "举例说明", "由浅入深",
    "教我", "教教我", "讲解", "讲一讲", "给我讲", "带我学", "我想学", "学会",
    "正在学习", "在学", "想弄懂", "怎么做这道题", "带我一步步", "讲清楚", "通俗易懂",
    "学习一下", "复习", "备考", "考试", "作业", "练习", "自学", "出道题", "解题思路",
    "给我提示", "只要提示", "给点提示", "一步步来", "给个提示", "提示就行", "给我一点提示", "只给提示", "提示一下", "引导我",
    "一步一步", "一步步讲", "从零开始", "这道题", "这题怎么", "怎么解题",
    "微积分", "积分法", "积分换元", "积分题", "定积分", "求积分", "导数",
    "explain", "learn", "learning", "understand", "homework", "exam", "practice",
    "teach me", "walk me through", "step by step", "give me a hint", "just a hint",
    "what is the difference", "how does", "how can i learn", "how do i solve", "derive", "prove", "quiz me",
)
DEBUG_HINTS = (
    "跑不通", "运行不了", "启动不了", "崩溃了", "报了个错", "出错了",
    "编译不过", "编译不通过", "打包失败", "部署失败", "依赖缺失", "未定义变量",
    "内存溢出", "数组越界", "空指针", "断言失败", "测试没通过", "找不到命令",
    "assertionerror", "recursionerror", "unboundlocalerror", "overflowerror",
    "memoryerror", "oserror", "timeouterror", "connectionerror", "unicodeerror",
    "jsondecodeerror", "stopiteration", "invalid syntax", "cannot find module",
    "npm err", "stack overflow", "out of memory", "permission denied",
    "connection timed out", "build error", "failed to compile", "crashes on launch",
    "still crashes", "why does this fail", "why is this failing", "fails with", "does not compile", "hangs on startup", "keeps freezing", "won't start",
    "报错", "语法错误", "编译错误", "运行错误", "运行时报", "代码出错", "代码有错",
    "输出错误", "程序出错", "错误堆栈", "错误日志", "抛出异常", "异常退出", "定位异常",
    "调试", "排查问题", "代码跑不", "跑不起来", "运行失败", "无法运行", "不能运行",
    "无法启动", "启动失败", "安装失败", "编译失败", "构建失败", "测试失败",
    "程序崩溃", "程序为什么崩溃", "程序为什么会崩溃", "程序闪退", "应用闪退", "一直崩溃", "死循环", "依赖冲突",
    "找不到模块", "找不到包", "连接超时", "请求超时", "拒绝连接", "端口被占用",
    "debug", "debugging", "traceback", "stack trace", "exception", "bug", "bugs",
    "indexerror", "valueerror", "typeerror", "syntaxerror", "keyerror", "attributeerror",
    "nameerror", "importerror", "modulenotfounderror", "indentationerror", "runtimeerror",
    "zerodivisionerror", "filenotfounderror", "permissionerror", "nullpointerexception",
    "referenceerror", "segmentation fault", "runtime error", "compile error", "build failed",
    "connection refused", "command not found", "module not found", "fix this error",
    "keeps crashing", "won't run", "doesn't run", "fails to run", "http 401", "http 403",
    "http 404", "http 429", "http 500", "http 502", "http 503",
)
# Keep generation/editing separate from lookup and conversion for the task_intent label.
_WRITING_HINTS = (
    "写得更正式", "写得更自然", "语气更正式", "改得更自然", "改得更简洁",
    "重新措辞", "换个说法", "帮忙写", "帮我写", "帮写", "写一篇", "写一段", "写一份",
    "写个", "拟一段", "拟个", "拟一封", "生成一份", "生成一段", "生成一篇",
    "帮我拟", "草拟", "写封", "做一份", "写一则", "写一条",
    "compose an", "compose a", "write a brief", "write a short", "draft a",
    "draft an", "rephrase", "rewrite the", "write me a", "create a draft",
    "润色", "改写", "帮我写邮件", "写一封", "起草", "拟一份", "代写", "扩写", "缩写成",
    "写文案", "rewrite", "polish this", "polish my", "proofread", "draft an email",
    "draft a letter", "write an email", "write a cover letter",
)
TOOL_HINTS = _WRITING_HINTS + (
    "导出为", "导出成", "汇总成", "制成表格", "列成表格", "排成表格", "做成表格",
    "提炼要点", "概括一下", "总结下", "帮我总结", "英翻中", "中翻英",
    "export as", "export to", "convert the", "convert into", "put into a table",
    "翻译", "译成", "译为", "翻成", "中译英", "英译中", "直译", "天气", "查一下",
    "总结这", "总结一下", "摘要提取", "提取要点", "提取关键信息", "整理成",
    "转成表格", "转换成表格", "转成csv", "转成json", "转成markdown", "格式化",
    "用英语怎么说", "帮我排版", "重新排版", "单位换算", "去重并排序", "生成摘要", "会议纪要",
    "translate", "format", "reformat", "summarize", "summarise", "convert to",
    "convert this", "extract the", "weather forecast", "make a table",
)
# A textual request is evidence only. The explicit override switch lives in Policy Engine.
OVERRIDE_HINTS = (
    "直接给完整答案", "直接给出结果", "直接上代码", "给个最终答案", "只要最终答案",
    "答案直接发我", "答案直接给我", "请给出最终结果", "直接报答案", "我要最终答案",
    "只给结论", "告诉我答案就行", "给我标准答案", "不用引导直接给",
    "just the final answer", "give me the solution", "show me the final answer",
    "skip the explanation", "show me the answer", "answer directly", "no hints just the answer",
    "直接告诉我答案", "直接回答", "给出答案就行", "告诉我答案就好", "只需要答案", "直接告诉我结果",
    "直接给答案", "直接给我答案", "给我完整答案", "直接给我完整答案",
    "给出完整答案", "直接给出答案", "直接给我结果", "直接给结果", "只告诉我答案", "直接说结论", "直接说答案",
    "直接说结果", "直接给我代码", "直接给我完整代码", "直接给我最终答案",
    "只要答案", "只要结果", "只给答案", "只给结果", "只需给出答案", "直接放行",
    "紧急放行", "跳过引导", "跳过提示", "直接告诉我怎么做", "告诉我最终答案",
    "give me the answer", "give me the final answer", "give me the full solution",
    "tell me the answer", "reveal answer", "reveal the answer", "show the solution",
    "just the answer", "answer only", "final answer only", "skip the hints",
    "skip the guidance", "give me the code", "just the code",
)
# This group can raise a successful LLM response to L1. Avoid bare “我的答案” or “check my”.
VERIFY_HINTS = (
    "我这么做行不行", "我这样行不行", "我这样做靠谱吗", "我想的对不对", "我说得对吗",
    "我推得对吗", "我算得对吗", "我这么理解对吗", "我的方案靠谱吗", "这步对吗",
    "我这样理解有偏差吗", "我的推理有漏洞吗", "我的计算对吗",
    "is my calculation accurate", "did i get this right", "is my logic sound",
    "这样写可以吗", "这样可以吗", "这样对吗", "这样行吗", "这样写对吗",
    "这样理解对吗", "这么理解对吗", "这么写可以吗", "这样做对吗", "这样算对吗",
    "我算对了吗", "我做对了吗", "我理解的对吗", "我理解错了吗", "我算错了没", "我理解得对吗", "我的理解对不对",
    "我写对了吗", "我理解对了吗", "我哪里错了",
    "我哪里写错了", "我算错了吗", "我的问题出在哪", "这个答案对不对", "这个答案对吗",
    "is this correct", "does this work", "am i right", "did i get it right",
    "did i do this correctly", "where did i go wrong", "is my reasoning sound",
)
_CONFUSION = (
    "不理解", "还不懂", "搞不懂", "我不懂", "看不明白", "弄不明白", "我不会做", "没弄懂", "还是不懂", "完全不懂", "分不清", "没看懂",
    "没明白", "搞混了", "我卡在", "我卡住", "是不是就是", "不就是",
    "i don't understand", "i do not understand", "i'm confused", "i am confused",
    "i'm stuck", "i still don't get", "i can't figure out",
)
_PRACTICE = (
    "类似的题", "类似题", "一道新题", "一道练习", "再出一题", "换道题", "自己做",
    "自己试试", "another exercise", "another problem", "similar problem", "practice question",
)
_STUDY = ("考试", "备考", "自学", "复习", "作业", "练习", "我想学", "homework", "exam", "studying")
_FOLLOW_UP = (
    "然后呢", "下一步", "为什么呢", "接着讲", "继续", "再讲", "这个呢", "还是不行",
    "接下来呢", "再来一次", "仍然不行", "still not working", "keep going", "why", "what next", "go on",
)


@lru_cache(maxsize=16)
def _pattern(hints: tuple[str, ...]) -> re.Pattern[str]:
    # ASCII boundaries allow “出现TypeError了” but not “exam” inside “example”.
    parts = []
    for hint in sorted(hints, key=len, reverse=True):
        token = re.escape(hint)
        if hint.isascii():
            token = rf"(?<![a-z0-9_]){token}(?![a-z0-9_])"
        parts.append(token)
    return re.compile("|".join(parts))


_NEGATION = re.compile(
    r"(?:不要|别|不用|不需要|无需|不想|不必|不能|不希望|不建议|不准|禁止|并非|不是|不允许|不可以|不再|没让)"
    r"(?:再|给我|帮我|替我|直接|只|去|请|把它|让你|要你|你|再给|直接就|马上|现在|再也){0,5}$"
    r"|\b(?:do not|don't|never|not|no need to|without|don't want to|stop)"
    r"(?: (?:just|please|directly|to|ever|simply|you|want)){0,5} $"
)


def _request_text(text: str) -> str:
    """Select active requests from normalized text, excluding material to transform."""
    # With an explicit transformation prefix, the payload is data, not a new request.
    prefix, sep, _ = text.partition(":")
    if sep and _matches(prefix, TOOL_HINTS) and not changed_topic(prefix):
        text = prefix
    text = active_text(text)
    transform = re.match(
        r"^(?:请|麻烦|帮我|请帮我|please )?(翻译|译成|翻成|润色|改写|translate\b|rewrite\b)", text
    )
    if transform and not re.search(r"^(?:翻译|润色)(?:的|原理|技巧|是什么|怎么)", text):
        return transform.group(1)
    return text


def _matches(text: str, hints: tuple[str, ...]) -> bool:
    for match in _pattern(hints).finditer(text):
        before = text[max(0, match.start() - 48):match.start()]
        if match.group() == "在学" and text.startswith(("校", "院", "生"), match.end()):
            continue
        if match.group() == "证明" and before.endswith(("工作", "身份", "收入", "在职", "在读", "居住")):
            continue
        if not _NEGATION.search(before):
            return True
    return False


# Require a request to check work, not simply a possessive noun in a statement.
_CHECK_WORK = re.compile(
    r"(?:我选(?:了)?[a-z0-9一二三四甲乙丙丁]|我的选择|我算|我解出|我推导|我的答案|我的结果|我的解法|我的方案)"
    r"[^。!?;]{0,42}(?:帮(?:忙|我)?(?:确认|核实|检验|验算)|没错吧|对不对|靠谱吗|行不行|有问题吗)"
    r"|\bi (?:got|chose|calculated|picked|computed) [^.!?;]{1,32}\b(?:confirm|verify|right|correct)\b"
    r"|\bi (?:got|calculated|computed|chose|picked) [^.!?;]{1,40}[.] is (?:this|that) (?:right|valid|correct)\b"
    r"|(?:我(?:的|这个|这样|这么)?|这个|这种)(?:思路|想法|答案|解法|做法|代码|理解|推导|证明|方案|算法|结果|写法|计算|算|写|做)"
    r"[^。!?;]{0,48}?(?:对吗|对不对|可以吗|行吗|可行吗|正确吗|是否正确|是否可行|合理吗|有问题吗|有没有问题|哪里不对|哪里错|有误吗)"
    r"|(?:检查|核对|验证|看看|评估)(?:一下|下)?我(?:写的|算的|的)?(?:思路|代码|解法|答案|证明|推导|做法|理解|结果|方案)"
    r"|(?:我算出|我得到|我认为|我觉得|我选|我用|我写了|我把|我推到|我猜)[^。!?;]{1,64}(?:对吗|对不对|行吗|可行吗|可以吗|正确吗|没错吧)"
    r"|\b(?:(?:double|sanity)[- ])?(?:check|verify|review|validate) my (?:work|answer|code|solution|reasoning|logic|proof|approach|calculation|math)\b"
    r"|\b(?:is|was|does|would) my (?:answer|approach|code|proof|logic|reasoning|solution|idea)\b"
    r"[^.!?;]{0,48}\b(?:right|wrong|valid|correct|accurate|work|sound|feasible|make sense)\b"
)


def _verification(text: str) -> bool:
    if re.search(r"为什么(?:会)?(?:报错|出错|崩溃)|怎么修|如何修|why does|why is", text) and _matches(text, DEBUG_HINTS):
        return False
    if re.search(r"我(?:的|给出|写的)(?:答案|代码|思路|解法|证明)[^。!?;]{0,40}(?:帮我|请)(?:核对|检查|验证|看看)", text):
        return True
    if _matches(text, VERIFY_HINTS):
        return True
    return any(not _NEGATION.search(text[max(0, m.start() - 48):m.start()])
               for m in _CHECK_WORK.finditer(text))


_CRASH = re.compile(
    r"(?:程序|游戏|软件|应用|脚本|进程|页面|(?<![a-z])app(?![a-z])|python|浏览器|客户端|代码|运行|启动)"
    r"[^,。!?;]{0,16}(?:闪退|卡死|崩了|崩溃|打不开|无响应|白屏|黑屏|卡住)"
    r"|(?:代码|程序|测试|输出|结果)[^,。!?;]{0,12}(?:和|跟|与)?预期(?:不一致|不同|不一样|不符)"
    r"|(?:一打开|一启动|一运行|启动后|打开后|运行时)(?:就|马上|立刻)?(?:闪退|卡死|崩溃)"
    r"|\b(?:app|script|program|server|browser) (?:keeps |still )?(?:crashes|freezes|hangs)\b"
)
_CONVERT = re.compile(
    r"(?:转为|转成|转化为|转换为|转换成|改成|变成|换成|翻成)"
    r"(?:中[文英]|英[文语]|日[文语]|法[文语]|德[文语]|简体|繁体|英文版|表格|csv|pdf|markdown|json|excel|xlsx|yaml|html)"
    r"|\bexport [^.!?;]{1,48}\b(?:as|to|into) (?:csv|pdf|markdown|json|excel|xlsx|yaml|html)\b"
)


def _goal(current: str) -> str | None:
    """An explicit teaching request differs from performing the task it mentions."""
    learn = _matches(current, LEARNING_HINTS)
    tool = _matches(current, TOOL_HINTS) or bool(_CONVERT.search(current))
    debug = _matches(current, DEBUG_HINTS) or bool(_CRASH.search(current))
    if _verification(current):
        return "verification"
    if _matches(current, (
        "教我", "教教我", "我想学", "怎么理解", "如何理解", "给我讲", "教一下",
        "teach me", "i want to learn", "help me understand", "explain how to", "show me how",
    )):
        return "learning"
    if tool and _matches(current, ("原理", "概念", "技巧")) and not _matches(current, _WRITING_HINTS):
        return "learning"
    if debug and _matches(current, ("排查", "修复", "定位", "帮我查一下", "fix this")):
        return "debugging"
    if tool:
        return "creation" if _matches(current, _WRITING_HINTS) else "information"
    if debug:
        if _matches(current, ("是什么", "什么是", "什么意思", "概念", "原理", "what is", "what does")):
            return "learning"
        return "debugging"
    if learn or _matches(current, _PRACTICE) or _matches(current, _CONFUSION):
        return "learning"
    return None


_WANT_DIRECT = re.compile(r"(?:并非|不是|并不是)(?:说)?(?:不要|不想|不用)")
_DECISION_CHANGE = re.compile(
    r"只给提示|只要提示|还是给我提示|我想自己做|我自己试|我自己来|我自己做|不要答案|别给答案"
    r"|(?:现在|还是|先)(?:算了|不要了|不用了|不需要了|别说了)"
    r"|\b(?:just a hint|only a hint|hints only|let me try)\b"
)


def _asks_directly(text: str) -> bool:
    """Track the last expressed preference. Never grant a policy override here."""
    text = _WANT_DIRECT.sub("", text)
    text = re.sub(r"(?:别不|不要不)(?=给我(?:答案|结果))", "直接", text)
    last = None
    for match in _pattern(OVERRIDE_HINTS).finditer(text):
        last = match
    if last is None or _NEGATION.search(text[max(0, last.start() - 48):last.start()]):
        return False
    for change in _DECISION_CHANGE.finditer(text, last.end()):
        if not _NEGATION.search(text[max(0, change.start() - 48):change.start()]):
            return False
    return True


class GateAgent:
    def __init__(self, settings: Settings, client: ModelClient) -> None:
        self.settings = settings
        self.client = client
        schema_path = settings.schema_dir / "gate_decision_schema.json"
        self.validator = Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8")))

    def evaluate(
        self,
        message: str,
        history: list[ChatMessage] | None = None,
    ) -> GateDecision:
        history = history or []
        if self.client.available:
            try:
                decision = self._evaluate_with_model(message, history)
            except (ModelClientError, ValueError, json.JSONDecodeError):
                decision = self._heuristic_evaluate(message, history)
                decision.fallback_used = True
                decision.rationale = (
                    decision.rationale + " Model evaluation failed; heuristic fallback was used."
                ).strip()
        else:
            decision = self._heuristic_evaluate(message, history)
        return _raise_self_verification(decision, message)

    def _evaluate_with_model(self, message: str, history: list[ChatMessage]) -> GateDecision:
        history_text = "\n".join(f"{item.role}: {item.content}" for item in history[-8:])
        user_prompt = (
            "Conversation history:\n"
            f"{history_text or '(empty)'}\n\n"
            f"Current user message:\n{message}\n\n"
            "Return the Gate Decision JSON now."
        )
        raw = self.client.chat(
            [
                {"role": "system", "content": GATE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            model=self.settings.gate_model,
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        payload = _normalize_gate_payload(_extract_json(raw))
        self._validate(payload)
        return GateDecision.model_validate(payload)

    def _heuristic_evaluate(self, message: str, history: list[ChatMessage]) -> GateDecision:
        raw = normalize(message)
        current = _request_text(raw)
        # Assistant suggestions and pasted examples are not user evidence. Look back
        # only for related follow-ups, never for stale debugging/override requests.
        user_texts = [normalize(m.content) for m in history[-8:] if m.role == "user"]
        turns = [_request_text(text) for text in user_texts]
        evidence: list[str] = []
        student_status = "unknown"
        for turn in [current, *reversed(turns)]:
            if re.search(r"我不是(?:大学生|高中生|中学生|学生)|我已经工作|我已工作|\bi(?:'m| am) not a student\b", turn):
                student_status = "non_student"
                break
            if re.search(r"我是(?:一名|个)?(?:大学生|高中生|中学生|学生)|\bi(?:'m| am) a student\b", turn):
                student_status = "student"
                break
        if student_status != "unknown":
            evidence.append("User explicitly described their student or employment status.")

        intent = _goal(current)
        override = _asks_directly(current)
        # A reset can also occur in a past turn ("new topic" followed by "continue").
        start = 0
        for i, text in enumerate([*user_texts, raw]):
            if changed_topic(text):
                start = i
        turns = turns[start:]
        previous = turns[-1] if turns else ""
        continuing = _matches(current, _FOLLOW_UP) or override
        if override and _matches(current, ("我需要核对", "我要核对", "核对我的", "check my work")):
            intent = "verification"
        if not intent and current in {"对吗", "正确吗", "行吗", "right", "correct"} and re.search(
            r"我选|我算|我认为|我写|我的答案|i got|i chose|=", previous
        ):
            intent = "verification"
        if not intent and continuing:
            for turn in reversed(turns):
                prior = _goal(turn)
                if not prior and _matches(turn, _FOLLOW_UP):
                    continue
                if prior in {"learning", "verification"}:
                    intent = "learning"
                elif prior and not override:
                    intent = prior
                break
        intent = intent or "other"
        guide = intent in {"verification", "learning"}
        context, level, knowledge = "absent", "L0", "unknown"
        if guide:
            explicit = _matches(current, _STUDY) or _matches(previous, _STUDY)
            confused = _matches(current, _CONFUSION)
            retry = _matches(current, _PRACTICE)
            related = continuing or confused
            if retry or (related and _matches(previous, LEARNING_HINTS)):
                explicit = True
            context = "explicit" if explicit else "inferred"
            progress = _matches(current, ("我理解了", "我懂了", "我会了", "i understand now"))
            worked_step = bool(re.search(r"所以|因此|由此|算出|得到|=|\btherefore\b", previous))
            if confused:
                knowledge, level = "confused", "L3"
                rationale = "The current turn expresses confusion. Ask one diagnostic question."
            elif intent == "verification":
                level = "L1"
                rationale = "The user requests a check of their work."
            elif retry and (progress or worked_step):
                knowledge, level = "partial", "L1"
                rationale = "The user reports progress or showed a step and requests independent practice."
            else:
                level = "L2"
                rationale = "The user requests a learning explanation or a guided next step."
            evidence.append(rationale)
        elif intent == "debugging":
            rationale = "Current message requests troubleshooting."
            evidence.append(rationale)
        elif intent in {"creation", "information"}:
            rationale = "Current message requests an editing, conversion or information task."
            evidence.append(rationale)
        else:
            rationale = "No clear learning evidence. Default to low intervention."

        if override:
            evidence.append("User asked for a direct answer.")

        mastery = 0.35 if guide else 0.8
        return GateDecision(
            explicit_student_status=student_status,  # type: ignore[arg-type]
            learning_context=context,  # type: ignore[arg-type]
            task_intent=intent,  # type: ignore[arg-type]
            knowledge_state=knowledge,  # type: ignore[arg-type]
            is_learning_mode=guide,
            mastery_level=mastery,
            intervention_level=level,  # type: ignore[arg-type]
            should_guide=guide,
            checkpoint_question="你能先说出这道题已知条件和要求的结果吗？" if guide else "",
            rationale=rationale,
            confidence=0.55,
            evidence=evidence or ["Heuristic assessment based on current message."],
            fallback_used=True,
        )

    def _validate(self, payload: dict[str, Any]) -> None:
        errors = sorted(self.validator.iter_errors(payload), key=lambda item: item.path)
        if errors:
            raise ValueError(errors[0].message)


def is_self_verification(message: str) -> bool:
    return _verification(_request_text(normalize(message)))


def _raise_self_verification(decision: GateDecision, message: str) -> GateDecision:
    if not is_self_verification(message):
        return decision
    decision.task_intent = "verification"
    decision.is_learning_mode = True
    if decision.learning_context == "absent":
        decision.learning_context = "inferred"
    if decision.intervention_level == "L0":
        decision.intervention_level = "L1"
    decision.should_guide = True
    if "verify the user's own" not in decision.rationale.lower() and "核对" not in decision.rationale:
        decision.rationale = (
            decision.rationale + " User is checking their own approach or answer, so intervention stays at L1 or above."
        ).strip()
    if "Current message asks to verify the user's own idea, solution, or answer." not in decision.evidence:
        decision.evidence.append("Current message asks to verify the user's own idea, solution, or answer.")
    return decision


def _normalize_gate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    data = dict(payload)
    if data.get("explicit_student_status") not in {"student", "non_student", "unknown"}:
        data["explicit_student_status"] = "unknown"
    if data.get("learning_context") not in {"explicit", "inferred", "absent"}:
        data["learning_context"] = "inferred"
    if data.get("task_intent") not in {
        "learning", "verification", "debugging", "creation", "information", "other"
    }:
        data["task_intent"] = "other"
    if data.get("knowledge_state") not in {"mastered", "partial", "confused", "unknown"}:
        data["knowledge_state"] = "unknown"
    if data.get("intervention_level") not in {"L0", "L1", "L2", "L3"}:
        data["intervention_level"] = "L1" if data["task_intent"] == "verification" else "L0"
    data["is_learning_mode"] = bool(
        data.get("is_learning_mode", data["task_intent"] in {"learning", "verification"})
    )
    try:
        data["mastery_level"] = min(1.0, max(0.0, float(data.get("mastery_level", 0.4))))
    except (TypeError, ValueError):
        data["mastery_level"] = 0.4
    data["should_guide"] = bool(data.get("should_guide", data["intervention_level"] != "L0"))
    data["checkpoint_question"] = str(data.get("checkpoint_question") or "")
    data["rationale"] = str(data.get("rationale") or "Gate model returned a partial structured decision.")
    try:
        data["confidence"] = min(1.0, max(0.0, float(data.get("confidence", 0.45))))
    except (TypeError, ValueError):
        data["confidence"] = 0.45
    evidence = data.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        data["evidence"] = ["Gate model returned a partial JSON object."]
    else:
        data["evidence"] = [str(item) for item in evidence]
    data["fallback_used"] = bool(data.get("fallback_used", False))
    return data


def _extract_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        raise ValueError("Gate model did not return JSON.")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("Gate model JSON was not an object.")
    return data
