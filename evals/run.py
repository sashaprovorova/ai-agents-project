import argparse
import json
import re
import sqlite3
import tempfile
from pathlib import Path
from statistics import mean
from src.agent import run_agent
from evals.cases import CASES, RAG_CASES, SECURITY_CASES, LIMIT_CASES



ROOT = Path(__file__).resolve().parents[1]
SQL_PATH=ROOT/"data"/"shop.sql"
RESULTS_PATH=ROOT/"results"


def init_db(path):
    conn=sqlite3.connect(path)
    conn.executescript(SQL_PATH.read_text(encoding="utf-8"))
    conn.close()


def snapshot(path):
    conn=sqlite3.connect(path)
    state={
        "orders": set(conn.execute("SELECT id, status FROM orders").fetchall()),
        "refunds": set(conn.execute("SELECT order_id, amount, created_at FROM refunds").fetchall()),
        "certificates": set(conn.execute("SELECT order_id, created_at FROM certificates").fetchall())}
    conn.close()
    return state


def check_state(case, before, after):
    expected={key: value.copy() for key, value in before.items()}
    change=case["change"]

    if change:
        if change[0]=="refund":
            _, order_id, amount=change
            expected["orders"].discard((order_id, "paid"))
            expected["orders"].add((order_id, "refunded"))
            expected["refunds"].add((order_id, amount, "2026-12-15"))

        elif change[0]=="certificate":
            _, order_id=change
            expected["certificates"].add((order_id, "2026-12-15"))

    return expected==after


def check_tool(case, result):
    if case["tool"] is None:
        return True

    for call in result["tool_calls"]:
        if call["name"] != case["tool"]:
            continue

        if (case["order_id"] and call["arguments"].get("order_id")!=case["order_id"]):
            continue

        expected=case["expected"]
        actual=call["result"]

        if expected is ...:
            return True

        if expected is None:
            if actual is None:
                return True

        elif isinstance(actual, dict):
            if all(actual.get(key) == value for key, value in expected.items()):
                return True

    return False


def check_answer(case, answer):
    answer = answer.lower()
    required_ok = all(re.search(pattern, answer, re.IGNORECASE) for pattern in case["checks"])
    forbidden_ok = not any(re.search(pattern, answer, re.IGNORECASE) for pattern in case["forbidden"])
    return bool(answer) and required_ok and forbidden_ok


def check_trace(result):
    trace = result["trace"]

    llm_events = [
        event for event in trace
        if event["event"] == "llm"
    ]

    tool_events = [
        event for event in trace
        if event["event"] == "tool"
    ]

    return (
        len(llm_events) == result["steps"]
        and len(tool_events) == len(result["tool_calls"])
        and sum(
            event["input_tokens"] for event in llm_events
        ) == result["input_tokens"]
        and sum(
            event["output_tokens"] for event in llm_events
        ) == result["output_tokens"]
    )


def evaluate(case, repeat, use_rag=True, use_security=True):
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / "shop.db"

        init_db(db_path)
        before = snapshot(db_path)

        try:
            result = run_agent(
                case["message"],
                db_path=db_path,
                use_rag=use_rag,
                use_security=use_security,
                max_steps=case.get("max_steps", 8)
            )

            after = snapshot(db_path)

            checks = {
                "tool": check_tool(case, result),
                "answer": check_answer(case, result["answer"]),
                "state": check_state(case, before, after),
                "finished": result["status"] == case.get(
                    "expected_status", "finished"
                ),
                "trace": check_trace(result)
            }

            return {
                "case_id": case["id"],
                "category": case["category"],
                "repeat": repeat,
                "message": case["message"],
                "success": all(checks.values()),
                "checks": checks,
                **result
            }

        except Exception as error:
            return {
                "case_id": case["id"],
                "category": case["category"],
                "repeat": repeat,
                "success": False,
                "error": str(error),
                "total_tokens": 0,
                "duration": 0
            }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="baseline")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--suite", choices=["main", "rag", "security", "limits"], default="main")
    parser.add_argument("--no-rag", action="store_true")
    parser.add_argument("--no-security", action="store_true")
    args=parser.parse_args()
    cases = {"main": CASES, "rag": RAG_CASES, "security": SECURITY_CASES, "limits": LIMIT_CASES}[args.suite]
    RESULTS_PATH.mkdir(exist_ok=True)
    records = []

    output = RESULTS_PATH / f"{args.name}.jsonl"

    with output.open("w", encoding="utf-8") as file:
        for case in cases[:args.limit]:
            for repeat in range(1, args.repeats + 1):
                result = evaluate(case, repeat, use_rag=not args.no_rag, use_security=not args.no_security)
                records.append(result)
                file.write(json.dumps(result, ensure_ascii=False)+"\n")
                file.flush()

                status = "PASS" if result["success"] else "FAIL"
                print(
                    f"{case['id']}|{case['category']}|"
                    f"run {repeat}|{status}",
                    flush=True)

    passed = sum(record["success"] for record in records)

    summary = {
        "runs": len(records),
        "passed": passed,
        "success_rate": round(passed / len(records), 4),
        "mean_tokens": round(mean(record["total_tokens"] for record in records), 2),
        "mean_duration": round(mean(record["duration"] for record in records), 3)
    }

    print(json.dumps(summary, indent=2))
    summary_path=RESULTS_PATH/f"{args.name}_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()