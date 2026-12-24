"""Scope text for deterministic Gate hints only. Never change the model's input."""
from __future__ import annotations

import re
import unicodedata

# Bound quotation spans to lines and exclude URLs/code before looking for commands.
_QUOTED = re.compile(
    r'```[\s\S]*?(?:```|\Z)|`[^`\n]*`|“[^“”\n]*”|‘[^‘’\n]*’|「[^「」\n]*」|『[^『』\n]*』'
    r'|"[^"\n]*"|(?<![a-z])\x27[^\x27\n]*\x27(?![a-z])|https?://\S+|^[ \t]*>[^\n]*',
    re.MULTILINE,
)
# Distinguish instructions the user makes from reported/conditional ones.
_REPORTED = re.compile(
    r"(?:他|她|老师|同学|朋友|用户|同事|客服|导师|教练|室友|家长|客户|网友|老板|助教|队友|别人|他们|她们|对方|上次你)"
    r"(?:昨天|上次|刚才|曾经|之前|刚刚|曾|也|又|还)?(?:跟我|对我|曾经)?"
    r"(?:说|问|要求|让|告诉|建议|希望|直接给)"
    r"|(?:如果|假如|假设|比如|举例)(?:我|有人|用户)?(?:说|问|要求|想|要|让)"
    r"|(?:原文|示例|例句|引用|样例|聊天记录|示范|邮件内容)\s*:"
    r"|\b(?:he|she|they|you|my (?:teacher|friend|colleague)|someone|the user)"
    r" (?:just |once )?(?:said|says|asked|asks|told|wrote|wanted)\b"
    r"|\b(?:if i (?:say|ask)|example:|quoted text:)"
)
# Keep unresolved or hypothetical statuses. Only close the matching clause.
_DONE = re.compile(
    r"(?:考试|作业|测验|练习|任务|课程|翻译|测试|学习|复习|这题|题目)"
    r"(?:都|已经|已|刚刚|刚|终于|全|早就){0,3}(?:结束|完成|做完|交了|提交了|搞定|通过了)"
    r"|(?:考完试|交完作业|写完作业|下课了|已经学会了|终于明白了)"
    r"|(?:不再|没有|没)(?:再)?(?:报错|闪退|崩溃)了|(?:bug|问题|报错)消失了"
    r"|(?:bug(?![a-z0-9_])|报错|错误|故障|异常|问题|崩溃|闪退|代码|程序|程序包)"
    r"[ \t]*(?:已经|已|刚|终于|都|完全|被我|被|我|又|刚刚|彻底){0,4}(?:解决|修好|修复|排除|搞定|恢复正常|能跑了)"
    r"|(?:修好|修复|解决)了(?:这个|那个|所有|一个|之前的)?(?:bug|报错|问题|错误)"
    r"|\b(?:the |my )?(?:bug|error|crash|issue|problem|exam|test|lesson|homework)"
    r" (?:is |was |has been |already |now ){0,3}(?:fixed|solved|resolved|over|finished|done)\b"
    r"|\b(?:i |we )(?:already )?(?:fixed|solved|resolved) (?:the |my |this )?(?:bug|error|issue)\b"
    r"|\b(?:i'm|i am) done with (?:my |the )?(?:exam|homework|test|lesson)\b"
)
_REOPEN = re.compile(
    r"还没|没有(?!再?(?:报错|闪退|崩溃)了)|尚未|未能|没能|并未|未解决|还在|依然|依旧|仍然|又报|再次|怎么办|了吗|了没"
    r"|怎么|如何|为什么|能否|是否|如果|假如|别忘|请|帮我|\b(?:not|never|still|if|why|how)\b"
)
_SWITCH = re.compile(
    r"(?:换个话题|换个问题|换话题|我改主意了|改成帮我|(?:^|[,。!?;])算了(?=[,。!?;]|$)|但现在|现在改为|先不管之前的)"
    r"|\b(?:new topic|never mind|forget that|i changed my mind)\b"
    r"|(?:^|[,.!?;])\s*(?:actually|instead)\b(?=\s|,)"
)
_BOUNDARY = re.compile(r"[,;。!?\n]+|(?<!\d)\.(?=\s|$)|(?=但是|不过|但我|而是|\bbut\b)")
_RESET = re.compile(r"换个话题|换个问题|换话题|先不管之前的|\b(?:new topic|forget that)\b")


def normalize(message: str) -> str:
    text = unicodedata.normalize("NFKC", message).casefold()
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    text = _QUOTED.sub(" ", text).replace("’", "'")
    text = re.sub(r"(?<=[一-鿿])[ \t]+(?=[一-鿿a-z])", "", text)
    # Keep a reporting verb and its following payload in the same clause.
    text = re.sub(r"(?<=说),|(?<=问),|(?<=said),|(?<=asked),", ":", text)
    text = re.sub(r"\b(?:expalin|explan|exlpain|explainn)\b", "explain", text)
    text = re.sub(r"\b(?:trasnlate|transalte|tranlsate)\b", "translate", text)
    text = text.replace("帮我检察一下", "帮我检查一下")
    # A polite 能不能问句 is not a refusal. Preserve negatives like 不能直接给答案.
    text = text.replace("能不能", "能否").replace("可不可以", "可否")
    return text.strip()


def changed_topic(text: str) -> bool:
    return bool(_RESET.search(text))


def active_text(text: str) -> str:
    """Keep original order and punctuation for bounded self-check patterns."""
    parts = []
    start = 0
    for boundary in _BOUNDARY.finditer(text):
        parts.append(_active_clause(text[start:boundary.start()]))
        parts.append(boundary.group())
        start = boundary.end()
    parts.append(_active_clause(text[start:]))
    remaining = "".join(parts)
    # A later correction supersedes an earlier request, including direct-answer requests.
    offset = 0
    for marker in _SWITCH.finditer(remaining):
        offset = marker.end()
    return " ".join(remaining[offset:].split()).strip(" ,。;!?")


def _active_clause(clause: str) -> str:
    report = _REPORTED.search(clause)
    if report:
        clause = clause[:report.start()]
    if _DONE.search(clause) and not _REOPEN.search(clause):
        return ""
    # Background mentions of school supplies / schedules should not eclipse a task.
    clause = re.sub(r"((?:忘了带|忘带|没带|买了|带好))(?:考试|练习|上课)用", r"\1", clause)
    clause = re.sub(r"(?:作业|考试|练习)还没开始", "", clause)
    return clause
