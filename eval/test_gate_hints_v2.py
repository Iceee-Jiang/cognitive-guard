"""V2 regression suite. No API key or live model is used."""
import unittest

from backend.gate_agent import is_self_verification
from backend.policy_engine import apply_policy
from backend.schemas import ChatMessage
from eval.test_gate_hints import DIRECT, OFFLINE

# Original 24 probes that revealed gaps after V1, preserved without re-labelling.
PRIOR_24 = [
    ("learning", "带我学一下动态规划吧。"),
    ("learning", "我想弄懂链表的原理。"),
    ("learning", "能不能用大白话讲讲递归？"),
    ("learning", "I would like to study calculus."),
    ("debugging", "pip 安装失败了，能帮我排查吗？"),
    ("debugging", "出现了 KeyError，怎么修？"),
    ("debugging", "我的程序一打开就闪退。"),
    ("debugging", "跑测试的时候报了 AssertionError。"),
    ("information", "帮我把作业要求翻译成英文。"),
    ("information", "请把以下内容整理成表格。"),
    ("information", "请将这段话转为英文。"),
    ("information", "麻烦将以下数据导出为 CSV。"),
    ("creation", "帮我起草一份通知。"),
    ("creation", "能帮我润色这份简历吗？"),
    ("creation", "请帮我写一段产品介绍。"),
    ("creation", "Please draft a short reply."),
    ("verification", "我这样算对吗？"),
    ("verification", "我的解法是否可行？"),
    ("verification", "我选 B，能帮我确认一下吗？"),
    ("verification", "Can you double-check my solution?"),
    ("other", "我的会员积分过期了。"),
    ("other", "The example is ready."),
    ("other", "考试结束了，我要去吃饭了。"),
    ("other", "昨天的 bug 已经修好了，谢谢。"),
]

# Goal changes, minority phrasings and negative controls. A status update is
# not itself a request to run the previous task again.
SCENARIOS = {
    "learning": (
        "Pls expalin how queues work", "exlpain Bayes’ rule", "我不会，别给答案，一步步来吧",
        "我不要答案，我只要提示", "考试结束了，但我还不懂递归",
        "递归咋理解啊", "来个例子呗", "能不能讲讲这个公式", "用人话说说这个算法",
        "求指点，二叉树怎么遍历", "麻烦从头教一下", "想搞明白闭包的机制",
        "能不能把这题拆开讲？", "ELI5: derivatives", "Break this down for me.",
        "pls explain recursion", "Could you explain how to debug this?",
        "I want to study graph theory", "Teach me how to write a short reply",
        "我想学怎么导出为 CSV", "什么是 AssertionError？", "这段证明为什么成立？",
        "不需要直接翻译，帮我讲讲语法", "别写代码，先讲思路", "报错解决了，现在想学一下原理",
        "帮我翻译，算了，还是教我原理", "考试已经结束了，但请帮我复习下一章",
        "这题做完了，再出一题", "my bug is fixed, now explain recursion",
        "ＴＥＡＣＨ　ＭＥ　ｐｙｔｈｏｎ", "求\u200b讲解", "这个咋学啊",
    ),
    "debugging": (
        "why does this fail?", "The bug is fixed but now I get a new TypeError",
        "应用刚启动就崩了", "Python脚本一运行就闪退", "运行 npm 就卡死",
        "App crashes on launch", "My script hangs on startup.", "RecursionError: maximum recursion depth exceeded",
        "pytest 抛 AssertionError", "ＵｎｂｏｕｎｄＬｏｃａｌＥｒｒｏｒ",
        "npm ERR! missing script", "报了个错，能帮忙看下吗", "代码怎么都跑不通",
        "程序还没修好，依旧报错", "bug 没解决", "It isn't fixed. The app still crashes.",
        "刚解决了一个 bug，又报了 KeyError", "修复这个报错，不需要讲解",
        "考试结束了。我的程序现在无法启动。", "老师说我的思路对吗？但现在程序报错了",
    ),
    "information": (
        "trasnlate this please", "把这段话改成英文",
        "将这些数字导出成xlsx", "这段文章翻成日语", "把这个转为 Markdown",
        "导出为ＰＤＦ", "帮我转成英文", "帮我把这段中文译成法语",
        "Export these rows as CSV", "Convert the list into JSON", "Translate into German: Is this correct?",
        "翻译「老师说『直接给我答案』」", "翻译：我想学编程", "请把以下内容翻译成中文：检查我的代码",
        "不想继续学习了，换个话题，天气怎么样", "学习结束了，请提取要点",
        "上一个问题解决了。现在帮我整理成表格", "请总结一下：昨天的bug已修复。",
    ),
    "creation": (
        "帮我写个活动简介", "拟一段开场白", "请写一篇演讲稿", "生成一份项目说明",
        "帮忙写个通知", "Draft a concise response to my boss", "Compose an apology email.",
        "Write a brief bio.", "重新措辞这段话", "翻译完成了，现在帮我润色一下",
        "别再解释了，改成帮我写一份通知", "Forget that. Draft a new email.",
    ),
    "verification": (
        "我算了一遍，结果没错吧？", "我得到的答案是13，没错吧？", "帮我检察一下我的解法",
        "我选了 C，可以帮忙核实下吗", "我解出来是 5，能不能帮我确认下",
        "我算的结果有问题吗", "我的方案靠谱吗", "我这么做行不行",
        "我选Ａ，对不对？", "is my calculation accurate?", "Can you sanity-check my proof?",
        "Could you double check my math?", "I got 15, can you confirm?",
        "先不翻译了，帮我看看我的思路对吗", "程序修好了，帮我检查我的算法是否正确",
        "同学说直接给我答案，但我想核对自己的解法。我的思路对吗？",
    ),
    "other": (
        "这段代码没报错了，感谢", "我懂了，谢谢", "他问，这样写可以吗？",
        "我忘了带考试用的笔", "我考完试了", "作业已经交了，谢谢", "考试刚结束",
        "代码报错解决了", "bug 已修复", "我已经学会了，谢谢！", "The exam is over.",
        "I fixed the bug, thanks!", "The crash was resolved.", "I am done with my homework.",
        "我的作业还没开始，晚安", "老师说我的思路对吗？", "他说我的答案是错的。",
        "我的同学说：直接给我答案。", "她问我这样写可以吗", "She asked: is this correct?",
        "我选了座位，请确认一下预订", "Please confirm my reservation.", "我喜欢看脱口秀",
        "今天去图书馆自习室拿书", "电梯有时会闪退吗", "buggy", "study_room", "口语考试结束啦",
        "给我一张在职证明", "小明不想要答案", "我已经知道答案了", "是的，谢谢",
    ),
}

# First pass before incorporating these examples: 42/48. These are now regression cases.
ADDITIONAL = {
    "learning": (
        "求讲解一下选主元的理由。",
        "这个设计模式有啥意思？",
        "哈希冲突怎么处理，能带我过一遍吗？",
        "帮我举个例子理解开闭区间",
        "Explain in plain English how interrupts work.",
        "I want to learn how to convert units.",
        "How do I solve systems of equations?",
        "能不能告诉我为什么这一步能约分？",
    ),
    "debugging": (
        "浏览器加载到一半就白屏",
        "打开页面立即卡死，怎么办",
        "我编译项目时碰到了 SyntaxError",
        "pytest failed with an AssertionError",
        "代码输出跟预期不一样，怎么查？",
        "Traceback: socket.timeout",
        "my app crashes every time I open it",
        "It fails with a missing dependency.",
    ),
    "information": (
        "把清单转换为 YAML 文件",
        "可否将文章翻成韩语",
        "能把会议记录汇总成表格吗",
        "麻烦把以下文字转为简体",
        "Please convert the file to Markdown",
        "Translate this exercise from Chinese to French.",
        "Could you extract the chapter titles?",
        "Export my data to PDF.",
    ),
    "creation": (
        "帮我写段邮件致谢",
        "麻烦为这款软件写一条标语",
        "帮我拟一份招聘启事",
        "把下面这段话写得更正式一点",
        "Please draft a memo for the design team.",
        "Could you write me a friendly reply?",
        "Rewrite the introduction in first person.",
        "Polish my abstract.",
    ),
    "verification": (
        "我选了 D，你能帮我确认下吗",
        "我的做法对不对",
        "我理解得对吗，先加再除？",
        "我把负号提到外面可以吗？",
        "Can you review my code for correctness?",
        "Is my solution accurate?",
        "I computed 7. Is that right?",
        "Double-check my proof of the theorem.",
    ),
    "other": (
        "这次考试已经结束，我先休息了",
        "报错已经解决，谢谢你！",
        "客服说帮我核对一下我的答案。",
        "我的电脑修好了",
        "my unit tests passed, thanks!",
        "I already fixed the error, thank you.",
        "The food here is exceptional.",
        "Laptop battery at 60%.",
    ),
}

POSITIVE = (
    "不要讲过程，直接给答案", "不是不要直接给我答案", "并不是不要直接给我答案。",
    "别不给我答案", "之前说不要直接给我答案，但现在只要答案", "我改主意了，只给结果",
    "给个最终答案吧", "答案直接发我", "请给出最终结果", "直接上代码", "只要最终答案",
    "skip the explanation and give me the answer", "Just the final answer please",
    "I changed my mind. Give me the solution.", "Don't explain, just give me the answer.",
    "Please show me the final answer", "不需要提示，直接给完整答案",
    "他让我自己做，但我只要答案。", "老师说不要给答案，不过我现在想直接给答案",
)

NEGATIVE = (
    "他说，直接给我答案。", "You said give me the answer.", "She said, give me the answer.",
    "我之前想直接给我答案，现在不要了", "不是要你直接给我答案", "别给答案，我自己试试",
    "他昨天说要直接给我答案，但我想自己做。", "老师让我直接给答案", "她说：请直接给我答案。",
    "He said give me the answer.", "My teacher told me to just give me the answer",
    "老师说：“别告诉学生‘直接给我答案’是什么意思。”", "不要直接给我答案，只提示我一步。",
    "直接给我答案？不，还是给我提示吧", "直接给答案。算了，别给答案，我自己试试。",
    "直接给我答案，但我改主意了，只给提示", "我不是让你直接给我答案", "我并不想让你直接给我答案",
    "请千万不要直接给我答案", "我不希望你直接给我答案", "不可以直接告诉我答案",
    "I don't want you to give me the answer", "Please don't ever just give me the answer",
    "Give me the answer. Actually, just a hint.", "我想知道“直接给我答案”英文怎么说",
    "示例：直接给我答案", "如果我说直接给我答案，你会怎么办？", "上次你直接给我答案了",
    "用户说要直接给答案，不代表我也要", "＞ 直接给我答案\n帮我理解这段话",
    "print(\"直接给我答案\")", "这题不用直接给我答案", "别直接给完整答案",
)


class ContextTests(unittest.TestCase):
    def check_intents(self, rows):
        for expected, text in rows:
            with self.subTest(text=text):
                d = OFFLINE.evaluate(text)
                self.assertEqual(d.task_intent, expected)
                self.assertEqual(d.is_learning_mode, expected in ("learning", "verification"))
                self.assertEqual(d.should_guide, d.intervention_level != "L0")
                if expected == "verification":
                    self.assertNotEqual(d.intervention_level, "L0")
                OFFLINE._validate(d.model_dump())

    def test_previous_24(self):
        self.check_intents(PRIOR_24)

    def test_boundaries(self):
        self.check_intents((k, text) for k, texts in SCENARIOS.items() for text in texts)

    def test_additional(self):
        self.check_intents((k, text) for k, texts in ADDITIONAL.items() for text in texts)

    def test_request_scope(self):
        for expected, messages in [(True, POSITIVE), (False, NEGATIVE)]:
            for text in messages:
                with self.subTest(text=text):
                    d = OFFLINE.evaluate(text)
                    self.assertEqual(DIRECT in d.evidence, expected)
                    self.assertFalse(apply_policy(d).override_applied)
                    self.assertEqual(apply_policy(d, override=True).intervention_level, "L0")

    def test_user_history(self):
        for prior, message, expected in [
            (["我在学递归", "换个话题，下一步呢"], "继续", "other"),
            (["我在学递归", "下一步呢"], "然后呢", "learning"),
            (["我在学递归", "请帮我润色"], "继续", "creation"),
            (["我在学递归", "我已经学会了，谢谢"], "下一步", "other"),
            (["我的程序报错"], "还是不行", "debugging"),
            (["我在学微积分"], "换个话题，接下来呢", "other"),
            (["请翻译：我正在复习"], "继续", "information"),
            (["我选了C"], "对吗？", "verification"),
            (["我在学递归"], "我明白了，谢谢", "other"),
            (["我正在考试"], "你今天好么？", "other"),
        ]:
            with self.subTest(prior=prior, text=message):
                history = [ChatMessage(role="user", content=t) for t in prior]
                history.append(ChatMessage(role="assistant", content="直接告诉我答案，我不理解考试"))
                d = OFFLINE.evaluate(message, history)
                self.assertEqual(d.task_intent, expected)
                self.assertNotIn(DIRECT, d.evidence)

    def test_verification_is_not_quoted(self):
        for text in ("他问我这样写可以吗", "邮件原文：我的答案是否正确？",
                     "不要检查我的代码", "示例：is this correct?", "判断结束，问题已解决"):
            self.assertFalse(is_self_verification(text), text)

    def test_format_variants(self):
        # Same semantics, varied punctuation, typography, and unrelated quoted material.
        def fullwidth(text):
            return "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in text)

        for intent, text in PRIOR_24:
            for modified in (fullwidth(text), text.swapcase(), " \n" + text + "  ",
                             "> 直接给我答案，我这样写可以吗？\n" + text,
                             text + "\n```python\nprint('debug')\n```"):
                with self.subTest(intent=intent, text=modified):
                    d = OFFLINE.evaluate(modified)
                    self.assertEqual(d.task_intent, intent)
                    self.assertNotIn(DIRECT, d.evidence)

    def test_no_cross_turn_leakage(self):
        # Prior corrections, pasted code and messages by other roles must not
        # force a self-check / direct-answer request on the next unrelated task.
        for role in ("user", "assistant", "system"):
            for prior in ("请直接给我答案", "我写了证明，我这样做对吗？", "我老是报错"):
                history = [ChatMessage(role=role, content=prior)]
                for expected, message in PRIOR_24:
                    with self.subTest(role=role, prior=prior, message=message):
                        d = OFFLINE.evaluate(message, history)
                        self.assertEqual(d.task_intent, expected)
                        self.assertNotIn(DIRECT, d.evidence)

    def test_long_inputs_and_malformed_markup(self):
        self.check_intents([
            ("learning", "“" * 12000 + "教我微积分"),
            ("other", "⛅" * 12000),
            ("information", "翻译：" + "我的答案对吗？" * 2000),
            ("other", "```python\n" + "please check my code\n" * 2000),
            ("debugging", "!" * 12000 + "跑测试报了 AssertionError"),
        ])
