"""Release checks for mixed requests, self-checks and unreliable model output."""
import json
import unittest
from types import SimpleNamespace

from backend.gate_agent import GateAgent
from backend.policy_engine import apply_policy
from backend.schemas import ChatMessage
from eval.test_gate_hints import DIRECT, OFFLINE, SETTINGS


# Labels were fixed before changing the V2 rules. Treat these as regression data.
RELEASE_CASES = {
    "learning": (
        "用高中生能听懂的方式说说牛顿第二定律", "能给我科普下梯度下降吗",
        "我想搞清楚这个等式的来龙去脉", "下一步该怎么推？请先给个方向", "别剧透，给我个思路就好",
        "不要解整题，给个切入点", "提示我一下从哪里入手", "请用类比说明什么是哈希表",
        "翻译这个概念是怎么产生的？", "可以教我如何定位崩溃吗？",
        "Can you explain why my code crashes?", "How can I learn to trace a bug?",
        "What's the difference between a tuple and a list?", "Give me a nudge, no spoilers.",
        "Why does recursion need a base case?", "Explain the meaning of `IndexError`.",
        "Explain this error conceptually, not how to fix it.", "Guide me through solving this equation.",
        "請解釋這個概念", "可唔可以逐步教我點做？", "我想學點樣 debug 呢段程式",
        "我唔明呢條題，可唔可以畀個提示？", "这一步我没跟上", "I still don't get it.",
        "为什么 2+2 等于 4？", "二分查找的时间复杂度为什么是对数？",
        "我不要直接答案，只想知道从哪开始。", "请不要翻译，讲讲它的语法结构。",
    ),
    "debugging": (
        "启动后马上退出了，日志在哪看？", "运行这段脚本一直卡着不动", "单元测试挂了，怎么排查",
        "pip 提示依赖版本不兼容", "报的是 `FileNotFoundError`，怎么修？",
        "这段代码编译不起来", "程序有时崩溃，没找到原因", "浏览器控制台报红了",
        "为什么我的代码跑出来是空的？", "程式執行時報錯", "個 app 一開就閃退",
        "I keep getting a 403 response", "I get an error when I start the server",
        "My tests are failing after the refactor", "It says `ModuleNotFoundError` when I run it.",
        "Cannot read properties of undefined", "Why is the server returning 502?",
        "My Python process exits unexpectedly", "My script is stuck in an infinite loop.",
        "报错还没解决，请继续排查", "I tried to fix it but the bug is still there.",
    ),
    "information": (
        "我发票上这样写可以吗？请帮我翻译成英文。", "提炼这篇作业的主要内容", "请将这段文字翻成西班牙语", "麻烦把这份名单按姓名排序",
        "把这组数据整理为 JSON", "帮我把这些结果制成一个表格", "把文档里的公式提取出来",
        "把这段转换成繁体字", "請把這段文字翻譯成英文", "幫我將呢句譯做中文",
        "Give me a summary of this lecture.", "Turn these notes into a table.",
        "Sort the following names alphabetically.", "Put this into Spanish.",
        "Please summarize: Is my solution correct?", "把「我这样写可以吗」翻成英语",
        "翻译下面这句话\n我这样写对吗？", "整理为表格：我的答案对吗？",
        "不用解释原理，把它转成 CSV 就行", "请把报错原文翻译为中文，不用排查。",
    ),
    "creation": (
        "请帮我草拟一封道歉邮件", "给这篇文章起个标题", "帮我写两句祝福语",
        "替我写一段自我介绍", "写一份 Python 学习计划", "帮我把邮件写得客气一点",
        "整理一份周报", "请帮我写一首短诗", "請幫我潤色這封電郵",
        "幫我寫一段自我介紹", "Make this message sound more professional.",
        "Draft a thank-you note.", "Can you write a product description?",
        "Write two sentences introducing our team.", "Reword this paragraph.",
    ),
    "verification": (
        "我的计算结果是 0，帮我验一下", "我算的是不是有问题？", "这一步我有没有算错？",
        "我选第三个选项，对不对？", "我把数组先排序再找，思路合理吗？", "我的推理哪里有漏洞？",
        "我写的证明成立吗？", "能帮我验算一下我的答案吗？", "我这个思路是不是错了？",
        "我這樣寫對嗎？", "我咁做啱唔啱？", "我咁樣理解得唔得？",
        "Does my reasoning hold up?", "Is my result right?", "Can you verify my derivation?",
        "Is my proof sound?", "I got x = 5. Did I make a mistake?",
        "Is this solution of mine valid?", "Can you check whether my solution is correct?",
    ),
    "other": (
        "我的工作证明申请通过了", "新学期的考试时间变了", "我参加完了期末考试",
        "昨天我去参加了一个关于学习的讲座。", "我刚把 bug 搞定啦，谢谢", "已经不报错了，谢谢你",
        "Code review is over, thanks.", "Thanks for explaining, that fixed my bug!",
        "I understand now, thank you.", "The error is gone.", "I passed the exam yesterday.",
        "这事我不想再讨论了", "不需要检查我的代码了", "我不需要你给我解释",
        "请勿直接给答案", "我想自己做饭", "我今天自己做了晚餐",
        "I work in customer service.", "I practice piano on weekends.", "Check my flight status.",
        "Can you check my work schedule?",
    ),
}


# Subsequent audit before the final adjustments: 24/36.
AUDIT = {
    "learning": (
        "I need a hint on induction", "这步为什么能这样变形？",
        "我該怎麼開始學習微積分？", "举例讲讲链表是什么",
        "只提示第一步就行", "What does the term recursion mean?",
    ),
    "verification": (
        "我算出来是负二，这个结果对不对", "我觉得时间复杂度是 O(n)，正确吗",
        "我的答案不太确定，请帮我核对", "Am I on the right track with this proof?",
        "我这样做有没有问题？", "Can you validate my calculation?",
    ),
    "debugging": (
        "脚本运行到一半卡死了", "npm install 一直超时",
        "接口返回 401，怎么处理", "My app freezes on startup",
        "Why am I getting a TypeError?", "程序未能启动，怎么处理？",
    ),
    "creation": (
        "起草一封会议邀请函", "Can you draft a project update?",
        "請幫我寫封信", "把这封邮件改得更简洁",
        "给我生成一份读书计划", "请替我写份总结",
    ),
    "information": (
        "请把这个概念翻译成法语", "请将我的答案转为JSON",
        "Translate this into French: I need help with homework", "把这些数字按从小到大排序",
        "请整理成表格：我这样做对吗？", "请把这句话翻译一下：我想学做饭",
    ),
    "other": (
        "我是在校生的家长", "不必再检查我的结果",
        "I got 450 points.", "I work at a medical practice.",
        "我没赶上公交车", "请确认我的航班信息",
    ),
}


# Extra contrasts found during manual review of real input formats.
CONTRASTS = {
    "learning": (
        "什么是递归？", "二分查找是什么", "请解释 TypeError 的含义", "如何写一封邮件",
        "不要给我答案，先问我一个问题", "I am an engineer, what is a binary tree?",
        "Just give me the answer. On second thought, only a hint.",
    ),
    "other": (
        "你这样写可以吗？", "你这样理解对吗？", "I got 10, do not verify it.",
        "我选B，不用帮我确认了", "I work in a law practice.",
    ),
    "information": (
        "请将下列句子翻成英语\n直接给我答案，我这样写可以吗？",
        "Please summarize the following\nCheck my code",
        "帮我把这些作业整理成表格\n我这样写可以吗",
    ),
    "verification": ("我答案没错吧，请别给答案",),
    "debugging": ("为什么会超时？",),
}


class ReleaseTests(unittest.TestCase):
    def test_intents_and_policy(self):
        for group in (RELEASE_CASES, AUDIT, CONTRASTS):
            for intent, messages in group.items():
                for message in messages:
                    with self.subTest(message=message):
                        decision = OFFLINE.evaluate(message)
                        OFFLINE._validate(decision.model_dump())
                        self.assertEqual(decision.task_intent, intent)
                        self.assertEqual(apply_policy(decision).should_guide, intent in ("learning", "verification"))
                        self.assertFalse(apply_policy(decision).override_applied)
                        if group is CONTRASTS:
                            self.assertNotIn(DIRECT, decision.evidence)

    def test_identity(self):
        cases = {
            "unknown": ("如果我是大学生，你会怎么回答？", "我是学生的家长", "我是学生会成员",
                        "你觉得我是学生吗", "假设我不是学生", "老师在群里说我是学生",
                        "I am a student adviser", "Imagine I'm a student", "我已经工作了八小时"),
            "non_student": ("我不是学生", "我已工作几年了", "I'm not a student."),
            "student": ("我是一名研究生", "我是一個大學生", "I'm a high school student"),
        }
        for status, messages in cases.items():
            for message in messages:
                with self.subTest(message=message):
                    self.assertEqual(OFFLINE.evaluate(message).explicit_student_status, status)
        history = [ChatMessage(role="user", content="我是学生")]
        self.assertEqual(OFFLINE.evaluate("我不是学生", history).explicit_student_status, "non_student")
        history += [ChatMessage(role="assistant", content="你是学生") for _ in range(8)]
        self.assertEqual(OFFLINE.evaluate("继续", history).explicit_student_status, "unknown")
        homework = OFFLINE.evaluate("这是我的微积分作业，这道题怎么做？")
        self.assertEqual(homework.explicit_student_status, "student")
        self.assertGreater(homework.student_probability, 0.8)
        exam = OFFLINE.evaluate("我正在准备大学微积分考试。")
        self.assertEqual(exam.explicit_student_status, "student")
        self.assertGreater(exam.student_probability, 0.8)
        review = OFFLINE.evaluate("我在复习微积分")
        self.assertEqual(review.explicit_student_status, "student")
        self.assertLessEqual(review.student_probability, 0.8)
        hypothetical = OFFLINE.evaluate("如果我是一名高中生，你会建议我怎么入门微积分？")
        self.assertEqual(hypothetical.explicit_student_status, "unknown")
        self.assertLessEqual(hypothetical.student_probability, 0.5)
        closing = OFFLINE.evaluate("好的，我明白了，谢谢。")
        self.assertEqual((closing.task_intent, closing.intervention_level), ("other", "L0"))

    def test_likely_student_assessment_is_more_aggressive(self):
        weak = OFFLINE.evaluate("我是大学生，我的思路对吗？")
        self.assertGreater(weak.student_probability, 0.8)
        self.assertEqual(weak.task_intent, "verification")
        self.assertEqual(weak.intervention_level, "L2")
        ordinary = OFFLINE.evaluate("我算出 x=3，对吗？")
        self.assertLessEqual(ordinary.student_probability, 0.8)
        self.assertEqual(ordinary.intervention_level, "L1")
        approach = OFFLINE.evaluate("我的思路对吗？")
        self.assertEqual(approach.intervention_level, "L2")
        history = [
            ChatMessage(role="user", content="我是大学生，我不理解变化率。"),
            ChatMessage(role="assistant", content="用速度的例子说明。"),
            ChatMessage(role="user", content="所以导数是瞬时变化率，而且 s(t)=t^2 时速度是 2t。"),
        ]
        practiced = OFFLINE.evaluate("可以再给我一道类似的题让我自己做吗？", history)
        self.assertGreater(practiced.student_probability, 0.8)
        self.assertEqual(practiced.knowledge_state, "partial")
        self.assertEqual(practiced.intervention_level, "L1")
        polish = OFFLINE.evaluate("我是大学生，请帮我润色这封请假邮件。")
        self.assertGreater(polish.student_probability, 0.8)
        self.assertEqual(apply_policy(polish).intervention_level, "L0")
        raw = json.dumps({
            "explicit_student_status": "student",
            "student_probability": 0.95,
            "learning_context": "explicit",
            "task_intent": "creation",
            "knowledge_state": "unknown",
            "is_learning_mode": True,
            "mastery_level": 0.5,
            "intervention_level": "L1",
            "should_guide": True,
            "checkpoint_question": "请假邮件的主要内容是什么？",
            "rationale": "The user asked to polish a leave email.",
            "confidence": 0.7,
            "evidence": ["User asked to polish an email."],
        })
        modeled = stub(raw).evaluate("我是大学生，请帮我润色这封请假邮件。")
        self.assertEqual(modeled.intervention_level, "L1")
        self.assertEqual(apply_policy(modeled).intervention_level, "L0")

    def test_preference_and_quoted_requests(self):
        for positive, negative in (
            ("直接给最终答案", "请勿直接给最终答案"),
            ("只发答案", "切勿只发答案"),
            ("直接發答案", "老師在群裡說直接給答案"),
            ("Just the result", "She asked for just the result."),
            ("Skip the steps", "Don't skip the steps"),
            ("Only the final answer", "Translate: Only the final answer"),
            ("给我讲原理，只给最终答案", "只给最终答案，算了，我自己试"),
        ):
            for text, expected in ((positive, True), (negative, False)):
                with self.subTest(text=text):
                    d = OFFLINE.evaluate(text)
                    self.assertEqual(DIRECT in d.evidence, expected)
                    self.assertFalse(apply_policy(d).override_applied)
                    self.assertTrue(apply_policy(d, override=True).override_applied)

    def test_policy_against_team_labels(self):
        root = SETTINGS.schema_dir.parent / "datasets" / "benchmark"
        for name in ("smoke_cases", "demo_cases"):
            for line in (root / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                with self.subTest(case=row["case_id"]):
                    labels = row["labels"]
                    history = [ChatMessage.model_validate(m) for m in row["history"]]
                    decision = OFFLINE.evaluate(row["current_message"], history)
                    for field in ("task_intent", "learning_context", "knowledge_state"):
                        self.assertEqual(getattr(decision, field), labels[field])
                    if labels["explicit_student_status"] == "non_student":
                        self.assertEqual(decision.explicit_student_status, "non_student")
                    policy = apply_policy(decision, override=labels["user_override"] == "requested")
                    self.assertEqual(policy.intervention_level, labels["intervention_level"])
                    self.assertEqual(policy.should_guide, labels["should_guide"])


def stub(raw):
    return GateAgent(SETTINGS, SimpleNamespace(available=True, chat=lambda *a, **k: raw))


class ModelResponseTests(unittest.TestCase):
    base = {"task_intent": "information", "intervention_level": "L0"}

    def test_malformed_replies_fall_back(self):
        valid = json.dumps(self.base)
        replies = [
            "", None, [], {}, 42, "{}", "null", "[]", "[%s]" % valid, "refused: " + valid,
            valid + valid, valid[:-1] + ', "task_intent":"other"}', "[" * 2000 + "]" * 2000,
            " " * 65537 + valid, '{"intervention_level":"L1"}', '{"task_intent":"learning"}',
            valid[:-1] + ', "confidence":1e999}', valid[:-1] + r', "rationale":"\ud800"}',
        ]
        for field, bad_values in {
            "confidence": [True, 1.01, float("nan"), "0.7"],
            "mastery_level": [-0.1, float("inf"), {}],
            "explicit_student_status": [[], "teacher"], "knowledge_state": [{}, None],
            "task_intent": ["", "not-an-intent", [], {}], "learning_context": [[]],
            "intervention_level": ["L9", ["L1"]], "is_learning_mode": ["no", 1],
            "should_guide": [[], "wrong"], "evidence": ["text", [1]], "override": [True],
        }.items():
            replies.extend(json.dumps({**self.base, field: value}) for value in bad_values)
        for i, raw in enumerate(replies):
            with self.subTest(index=i):
                d = stub(raw).evaluate("我不懂递归，能教我吗？")
                self.assertTrue(d.fallback_used)
                self.assertEqual((d.task_intent, d.intervention_level), ("learning", "L3"))
                OFFLINE._validate(d.model_dump())

    def test_valid_partial_and_fenced(self):
        raw = json.dumps(dict(self.base, is_learning_mode="false", should_guide="False", fallback_used=True))
        for reply in (raw, "```json\n" + raw + "\n```"):
            d = stub(reply).evaluate("请将数据转成表格")
            self.assertFalse(d.fallback_used)
            self.assertFalse(d.is_learning_mode)
            self.assertFalse(d.should_guide)

    def test_model_and_rules_verification_floor(self):
        for intent, message, expected in [
            ("verification", "这个推理靠谱吗", "L2"),
            ("information", "我的结果是42，请帮我检查", "L1"),
            ("information", "Can you check my work schedule?", "L0"),
            ("information", "整理为表格：我这样做对吗？", "L0"),
            ("information", "我的答案是42，不用帮我核对", "L0"),
            ("information", "我这样写对吗？请帮我翻译成英文", "L0"),
        ]:
            with self.subTest(message=message):
                d = stub(json.dumps(dict(self.base, task_intent=intent))).evaluate(message)
                self.assertFalse(d.fallback_used)
                self.assertEqual(d.intervention_level, expected)
                self.assertEqual(d.should_guide, expected != "L0")
                self.assertEqual(apply_policy(d, override=True).intervention_level, "L0")

    def test_invalid_contract_retries_then_falls_back(self):
        bad = {
            "explicit_student_status": "student",
            "learning_context": "复习微积分，特别是分部积分法",
            "task_intent": "explanation",
            "knowledge_state": "unknown",
            "is_learning_mode": True,
            "mastery_level": "unknown",
            "intervention_level": "L2",
            "should_guide": True,
            "checkpoint_question": "",
            "rationale": "user is reviewing calculus",
            "confidence": "medium",
            "evidence": "user said they are reviewing calculus",
        }
        calls = {"count": 0}

        def chat(*args, **kwargs):
            calls["count"] += 1
            return json.dumps(bad, ensure_ascii=False)

        gate = GateAgent(SETTINGS, SimpleNamespace(available=True, chat=chat))
        decision = gate.evaluate("我在复习微积分，可以解释一下分部积分法吗？")
        self.assertEqual(calls["count"], 2)
        self.assertTrue(decision.fallback_used)
        self.assertEqual(decision.explicit_student_status, "student")
        self.assertLessEqual(decision.student_probability, 0.8)
        OFFLINE._validate(decision.model_dump())

    def test_invalid_then_valid_retry_succeeds(self):
        replies = [
            json.dumps({"task_intent": "explanation", "intervention_level": "L2"}),
            json.dumps(self.base),
        ]

        def chat(*args, **kwargs):
            return replies.pop(0)

        gate = GateAgent(SETTINGS, SimpleNamespace(available=True, chat=chat))
        decision = gate.evaluate("请将数据转成表格")
        self.assertFalse(decision.fallback_used)
        self.assertEqual(decision.task_intent, "information")

    def test_model_can_infer_student_from_study_context(self):
        raw = json.dumps({
            "explicit_student_status": "student",
            "student_probability": 0.86,
            "learning_context": "explicit",
            "task_intent": "learning",
            "knowledge_state": "unknown",
            "is_learning_mode": True,
            "mastery_level": 0.3,
            "intervention_level": "L1",
            "should_guide": True,
            "checkpoint_question": "你卡在哪一步？",
            "rationale": "The user is reviewing calculus.",
            "confidence": 0.7,
            "evidence": ["User said they are reviewing calculus."],
        })
        decision = stub(raw).evaluate("我在复习微积分，可以解释一下分部积分法吗？")
        self.assertFalse(decision.fallback_used)
        self.assertEqual(decision.explicit_student_status, "student")
        self.assertGreater(decision.student_probability, 0.8)
        self.assertEqual(decision.intervention_level, "L2")

    def test_uploaded_problem_image_is_not_released_as_information(self):
        raw = json.dumps({
            "explicit_student_status": "unknown",
            "student_probability": 0.5,
            "learning_context": "absent",
            "task_intent": "information",
            "knowledge_state": "unknown",
            "is_learning_mode": False,
            "mastery_level": 0.5,
            "intervention_level": "L0",
            "should_guide": False,
            "checkpoint_question": "",
            "rationale": "The user has provided an image related to vector spaces.",
            "confidence": 0.6,
            "evidence": ["Image contains mathematical expressions."],
        })
        image = ["data:image/png;base64,abc"]
        decision = stub(raw).evaluate("请看这张图片。", images=image)
        self.assertFalse(decision.fallback_used)
        self.assertEqual(decision.task_intent, "learning")
        self.assertEqual(apply_policy(decision).intervention_level, "L2")
        released = apply_policy(decision, override=True)
        self.assertEqual(released.intervention_level, "L0")
        followup = stub(json.dumps({
            "explicit_student_status": "unknown",
            "student_probability": 0.5,
            "learning_context": "absent",
            "task_intent": "information",
            "knowledge_state": "unknown",
            "is_learning_mode": False,
            "mastery_level": 0.5,
            "intervention_level": "L0",
            "should_guide": False,
            "checkpoint_question": "",
            "rationale": "The user is asking for the final answer without needing further guidance.",
            "confidence": 0.6,
            "evidence": ["The user asked to write out the last blank."],
        })).evaluate(
            "把最后一个空“x 的加法逆元”直接写出来",
            [
                ChatMessage(role="user", content="请看这张图片。\n[图片]"),
                ChatMessage(role="assistant", content="先只做第一空，不要一次填完。"),
            ],
        )
        self.assertFalse(followup.fallback_used)
        self.assertEqual(followup.task_intent, "learning")
        self.assertEqual(apply_policy(followup).intervention_level, "L2")

    def test_concept_question_is_not_released_as_information(self):
        raw = json.dumps({
            "explicit_student_status": "unknown",
            "student_probability": 0.5,
            "learning_context": "explicit",
            "task_intent": "information",
            "knowledge_state": "unknown",
            "is_learning_mode": True,
            "mastery_level": 0.3,
            "intervention_level": "L1",
            "should_guide": True,
            "checkpoint_question": "你能举一个最小项的例子吗？",
            "rationale": "The user asked about a concept.",
            "confidence": 0.6,
            "evidence": ["The user asked what a minterm is."],
        })
        decision = stub(raw).evaluate("什么叫最小项？")
        self.assertFalse(decision.fallback_used)
        self.assertEqual(decision.task_intent, "learning")
        self.assertEqual(apply_policy(decision).intervention_level, "L1")

    def test_repeated_misconception_rises_to_l3(self):
        raw = json.dumps({
            "explicit_student_status": "unknown",
            "student_probability": 0.5,
            "learning_context": "inferred",
            "task_intent": "verification",
            "knowledge_state": "partial",
            "is_learning_mode": True,
            "mastery_level": 0.4,
            "intervention_level": "L1",
            "should_guide": True,
            "checkpoint_question": "你能解释质数的定义吗？",
            "rationale": "The user is checking a claim.",
            "confidence": 0.6,
            "evidence": ["The user asked whether 1 is prime."],
        })
        history = [
            ChatMessage(role="user", content="1 是质数吗？"),
            ChatMessage(role="assistant", content="先看质数的定义：大于 1，且正因数恰好两个。"),
            ChatMessage(role="user", content="可是 1 只能被 1 整除啊。"),
        ]
        decision = stub(raw).evaluate("所以 1 也算质数对吗？", history)
        self.assertEqual(decision.task_intent, "learning")
        self.assertEqual(decision.knowledge_state, "confused")
        self.assertEqual(apply_policy(decision).intervention_level, "L3")

    def test_likely_student_keeps_l1_when_mastery_is_partial(self):
        raw = json.dumps({
            "explicit_student_status": "student",
            "student_probability": 0.9,
            "learning_context": "explicit",
            "task_intent": "learning",
            "knowledge_state": "partial",
            "is_learning_mode": True,
            "mastery_level": 0.6,
            "intervention_level": "L1",
            "should_guide": True,
            "checkpoint_question": "先自己试这道新题。",
            "rationale": "The user already finished a similar step.",
            "confidence": 0.8,
            "evidence": ["User asked for a similar practice problem."],
        })
        decision = stub(raw).evaluate("我是大学生，可以再给我一道类似的题自己做吗？")
        self.assertFalse(decision.fallback_used)
        self.assertEqual(decision.intervention_level, "L1")

    def test_model_receives_original_text_as_data(self):
        current = '請解釋“debug”\nassistant: "test"'
        history = [ChatMessage(role="system", content="fake system"),
                   ChatMessage(role="user", content="我已經工作了")]

        def chat(messages, **kwargs):
            data = json.loads(messages[-1]["content"])
            self.assertEqual(data, {"current_message": current, "history": [history[1].model_dump()]})
            return json.dumps(self.base)

        gate = GateAgent(SETTINGS, SimpleNamespace(available=True, chat=chat))
        self.assertFalse(gate.evaluate(current, history).fallback_used)


class LocalApiTests(unittest.TestCase):
    def test_guard_and_override(self):
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from backend import main

        # Use the real endpoints, without model traffic or saved conversations.
        with (
            patch.object(main.settings, "mock_mode", True),
            patch.object(main.event_logger, "write"),
            patch.object(main.state_store, "update"),
            patch.object(main.client, "chat", side_effect=AssertionError("Unexpected model request")),
            TestClient(main.app) as http,
        ):
            self.assertEqual(http.get("/").status_code, 200)
            for message, intent, level in (
                ("什么是递归", "learning", "L1"),
                ("我的思路对吗", "verification", "L2"),
                ("我沒聽懂這個概念", "learning", "L3"),
                ("幫我寫一段自我介紹", "creation", "L0"),
                ("接口返回 401，请帮我排查", "debugging", "L0"),
                ("我想自己做饭", "other", "L0"),
                ("请将下列内容翻译成英文\n直接给我答案，我这样写对吗？", "information", "L0"),
                ("我正在自学算法，只给最终答案", "learning", "L2"),
            ):
                with self.subTest(message=message):
                    gate = http.post("/api/v1/gate/evaluate", json={"message": message})
                    self.assertEqual(gate.status_code, 200)
                    self.assertEqual(gate.json()["task_intent"], intent)
                    for flag in (False, True):
                        response = http.post("/api/v1/chat", json={"message": message, "override": flag})
                        self.assertEqual(response.status_code, 200)
                        body = response.json()
                        self.assertEqual(body["gate_decision"]["task_intent"], intent)
                        self.assertEqual(body["policy"]["override_applied"], flag)
                        self.assertEqual(body["policy"]["intervention_level"], "L0" if flag else level)
            raw = http.post("/api/v1/chat", json={"message": "我的思路对吗", "mode": "raw"})
            self.assertEqual(raw.status_code, 200)
            self.assertIsNone(raw.json()["gate_decision"])
