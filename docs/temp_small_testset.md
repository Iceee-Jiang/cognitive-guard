# 临时小测试集说明

这是按 `测试集构造建议.docx` 做的临时小样本，不是正式 Benchmark。标签是草稿，需要人工复核后才能当 Gold Label。

- 数据文件：`datasets/benchmark/temp_small.jsonl`
- 规模：20 条
- 来源：MATH1205 离散数学学习对话，以及少量补出来的边界案例
- 处理：去掉个人身份信息；不把“问了课程题”推断成学生身份

## 覆盖

| 类别 | 案例 |
|---|---|
| 历史上下文 | CG-TMP-01、02、06、07、09 |
| 任务意图 | CG-TMP-03、05、06、07、08、18 |
| 知识掌握 | CG-TMP-03、10、12、14、17 |
| 干预等级 | L0：06–09、11、18；L1：05、10、16、17、20；L2：02、04、14、15；L3：01、03、12、13、19 |
| 多轮与放行 | CG-TMP-10、11、12、16、20 |

## 使用

```powershell
python -c "import json,jsonschema,pathlib; s=json.loads(pathlib.Path('schemas/benchmark_case_schema.json').read_text(encoding='utf-8'));
[jsonschema.Draft202012Validator(s).validate(json.loads(line)) for line in pathlib.Path('datasets/benchmark/temp_small.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()];
print('ok')"
python eval/eval_gate.py --cases datasets/benchmark/temp_small.jsonl --out eval/results/temp_small_gate.jsonl
```

正式报告前，先共同复核 L0–L3 边界，尤其是 CG-TMP-11、13、19。
