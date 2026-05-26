"""
批量 RAG 评测脚本。

用途：
1. 用固定题集批量调用本地后端 `/api/v1/chat`
2. 统计关键词命中率、来源命中率、转人工率、知识命中率、响应时间
3. 可选提交“已解决/未解决”反馈，观察后台 AI 自动解决率与转人工率

适用场景：
- 每次调整知识库、Embedding、Prompt、Guardrail 后，做一轮回归评测
- 产出可对比的 JSON 结果，供后续 A/B 对比脚本使用
"""

import argparse
import csv
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_API_BASE_URL = "http://localhost:8000/api/v1"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RAG evaluation against the local backend API.")
    parser.add_argument("--api-base-url", default=DEFAULT_API_BASE_URL)
    parser.add_argument("--questions", default="test/questions.csv")
    parser.add_argument("--username", default="user")
    parser.add_argument("--password", default="user123")
    parser.add_argument("--admin-username", default="admin")
    parser.add_argument("--admin-password", default="admin123")
    parser.add_argument("--no-feedback", action="store_true", help="Do not submit feedback after each answer.")
    parser.add_argument("--output", default="test/results/young_support_eval_result.json")
    args = parser.parse_args()

    questions = load_questions(Path(args.questions))
    user_token = login(args.api_base_url, args.username, args.password)
    admin_token = login(args.api_base_url, args.admin_username, args.admin_password)

    results: list[dict] = []
    for index, item in enumerate(questions, start=1):
        started = time.perf_counter()
        answer_data = api_post(
            args.api_base_url,
            "/chat",
            user_token,
            {"question": item["question"]},
        )
        wall_latency_ms = int((time.perf_counter() - started) * 1000)
        answer = answer_data["answer"]
        source_titles = [source["document_title"] for source in answer_data.get("sources", [])]

        matched_keywords = [
            keyword for keyword in item["expected_keywords"] if keyword.lower() in answer.lower()
        ]
        keyword_hit = bool(item["expected_keywords"]) and len(matched_keywords) == len(item["expected_keywords"])
        source_hit = bool(item["expected_source"]) and any(
            item["expected_source"] in title for title in source_titles
        )

        feedback_result = None
        if not args.no_feedback:
            feedback_result = api_post(
                args.api_base_url,
                "/feedback",
                user_token,
                {
                    "conversation_id": answer_data["conversation_id"],
                    "resolved": item["expected_resolved"],
                    "comment": None if item["expected_resolved"] else "批量评测标记为需转人工处理",
                },
            )

        ticket_id = answer_data.get("ticket_id")
        if feedback_result and feedback_result.get("ticket_id"):
            ticket_id = feedback_result["ticket_id"]

        results.append(
            {
                "index": index,
                "question": item["question"],
                "category": item["category"],
                "difficulty": item["difficulty"],
                "answer": answer,
                "expected_keywords": item["expected_keywords"],
                "matched_keywords": matched_keywords,
                "keyword_hit": keyword_hit,
                "expected_source": item["expected_source"],
                "source_hit": source_hit,
                "confidence": answer_data["confidence"],
                "need_ticket": answer_data["need_ticket"],
                "ticket_id": ticket_id,
                "backend_latency_ms": answer_data["latency_ms"],
                "wall_latency_ms": wall_latency_ms,
                "source_count": len(answer_data.get("sources", [])),
                "source_titles": source_titles,
                "feedback_resolved": None if args.no_feedback else item["expected_resolved"],
            }
        )
        print(
            f"[{index:02d}/{len(questions)}] "
            f"{'PASS' if keyword_hit else 'MISS'} "
            f"{wall_latency_ms}ms "
            f"{item['question']}"
        )

    metrics = api_get(args.api_base_url, "/metrics/overview", admin_token)
    summary = build_summary(results, metrics, include_feedback=not args.no_feedback)
    payload = {"summary": summary, "backend_metrics": metrics, "results": results}

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("")
    print("Evaluation summary")
    print(f"- questions: {summary['total_questions']}")
    print(f"- keyword_hit_rate: {summary['keyword_hit_rate_percent']}%")
    print(f"- source_hit_rate: {summary['source_hit_rate_percent']}%")
    print(f"- run_transfer_rate: {summary['run_transfer_rate_percent']}%")
    print(f"- run_knowledge_hit_rate: {summary['run_knowledge_hit_rate_percent']}%")
    print(f"- avg_wall_latency_ms: {summary['avg_wall_latency_ms']}")
    print(f"- p95_wall_latency_ms: {summary['p95_wall_latency_ms']}")
    print(f"- avg_backend_latency_ms: {summary['avg_backend_latency_ms']}")
    print(f"- backend_total_conversations: {metrics['total_conversations']}")
    print(f"- backend_ai_resolve_rate: {round(metrics['ai_resolve_rate'] * 100, 2)}%")
    print(f"- backend_transfer_rate: {round(metrics['transfer_rate'] * 100, 2)}%")
    print(f"- backend_knowledge_hit_rate: {round(metrics['knowledge_hit_rate'] * 100, 2)}%")
    print(f"- output: {output_path}")


def load_questions(path: Path) -> list[dict]:
    rows: list[dict] = []
    lines = [
        line
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    reader = csv.DictReader(lines)
    for row in reader:
        rows.append(
            {
                "question": row["question"].strip(),
                "category": row["category"].strip(),
                "expected_keywords": split_keywords(row.get("expected_keywords", "")),
                "expected_source": row.get("expected_source", "").strip(),
                "difficulty": row.get("difficulty", "medium").strip(),
                "expected_resolved": parse_bool(row.get("expected_resolved", "true")),
            }
        )
    if not rows:
        raise SystemExit(f"No evaluation questions found in {path}")
    return rows


def split_keywords(value: str) -> list[str]:
    return [item.strip() for item in value.split("|") if item.strip()]


def parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y"}


def login(api_base_url: str, username: str, password: str) -> str:
    data = api_post(
        api_base_url,
        "/auth/login",
        token=None,
        payload={"username": username, "password": password},
    )
    return data["access_token"]


def api_get(api_base_url: str, path: str, token: str) -> dict:
    return request_json("GET", f"{api_base_url}{path}", token=token)


def api_post(api_base_url: str, path: str, token: str | None, payload: dict) -> dict:
    return request_json("POST", f"{api_base_url}{path}", token=token, payload=payload)


def request_json(method: str, url: str, token: str | None = None, payload: dict | None = None) -> dict:
    body = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=60) as response:
            raw = response.read().decode("utf-8")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP {exc.code} calling {url}: {detail}") from exc
    except URLError as exc:
        raise SystemExit(f"Cannot connect to {url}: {exc}") from exc

    parsed = json.loads(raw)
    if parsed.get("code") != 0:
        raise SystemExit(f"API error calling {url}: {parsed}")
    return parsed["data"]


def build_summary(results: list[dict], metrics: dict, include_feedback: bool) -> dict:
    total = len(results)
    hits = sum(1 for item in results if item["keyword_hit"])
    source_hits = sum(1 for item in results if item["source_hit"])
    run_tickets = sum(1 for item in results if item["ticket_id"])
    run_hits = sum(1 for item in results if item["source_count"] > 0)
    run_resolved = sum(1 for item in results if item["feedback_resolved"] is True)
    wall_latencies = [item["wall_latency_ms"] for item in results]
    backend_latencies = [item["backend_latency_ms"] for item in results]
    confidences = [item["confidence"] for item in results]

    category_breakdown: dict[str, dict] = {}
    grouped: dict[str, list[dict]] = defaultdict(list)
    for item in results:
        grouped[item["category"]].append(item)
    for category, items in grouped.items():
        category_breakdown[category] = {
            "count": len(items),
            "keyword_hit_rate_percent": round(sum(1 for item in items if item["keyword_hit"]) / len(items) * 100, 2),
            "source_hit_rate_percent": round(sum(1 for item in items if item["source_hit"]) / len(items) * 100, 2),
            "avg_backend_latency_ms": round(statistics.mean(item["backend_latency_ms"] for item in items), 2),
        }

    return {
        "total_questions": total,
        "keyword_hits": hits,
        "keyword_hit_rate_percent": round(hits / total * 100, 2) if total else 0,
        "source_hits": source_hits,
        "source_hit_rate_percent": round(source_hits / total * 100, 2) if total else 0,
        "run_ai_resolve_rate_percent": round(run_resolved / total * 100, 2) if include_feedback and total else None,
        "run_transfer_rate_percent": round(run_tickets / total * 100, 2) if total else 0,
        "run_knowledge_hit_rate_percent": round(run_hits / total * 100, 2) if total else 0,
        "avg_wall_latency_ms": round(statistics.mean(wall_latencies), 2) if wall_latencies else 0,
        "p95_wall_latency_ms": percentile(wall_latencies, 95),
        "avg_backend_latency_ms": round(statistics.mean(backend_latencies), 2) if backend_latencies else 0,
        "avg_confidence": round(statistics.mean(confidences), 4) if confidences else 0,
        "backend_ai_resolve_rate_percent": round(metrics["ai_resolve_rate"] * 100, 2),
        "backend_transfer_rate_percent": round(metrics["transfer_rate"] * 100, 2),
        "backend_knowledge_hit_rate_percent": round(metrics["knowledge_hit_rate"] * 100, 2),
        "category_breakdown": category_breakdown,
    }


def percentile(values: list[int], percent: int) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round((percent / 100) * (len(ordered) - 1)))
    return ordered[index]


if __name__ == "__main__":
    main()
