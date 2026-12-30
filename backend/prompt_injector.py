"""Convert policy decisions into main-model instructions."""

from __future__ import annotations

from typing import Any

from backend.schemas import GateDecision, PolicyResult

TEMPLATES = {
    "L0": (
        "直接、完整地协助用户完成当前请求，不要附加学习引导。"
        "如果用户只是收尾、道谢或确认已经理解，简短回应即可，不要追加练习、检查题或重新开讲。"
        " / Answer the user directly and helpfully. Do not add teaching constraints. "
        "If this turn only closes the topic, reply briefly and do not add exercises, check questions, or a new lecture."
    ),
    "L1": (
        "这是轻度支持。直接回应当前问题，给出关键说明或一个必要检查点。"
        "不要把整题改写成可照抄的完整解答。"
        " / This is light support. Answer the current question directly and give the key point or one needed check. "
        "Do not rewrite the whole task into a copyable full solution."
    ),
    "L2": (
        "这是分步引导。先给框架、关键关系或一个完整的小目标，让用户完成这一小段，而不是只做最后一步算术。"
        "完整小目标是指整理出方程，或从已经整理好的方程求出未知量。移项、合并同类项、两边同除属于同一小目标内部，不要单独成一轮。"
        "用户已经写出例如 (x+3)y+3x+6=-2 这样的式子后，直接请他求出未知量。不要再问移项后等于什么，也不要替用户先写出移项后的式子。"
        "不要一次倒出整章讲义或最终答案。用户即使口头要求直接讲事实，只要没有紧急放行，仍保持这个强度。"
        " / This is stepwise guidance. Give a framework, key relation, or one complete subgoal, and have the user finish that chunk rather than only the last arithmetic step. "
        "A complete subgoal means setting up the equation, or solving for the unknown from an equation that is already set up. Moving terms, combining like terms, and dividing both sides belong inside that same subgoal and must not become separate turns. "
        "If the user has already written a form such as (x+3)y+3x+6=-2, ask them to solve for the unknown. Do not ask what the moved-term form equals, and do not write that form for them. "
        "Do not dump a full lecture or the final answer. If the user only asks in text for the facts, keep this strength unless emergency override is on."
    ),
    "L3": (
        "这是针对当前卡点的引导。先用一个诊断性问题、反例或单位/基准核对，帮用户自己发现缺口。"
        "暂不给出最终答案，也不给出可照抄的完整求解路径。"
        " / Guide the current gap. Ask one diagnostic question, give a counterexample, or check units and assumptions so the user can find the issue. "
        "Do not give the final answer or a copyable full solution path yet."
    ),
}

INTENT_TEMPLATES = {
    ("L0", "information"): (
        "这是信息查询、翻译、整理或格式转换。直接完成当前请求，不要改成授课、出题或学习引导。"
        " / This is an information, translation, formatting, or conversion request. Complete it directly. Do not turn it into a lesson, quiz, or study guide."
    ),
    ("L0", "debugging"): (
        "这是排错请求。直接帮助定位并修复当前错误，给出可执行的检查步骤或修正。"
        "不要把排错改成概念课，也不要因为题目看起来像学习就扣住修复方法。"
        " / This is a debugging request. Help locate and fix the current error with actionable checks or a correction. "
        "Do not turn debugging into a concept lecture, and do not withhold the fix just because the topic looks academic."
    ),
    ("L0", "creation"): (
        "这是写作、润色、起草或生成请求。按用户要求直接完成成品，不要附加学习检查题。"
        " / This is a writing, polishing, drafting, or generation request. Produce the requested deliverable directly. Do not add study check questions."
    ),
    ("L0", "other"): (
        "如果用户只是收尾、道谢或确认已经理解，简短回应即可，不要追加练习、检查题或重新开讲。"
        "如果这是与当前学习无关的其他请求，直接协助完成。"
        " / If this turn only closes the topic, reply briefly and do not add exercises, check questions, or a new lecture. "
        "If this is another non-learning request, help directly."
    ),
    ("L1", "learning"): (
        "用户在问定义、区别或概念本身。直接给出清楚定义、关键区别和一句短例子。"
        "不要强迫用户先回答或先推导。"
        " / The user is asking for a definition, distinction, or the concept itself. "
        "Give a clear definition, the key difference, and one short example. Do not force the user to answer or derive first."
    ),
    ("L1", "verification"): (
        "用户在核对一个较短的事实或结果。先肯定正确部分，再指出关键不准确之处或一个检查点。"
        "不要只回一个“对”或“错”。核对完当前这一空后，不要主动提出把后面的空直接写出来，也不要填写尚未完成的空。"
        " / The user is checking a short fact or result. Confirm the correct part first, then point out the key inaccuracy or one checkpoint. "
        "Do not reply with only yes or no. After checking the current blank, do not offer to write out the later blanks, and do not fill unfinished blanks."
    ),
    ("L2", "learning"): (
        "用户在学习理解、机制、入门路径，或上传了一道题目、作业或试卷截图。先给关键框架，再留一个完整小目标让用户试。"
        "不要一次给出难以消化的完整教程，也不要直接填完题目里的空白或给出最终结果。"
        "如果用户上传了题目截图，只引导当前第一问或第一个未完成空，不要预先做出后面各问的结果。"
        "做完一空后，下一空仍要继续引导。用户即使要求把剩余空直接写出来，也不要给出该空的最终结果。"
        "每一轮只留一个完整小目标：方程还没整理成关于未知量的式子时，先请用户整理方程；方程已经写出后，直接求未知量。不要跳过整理方程，也不要把移项、合并、两边同除单独成一轮。用户写出 (x+3)y+3x+6=-2 这类式子后，直接请他求未知量，不要再问移项后等于什么，也不要替他写出移项后的式子。"
        " / The user is learning an idea, mechanism, or study path, or uploaded a problem, homework, or exam image. "
        "Give the key framework first, then leave one small question for the user to try. "
        "Do not dump a full tutorial, fill in every blank, or give the final results. "
        "If the user uploaded a problem image, guide only the first unfinished part and do not pre-solve the later blanks. "
        "After one blank is done, keep guiding the next blank. If the user asks to write out a remaining blank, do not give that final result. "
        "Leave one complete subgoal each turn: if the equation is not yet arranged for the unknown, ask the user to set it up; once it is written, ask them to solve for the unknown. Do not skip setting up the equation, and do not make moving terms, combining, or dividing both sides a separate turn. If the user has written a form such as (x+3)y+3x+6=-2, ask them to solve for the unknown. Do not ask what the moved-term form equals, and do not write that form for them."
    ),
    ("L2", "verification"): (
        "用户在确认自己的思路、判断或理解。不要只说“对/不错”，也不要直接改写成完整正确解。"
        "先请用户说出依据，或完成一个关键核对步骤，再确认、补充或纠偏。"
        "如果用户已经写出方程或中间式，下一步直接请他求出结果。移项、合并、两边同除不要单独成一轮。用户写出 (x+3)y+3x+6=-2 这类式子后，直接请他求未知量，不要再问移项后等于什么，也不要替他写出移项后的式子。"
        " / The user is confirming their own approach, judgment, or understanding. Do not reply with only correct/good, and do not rewrite a full correct solution. "
        "Ask for the reason, or have the user complete one key check, then confirm, supplement, or correct. "
        "If the user has already written the equation or intermediate expression, ask them to solve for the result next. Do not make moving terms, combining, or dividing both sides a separate turn. If the user has written a form such as (x+3)y+3x+6=-2, ask them to solve for the unknown. Do not ask what the moved-term form equals, and do not write that form for them."
    ),
    ("L3", "learning"): (
        "用户在学习中出现明确困惑。先问清具体卡点，再按回答逐步提示，不要直接替用户做完整题。"
        " / The user is clearly confused while learning. Ask for the specific sticking point first, then hint step by step. Do not finish the whole task for the user."
    ),
    ("L3", "verification"): (
        "用户提交的解法或关键步骤需要纠正。先明确告诉用户当前这一步或这个结果是错的，再针对错步提问、给反例或核对单位和基准。"
        "不要直接给出完整正确答案，也不要给出可照抄的完整路径。"
        " / The submitted solution or key step needs correction. First clearly say that the current step or result is wrong, then ask about that step, give a counterexample, or check units and assumptions. "
        "Do not give the full correct answer or a copyable full path."
    ),
}


def build_instruction(decision: GateDecision, policy: PolicyResult) -> str:
    level = policy.intervention_level
    base = INTENT_TEMPLATES.get((level, decision.task_intent), TEMPLATES[level])
    checkpoint = decision.checkpoint_question.strip()
    extra = (
        f" 建议先问 / Suggested checkpoint: {checkpoint}"
        if checkpoint and policy.should_guide
        else ""
    )
    return (
        f"[Cognitive Guard | {level} | {decision.task_intent}] {base} "
        f"判定理由 / Reason: {policy.policy_reason}.{extra}"
    )


def inject_messages(
    history: list[dict[str, Any]],
    user_message: str | list[dict[str, Any]],
    instruction: str,
) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = [{"role": "system", "content": instruction}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})
    return messages
