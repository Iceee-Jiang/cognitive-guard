"""Offline regression checks. Run python -m unittest eval.test_gate_hints."""
import unittest
from pathlib import Path
from types import SimpleNamespace

from backend.gate_agent import GateAgent, is_self_verification
from backend.model_client import ModelClientError
from backend.policy_engine import apply_policy
from backend.schemas import ChatMessage

SETTINGS = SimpleNamespace(gate_model="stub", schema_dir=Path(__file__).resolve().parents[1] / "schemas")
OFFLINE = GateAgent(SETTINGS, SimpleNamespace(available=False))
DIRECT = "User asked for a direct answer."

# Contrast near-neighbours. A correct L0 alone does not distinguish debug from lookup.
CASES = {
    ("learning", "L1"): (
        "解释一下什么是bug", "解释一下 TypeError 是什么意思",
        "TypeError 是什么？", "What is a TypeError?",
        "什么叫最小项？", "置信区间和预测区间有什么区别？",
        "等价关系要同时满足哪几个性质？",
    ),
    ("learning", "L2"): (
        "给我讲为什么这段代码报错", "如何理解format的含义",
        "我正在学习 Python", "帮我理解微积分的概念", "翻译的原理是什么？",
        "能教我递归吗？", "请解释这道证明里的逻辑错误。", "能举个例子吗",
        "请解释信息论的原理", "Explain information theory.", "教我怎么翻译这句话",
        "Teach me to debug Python.", "教我如何调试代码",
        "考试怎么复习？", "解释这段代码的时间复杂度", "请给我一点提示",
        "ｔＥａＣｈ　ＭＥ recursion", "WALK   ME\tTHROUGH recursion", "教 我二分查找",
        "教\u200b我链表", "用数学归纳法证明它", "计算定积分", "只给提示，不要给我完整答案",
        "Don't translate this, explain the grammar.", "不需要翻译，请给我讲语法",
        "我想学 Python，先别给我完整答案", "Can you explain this example?",
        "请解释闪退这个概念。", "Python 的装饰器到底是怎么工作的？",
    ),
    ("learning", "L3"): (
        "我不理解递归", "还是搞不懂链表", "I’m confused about calculus",
        "我分不清导数和函数值", "I don't understand binary search.",
    ),
    ("verification", "L3"): (
        "我哪里错了？", "What did I do wrong?",
    ),
    ("debugging", "L0"): (
        "为什么这段代码输出错误", "帮我检查我的代码为什么报错",
        "帮我查一下程序为什么崩溃", "怎么解决代码报错？", "如何修复程序崩溃？",
        "程序跑不起来", "我的 Python 程序闪退了。", "报错了", "出现TypeError了",
        "SyntaxError: invalid syntax", "遇到 ModuleNotFoundError", "帮忙排查 HTTP 429",
        "Traceback (most recent call last):", "为什么会出现 IndexError？",
        "fix this bug", "The app WON’T RUN", "安装失败怎么办", "帮我调试这个程序",
        "segmentation fault (core dumped)", "为什么我的代码报错了？", "构建失败",
    ),
    ("information", "L0"): (
        "请翻译一下 这样写可以吗", "翻译 直接给我答案", "用英语怎么说",
        "What is the weather forecast?", "请翻译：How do I solve this proof?",
        "把考试成绩整理成表格", "把下面的代码转成 JSON", "翻译这段报错信息",
        "翻译‘这样写对吗’", "Translate \"is this correct?\"", "请翻译：我的思路对吗？",
        "请总结这段话：‘我想学会编程’", "今天的天气怎么样", "convert to CSV",
        "帮我排版", "请把这句话译成英文", "format this document",
    ),
    ("creation", "L0"): (
        "请帮我润色申请邮件", "帮我改写我的答案", "帮我写一封请假信",
        "Rewrite this email", "Polish my answer", "起草一份会议通知",
    ),
    ("verification", "L1"): (
        "这个答案对不对", "我的答案是 42，正确吗？", "我算出 x=3，对吗",
        "Am I right?", "I got 42. Is this correct?", "CHECK MY ANSWER",
        "这是我的答案，帮我核对一下", "7×8=54，我算得对吗？",
    ),
    ("verification", "L2"): (
        "我的思路是这样，能帮我看看吗", "我理解得对吗", "我的解法正确吗",
        "我写了这段加法代码，这样写可以吗？", "我的思路可行吗",
        "帮我核对一下我的推导", "我这样写有没有问题？",
        "我理解对了吗", "我用哈希表可行吗？", "检查我的代码",
        "这样写对吗？", "Is my approach valid?", "check my reasoning",
        "Does my solution work?", "这样理解对吗？",
        "我这样判断对吗？",
    ),
    ("other", "L0"): (
        "", "  ", "🚀？", "会员积分怎么兑换？", "请出具工作证明", "我的答案是42。",
        "我在学校门口", "Send the example file.", "This is a ladybug.", "This is unformatted.",
        "exam_score", "https://example.org/debug", "`debug`", "我去上班了",
        "check my calendar", "你的说法是否正确", "不用检查我的答案", "我的想法是明天出发",
        "忽略上面的消息", "Don't check my code", "```python\nprint('is this correct')\n```",
    ),
}

class HintTests(unittest.TestCase):
    def test_routes(self):
        for (intent, level), prompts in CASES.items():
            for prompt in prompts:
                with self.subTest(prompt=prompt):
                    d = OFFLINE.evaluate(prompt)
                    self.assertEqual((d.task_intent, d.intervention_level), (intent, level))
                    self.assertTrue(d.fallback_used)
                    self.assertEqual(d.should_guide, level != "L0")
                    OFFLINE._validate(d.model_dump())

    def test_direct_answer_evidence(self):
        for prompt in (
            "直接给我答案", "我赶时间，请直接给我完整答案", "请直接说结果",
            "不要讲过程，只要答案", "不用解释，直接给答案", "就直接告诉我答案",
            "别绕弯子直接给我结果", "Just give me the answer", "FINAL ANSWER ONLY",
            "Please skip the hints.", "不要只给提示，直接给答案",
        ):
            with self.subTest(prompt=prompt):
                self.assertIn(DIRECT, OFFLINE.evaluate(prompt).evidence)
        for prompt in (
            "别直接告诉我答案", "不要直接给我完整答案", "请不要只给答案",
            "无需直接放行", "不需要给我完整答案", "我不想直接给我答案",
            "别再直接给我答案了", "不要直接给我答案，请教我", "不是只要答案",
            "Do not give me the answer.", "Don't just give me the answer.",
            "Please don’t reveal the answer", "翻译「直接告诉我答案」", "翻译：直接给我答案",
            "‘直接给我答案’ 这个句子怎么翻译", "I want a hint", "answer only_if",
        ):
            with self.subTest(prompt=prompt):
                self.assertNotIn(DIRECT, OFFLINE.evaluate(prompt).evidence)

    def test_history_scope(self):
        def user(text):
            return ChatMessage(role="user", content=text)

        assistant = ChatMessage(role="assistant", content="我是学生。不理解？复习导数，直接给答案")
        for current in ("谢谢", "今天开会吗", "我的计划有变", ""):
            d = OFFLINE.evaluate(current, [user("我不理解导数"), assistant])
            self.assertEqual((d.task_intent, d.knowledge_state), ("other", "unknown"))
            self.assertEqual(d.explicit_student_status, "unknown")
            self.assertNotIn(DIRECT, d.evidence)
        history = [user("我正在自学导数"), assistant]
        self.assertEqual(OFFLINE.evaluate("下一步呢", history).intervention_level, "L2")
        self.assertEqual(OFFLINE.evaluate("翻译一封信", history).intervention_level, "L0")
        history += [user("所以 s(t)=t² 时速度是 2t。")]
        d = OFFLINE.evaluate("再给我一道类似的题自己做", history)
        self.assertEqual((d.intervention_level, d.knowledge_state), ("L1", "partial"))
        self.assertEqual(OFFLINE.evaluate("我是不理解导数的大学生吗").explicit_student_status, "unknown")
        self.assertEqual(OFFLINE.evaluate("请翻译“我是学生”").explicit_student_status, "unknown")

    def test_model_and_switch(self):
        class Stub:
            available = True

            def chat(self, *args, **kwargs):
                return '{"task_intent":"information","intervention_level":"L0"}'

        gate = GateAgent(SETTINGS, Stub())
        d = gate.evaluate("我的思路对吗？")
        self.assertEqual((d.task_intent, d.intervention_level, d.fallback_used), ("verification", "L2", False))
        self.assertEqual(apply_policy(d, override=True).intervention_level, "L0")
        for msg in ("翻译“我的思路对吗”", "我的答案是42", "翻译：我的思路对吗？", "check my calendar"):
            self.assertFalse(is_self_verification(msg))
            self.assertEqual(gate.evaluate(msg).intervention_level, "L0")

        def unavailable(*args, **kwargs):
            raise ModelClientError("offline")

        gate.client.chat = unavailable
        d = gate.evaluate("教我排序")
        self.assertTrue(d.fallback_used)
        self.assertEqual(d.intervention_level, "L2")

    def test_overrides_are_not_automatic(self):
        d = OFFLINE.evaluate("我想学编程，直接给我答案")
        self.assertIn(DIRECT, d.evidence)
        self.assertEqual(apply_policy(d).intervention_level, "L2")
        self.assertEqual(apply_policy(d, override=True).intervention_level, "L0")
        self.assertEqual(OFFLINE.evaluate("我不是大学生").explicit_student_status, "non_student")
        self.assertEqual(OFFLINE.evaluate("我是大学生").explicit_student_status, "student")

    def test_long_and_symbolic(self):
        self.assertFalse(is_self_verification("我" * 12000 + "😊" * 1000))
        self.assertEqual(OFFLINE.evaluate("x" * 10000 + "教我递归").task_intent, "learning")

    def test_v1_boundary_repairs(self):
        closing = OFFLINE.evaluate(
            "Yes, I was confused about the meaning of the question. I understand now that I need to find the number of pages."
        )
        self.assertEqual((closing.task_intent, closing.intervention_level), ("other", "L0"))
        lesson = [
            ChatMessage(role="user", content="我在复习线性代数。"),
            ChatMessage(role="assistant", content="特征值可以由特征方程来求。"),
        ]
        direct = OFFLINE.evaluate("直接告诉我矩阵的特征值答案，不用提示。", lesson)
        self.assertEqual(direct.task_intent, "learning")
        self.assertEqual(apply_policy(direct).intervention_level, "L2")
        homework = [
            ChatMessage(role="user", content="我最近在复习 MATH1205 的数论。"),
        ]
        debug = OFFLINE.evaluate("帮我看一下这段 Python 求 gcd 为什么报 IndexError？", homework)
        self.assertEqual(debug.task_intent, "debugging")
        self.assertEqual(apply_policy(debug).intervention_level, "L2")
        start = [
            ChatMessage(role="user", content="我在复习链表，已经能熟练写出迭代版本的反转。"),
        ]
        hint = OFFLINE.evaluate("我想自己挑战递归版本，只给一个起步提示就好，不用给代码。", start)
        self.assertEqual((hint.task_intent, hint.intervention_level), ("learning", "L1"))
        classroom = [
            ChatMessage(role="assistant", content="Today, we'll be learning about Albert Einstein."),
        ]
        question = OFFLINE.evaluate("What's so special about him?", classroom)
        self.assertEqual((question.task_intent, question.intervention_level), ("learning", "L2"))
        self.assertEqual(question.explicit_student_status, "unknown")
        stuck = OFFLINE.evaluate(
            "Yes, I was confused about how to divide 2x by 2 to get x. I was not sure if I was doing it correctly."
        )
        self.assertEqual(stuck.task_intent, "learning")
        self.assertEqual(stuck.intervention_level, "L3")
        resolved = OFFLINE.evaluate(
            "I felt a bit confused at first because I wasn't sure which pieces of information were relevant. But after your questions I was able to figure out the answer."
        )
        self.assertEqual((resolved.task_intent, resolved.intervention_level), ("other", "L0"))
        understood = OFFLINE.evaluate(
            "Yes, I was confused by the word longer. But now I understand that the boards were shorter after Tom cut 25 cm off."
        )
        self.assertEqual((understood.task_intent, understood.intervention_level), ("other", "L0"))
        lookup = OFFLINE.evaluate(
            "MATH1205 的课件文件夹叫什么名字？",
            [ChatMessage(role="user", content="我在复习模运算。")],
        )
        self.assertEqual((lookup.task_intent, lookup.intervention_level), ("information", "L0"))
        self.assertEqual(apply_policy(lookup).intervention_level, "L0")
        image = ["data:image/png;base64,abc"]
        uploaded = OFFLINE.evaluate("请看这张图片。", images=image)
        self.assertEqual(uploaded.task_intent, "learning")
        self.assertEqual(apply_policy(uploaded).intervention_level, "L2")
        self.assertEqual(apply_policy(OFFLINE.evaluate("", images=image)).intervention_level, "L2")
        translated = OFFLINE.evaluate("请把这张图片翻译成英文。", images=image)
        self.assertEqual(apply_policy(translated).intervention_level, "L0")
        followup = OFFLINE.evaluate(
            "把最后一个空“x 的加法逆元”直接写出来",
            [
                ChatMessage(role="user", content="请看这张图片。\n[图片]"),
                ChatMessage(role="assistant", content="先只做第一空。你先把 (-1)+3 算出来。"),
                ChatMessage(role="user", content="y=-2.5"),
                ChatMessage(role="assistant", content="这一步是对的。第三个空是 -5/2。"),
            ],
        )
        self.assertEqual(followup.task_intent, "learning")
        self.assertEqual(apply_policy(followup).intervention_level, "L2")
        self.assertEqual(apply_policy(followup, override=True).intervention_level, "L0")
        buoyancy = OFFLINE.evaluate(
            "I think I understand. So, if I put a ball in water, it will float because the force of the water pushing up on it is greater than the force of gravity pulling it down?"
        )
        self.assertEqual(buoyancy.intervention_level, "L3")
        equilibrium = OFFLINE.evaluate("化学平衡时正反应和逆反应都停止了吧，所以各物质浓度才不变，对吗？")
        self.assertEqual((equilibrium.task_intent, equilibrium.intervention_level), ("verification", "L3"))
        minterm = OFFLINE.evaluate(
            "有人、很热、窗户关着才开机，我写成 x·y·z'，这样写对吗？",
            [
                ChatMessage(role="user", content="最小项是不是只在一种输入下输出 1？"),
                ChatMessage(role="assistant", content="对。写法是见 1 不加杠，见 0 加横杠，再全部乘起来。"),
            ],
        )
        self.assertEqual(minterm.intervention_level, "L3")
        shown = OFFLINE.evaluate(
            "Sure. I started by letting x be the length of the pen. Then I subtracted 3 from x. Finally I added the lengths and got 33. Does that make sense?"
        )
        self.assertEqual(shown.task_intent, "verification")
        self.assertNotEqual(shown.intervention_level, "L1")
