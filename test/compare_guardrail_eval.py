"""
动态防护栏 A/B 对比脚本。

用途：
1. 读取“加防护栏前”和“加防护栏后”的两份批量评测 JSON 结果
2. 输出两轮结果在离线自动解决率代理指标、转人工率、关键词命中率、来源命中率上的差异

这里的“离线自动解决率代理指标”定义为：
`keyword_hit == true` 且 `source_hit == true` 且 `need_ticket == false`

说明：
- 该指标不是后台真实 AI 自动解决率
- 它用于在同一套题集下，对比两个版本在“答对且不转人工”上的差别
"""

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two evaluation result JSON files.")
    parser.add_argument("--before", required=True, help="Path to the evaluation result before guardrail changes.")
    parser.add_argument("--after", required=True, help="Path to the evaluation result after guardrail changes.")
    args = parser.parse_args()

    before = load_summary(Path(args.before))
    after = load_summary(Path(args.after))

    print("Guardrail A/B comparison")
    print(f"- before: {args.before}")
    print(f"- after:  {args.after}")
    print("")
    print(f"- offline_ai_resolve_rate_percent: {before['offline_ai_resolve_rate_percent']}% -> {after['offline_ai_resolve_rate_percent']}% (delta {delta(before, after, 'offline_ai_resolve_rate_percent')}%)")
    print(f"- transfer_rate_percent: {before['transfer_rate_percent']}% -> {after['transfer_rate_percent']}% (delta {delta(before, after, 'transfer_rate_percent')}%)")
    print(f"- keyword_hit_rate_percent: {before['keyword_hit_rate_percent']}% -> {after['keyword_hit_rate_percent']}% (delta {delta(before, after, 'keyword_hit_rate_percent')}%)")
    print(f"- source_hit_rate_percent: {before['source_hit_rate_percent']}% -> {after['source_hit_rate_percent']}% (delta {delta(before, after, 'source_hit_rate_percent')}%)")
    print(f"- avg_backend_latency_ms: {before['avg_backend_latency_ms']} -> {after['avg_backend_latency_ms']} (delta {delta(before, after, 'avg_backend_latency_ms')})")


def load_summary(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8"))
    results = payload["results"]
    total = len(results)
    offline_ai_resolved = sum(
        1 for item in results if item["keyword_hit"] and item["source_hit"] and not item["need_ticket"]
    )
    transfer = sum(1 for item in results if item["need_ticket"])

    return {
        "offline_ai_resolve_rate_percent": round(offline_ai_resolved / total * 100, 2) if total else 0,
        "transfer_rate_percent": round(transfer / total * 100, 2) if total else 0,
        "keyword_hit_rate_percent": payload["summary"]["keyword_hit_rate_percent"],
        "source_hit_rate_percent": payload["summary"]["source_hit_rate_percent"],
        "avg_backend_latency_ms": payload["summary"]["avg_backend_latency_ms"],
    }


def delta(before: dict, after: dict, key: str) -> float:
    return round(after[key] - before[key], 2)


if __name__ == "__main__":
    main()
