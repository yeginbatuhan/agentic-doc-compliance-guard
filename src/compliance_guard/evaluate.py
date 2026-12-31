from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .baseline import baseline_check
from .evalset import build_eval_set
from .graph import check_document
from .llm import CHAT_MODEL
from .ocr import render_document
from .rules import REQUIREMENTS, applicable_keys, fold

RESULTS = Path("results/results.json")
SAMPLES = Path("samples")


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", fold(text.lower())).strip(" .\"'")


def quote_found(quote: str, text: str) -> bool:
    quote = normalize(quote)
    return bool(quote) and quote in normalize(text)


def empty_counts() -> dict:
    return {"decisions": 0, "correct": 0, "missed_violations": 0, "false_alarms": 0, "violations": 0,
            "docs_exact": 0, "verdict_correct": 0, "seconds": 0.0, "claims": 0, "claims_without_valid_evidence": 0,
            "by_requirement": {requirement.key: {"total": 0, "correct": 0} for requirement in REQUIREMENTS}}


def score(counts: dict, truth: dict[str, bool], predicted: dict[str, bool]) -> None:
    exact = True
    for key, expected in truth.items():
        got = predicted.get(key, False)
        counts["decisions"] += 1
        counts["by_requirement"][key]["total"] += 1
        if not expected:
            counts["violations"] += 1
        if got == expected:
            counts["correct"] += 1
            counts["by_requirement"][key]["correct"] += 1
        else:
            exact = False
            if expected:
                counts["false_alarms"] += 1
            else:
                counts["missed_violations"] += 1
    counts["docs_exact"] += exact
    counts["verdict_correct"] += all(truth.values()) == all(predicted.get(key, False) for key in truth)


def summarize(counts: dict, documents: int) -> dict:
    return {"accuracy": round(counts["correct"] / counts["decisions"], 3),
            "missed_violations": counts["missed_violations"], "false_alarms": counts["false_alarms"], "violations": counts["violations"],
            "missed_violation_rate": round(counts["missed_violations"] / max(counts["violations"], 1), 3),
            "docs_exact": counts["docs_exact"], "docs_exact_rate": round(counts["docs_exact"] / documents, 3),
            "verdict_accuracy": round(counts["verdict_correct"] / documents, 3),
            "claims": counts["claims"], "claims_without_valid_evidence": counts["claims_without_valid_evidence"],
            "avg_seconds": round(counts["seconds"] / documents, 2),
            "by_requirement": {key: round(value["correct"] / value["total"], 3) if value["total"] else None
                               for key, value in counts["by_requirement"].items()}}


def run(limit: int = 0, ocr_docs: int = 6) -> dict:
    documents = build_eval_set()
    if limit:
        documents = documents[:limit]
    baseline_counts, agent_counts = empty_counts(), empty_counts()
    rows = []
    retries = calls = applicability_correct = 0
    for document in documents:
        truth = document.truth
        base = baseline_check(document.text)
        base_pred = {key: base["requirements"][key]["present"] is True for key in truth}
        baseline_counts["seconds"] += base["seconds"]
        base_applicable_ok = (base["requirements"]["ozel_nitelikli"]["present"] != "not_applicable") == ("ozel_nitelikli" in truth)
        for key in truth:
            if base_pred[key]:
                baseline_counts["claims"] += 1
                if not quote_found(base["requirements"][key]["quote"], document.text):
                    baseline_counts["claims_without_valid_evidence"] += 1
        score(baseline_counts, truth, base_pred)

        started = time.perf_counter()
        state = check_document(document.text, doc_id=document.doc_id)
        agent_counts["seconds"] += time.perf_counter() - started
        agent_pred = {key: bool(state["findings"].get(key, {}).get("present")) for key in truth}
        for key in truth:
            if agent_pred[key]:
                agent_counts["claims"] += 1
                ids = state["findings"][key].get("sentence_ids", [])
                if not ids or not all(0 <= index < len(state["sentences"]) for index in ids):
                    agent_counts["claims_without_valid_evidence"] += 1
        score(agent_counts, truth, agent_pred)
        retries += state["retries"]
        calls += state["llm_calls"]
        applicability_correct += set(state["applicable"]) == set(truth)
        rows.append({"doc_id": document.doc_id, "sector": document.sector, "company": document.company, "text": document.text,
                     "truth": truth, "baseline": base_pred, "baseline_quotes": {key: base["requirements"][key]["quote"] for key in truth},
                     "baseline_applicability_ok": base_applicable_ok, "agent": agent_pred, "audit": state["audit"],
                     "sentences": state["sentences"]})
        print(f"{document.doc_id}: truth={sum(not v for v in truth.values())} missing | baseline errors="
              f"{sum(base_pred[k] != truth[k] for k in truth)} | agent errors={sum(agent_pred[k] != truth[k] for k in truth)} "
              f"| retries={state['retries']} | {state['audit']['seconds']} s", flush=True)
    report = {"model": CHAT_MODEL, "documents": len(documents), "decisions": agent_counts["decisions"],
              "violations": agent_counts["violations"],
              "baseline": summarize(baseline_counts, len(documents)), "agent": summarize(agent_counts, len(documents)),
              "agent_retries": retries, "agent_llm_calls_per_doc": round(calls / len(documents), 1),
              "agent_applicability_accuracy": round(applicability_correct / len(documents), 3),
              "baseline_applicability_accuracy": round(sum(row["baseline_applicability_ok"] for row in rows) / len(documents), 3),
              "ocr": run_ocr(documents, rows, ocr_docs) if ocr_docs else None, "rows": rows}
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def run_ocr(documents: list, rows: list[dict], count: int) -> dict:
    seen: set[str] = set()
    chosen = []
    for document in documents:
        if document.sector not in seen:
            seen.add(document.sector)
            chosen.append(document)
    chosen = chosen[:count]
    same_as_text = correct = total = 0
    seconds = 0.0
    items = []
    by_id = {row["doc_id"]: row for row in rows}
    for document in chosen:
        image = render_document(document.text, SAMPLES / f"{document.doc_id}.png")
        started = time.perf_counter()
        state = check_document(image_path=str(image), doc_id=document.doc_id + "-scan")
        seconds += time.perf_counter() - started
        predicted = {key: bool(state["findings"].get(key, {}).get("present")) for key in document.truth}
        applicable_ok = set(applicable_keys(state["text"])) == set(document.truth)
        for key, expected in document.truth.items():
            total += 1
            correct += predicted[key] == expected
            same_as_text += predicted[key] == by_id[document.doc_id]["agent"][key]
        items.append({"doc_id": document.doc_id, "applicability_ok": applicable_ok, "errors": sum(predicted[k] != v for k, v in document.truth.items())})
        print(f"OCR {document.doc_id}: errors={items[-1]['errors']} applicability_ok={applicable_ok}", flush=True)
    return {"documents": len(chosen), "decisions": total, "accuracy": round(correct / total, 3),
            "same_as_text": round(same_as_text / total, 3), "avg_seconds": round(seconds / len(chosen), 2), "items": items}
