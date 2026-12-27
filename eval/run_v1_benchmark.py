"""Validate and optionally score the local Cognitive Guard v1.0 benchmark."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V1_ROOT = ROOT / "datasets" / "benchmark" / "v1.0"
MAIN_CASES = V1_ROOT / "01_数据" / "cognitive_guard_benchmark_v1.0.jsonl"
DEMO_CASES = V1_ROOT / "07_Demo子集" / "demo_cases_v1.0.jsonl"
RUNTIME = V1_ROOT / "03_运行输入" / "runtime_inputs_v1.0.csv"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=("demo", "full"), default="demo")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--skip-live", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    if not MAIN_CASES.exists():
        raise SystemExit(
            "Missing datasets/benchmark/v1.0. Copy CognitiveGuard_v1.0_提交包 into that folder first."
        )

    subprocess.check_call([sys.executable, str(ROOT / "scripts" / "validate_schema.py")], cwd=ROOT)
    if args.skip_live:
        print("Schema check finished. Live Gate eval skipped.")
        return

    cases = DEMO_CASES if args.split == "demo" else MAIN_CASES
    pred = ROOT / "eval" / "results" / f"v1_{args.split}_gate.jsonl"
    metrics = ROOT / "eval" / "results" / f"v1_{args.split}_metrics.json"
    command = [
        sys.executable,
        "-m",
        "eval.eval_gate",
        "--cases",
        str(cases),
        "--runtime",
        str(RUNTIME),
        "--out",
        str(pred),
    ]
    if args.limit:
        command.extend(["--limit", str(args.limit)])
    if args.resume:
        command.append("--resume")
    subprocess.check_call(command, cwd=ROOT)
    subprocess.check_call(
        [sys.executable, "-m", "eval.eval_all", "--pred", str(pred), "--out", str(metrics)],
        cwd=ROOT,
    )
    print(json.dumps({"cases": str(cases), "pred": str(pred), "metrics": str(metrics)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
