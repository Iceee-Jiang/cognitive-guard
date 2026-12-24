# Gate 关键词与边界测试

在 backend/gate_agent.py 中维护五组 HINTS。模型不可用或返回不合格时，Gate 走本地规则。自查检测还参与模型输出的后处理。接口、模型配置和放行按钮保持原样。

| 词表 | 正例 | 需要区分的情况 |
| --- | --- | --- |
| LEARNING_HINTS | 教我怎么翻译这句话 | 请翻译这句话 |
| DEBUG_HINTS | 出现 TypeError 了 | TypeError 是什么？ |
| TOOL_HINTS | 把考试成绩整理成表格 | 我在复习考试 |
| OVERRIDE_HINTS | 不要讲过程，只要答案 | 不要直接给我答案 |
| VERIFY_HINTS | 我的思路可行吗 | 翻译“我的思路可行吗” |

## 匹配方式

1. 先统一全角字符、英文大小写、常见空白。掩去引号、反引号、代码块和网址内的文本。英语按 ASCII 单词边界查找，避免 exam 匹配 example。
2. 在提示词前查找常见否定表达。直接要答案只记录意愿。实际放行仍由请求中的 override 开关控制，避免引号里或历史中的要求改变当前策略。
3. 检查是否核对自己的成果，避免把“我的答案是 42”当成提问。自查在没有放行时至少 L1。教学请求、工具转换和排错通过当前动作区分。
4. 历史只取最近 8 条中的用户消息。上一条用户消息帮助理解“下一步呢”等追问。当前困惑优先，先前的“不理解”不应永久触发 L3。用户做过一步或报告理解后要求新练习，可降至 L1。

## 如何验证

在项目根目录使用安装过 requirements.txt 的 Python 运行以下命令。第一条包含 125 条分类输入及额外的否定、历史、模型回退、放行和长输入测试。使用本地替身，不需要 API Key。

```bash
python -m unittest eval.test_gate_hints -v
python scripts/validate_schema.py
```

对照提交 3c59d91，按样例的原始 history 和 current_message 离线调用 GateAgent.evaluate。只统计 smoke_cases.jsonl 和 demo_cases.jsonl，不重复计算其他数据副本。

| 匹配数 | 修改前 | 修改后 |
| --- | ---: | ---: |
| 任务意图 | 12/13 | 13/13 |
| 学习情境 | 8/13 | 13/13 |
| 知识状态 | 10/13 | 13/13 |
| Gate 建议等级 | 8/13 | 11/13 |

CG-OVR-001 与 CG-DEMO-06 的 Gate 建议仍为 L1、L2。两题预期 L0 且标注 user_override=requested。单独传入 apply_policy(decision, override=True) 得到 L0。原来的 eval_gate 只测 Gate，不能根据文本自动假定按钮被勾选。

## 局限与维护

这些是已知样例的回归结果，无法推断真实模型准确率。引用嵌套、双重否定、反讽、未标记的粘贴内容和同时要求多件事仍可能误判。尤其要留意格式化指令开头的文本、仅用引号表达的提问，以及把上一轮的计算误当成掌握证据。推断只描述本次对话。

添加新词时，同时写一条应该命中的例子和一条不应命中的相似句，检查 task_intent、intervention_level 和放行意愿证据。不要在测试数据中写入密钥或个人聊天记录。
