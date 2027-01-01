from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from .llm import CHAT_MODEL, chat_json
from .rules import BY_KEY, applicable_keys, fold, mask_pii, rule_matches, special_data_terms, split_sentences

MAX_ATTEMPTS = 2
AUDIT_LOG = Path("data/audit.jsonl")

CHECK_SYSTEM = ("Sen bir KVKK uyum denetçisisin. Sana numaralı cümlelerden oluşan bir aydınlatma metni ve tek bir şart verilecek. "
                "Şartı gerçekten karşılayan cümleleri bul. Genel, belirsiz, iyi niyet beyanı niteliğindeki cümleler şartı karşılamaz. "
                "Sadece JSON döndür: {\"present\": true/false, \"sentence_ids\": [sayılar], \"reason\": \"kısa gerekçe\"}")

JUDGE_SYSTEM = ("Sen titiz bir KVKK uyum kontrolcüsüsün. Sana bir şart, şartın bileşenleri ve bir denetçinin kanıt olarak gösterdiği cümleler verilecek. "
                "Sadece bu cümlelere bakarak her bileşen için kanıt cümlelerinden BİREBİR kısa bir alıntı yap; bileşen yoksa boş string yaz. "
                "Genel ifadeler, güvenlik/saklama cümleleri veya iletişim davetleri bileşen sayılmaz. Sadece JSON döndür.")


class Finding(TypedDict, total=False):
    present: bool
    sentence_ids: list[int]
    reason: str
    verified: bool
    attempts: int
    rejected_ids: list[int]
    judge_reason: str
    missing_components: list[str]


class ComplianceState(TypedDict, total=False):
    doc_id: str
    text: str
    image_path: str
    sentences: list[str]
    special_terms: list[str]
    applicable: list[str]
    pending: list[str]
    findings: dict[str, Finding]
    retries: int
    llm_calls: int
    verdict: str
    missing: list[str]
    audit: dict
    started: float


def route_input(state: ComplianceState) -> Literal["ocr", "segment"]:
    return "ocr" if state.get("image_path") and not state.get("text") else "segment"


def ocr_node(state: ComplianceState) -> dict:
    from .ocr import image_to_text

    return {"text": image_to_text(state["image_path"])}


def segment_node(state: ComplianceState) -> dict:
    return {"sentences": split_sentences(state["text"]), "started": state.get("started") or time.perf_counter(),
            "findings": {}, "retries": 0, "llm_calls": 0}


def scan_node(state: ComplianceState) -> dict:
    keys = applicable_keys(state["text"])
    return {"special_terms": special_data_terms(state["text"]), "applicable": keys, "pending": list(keys)}


def numbered(sentences: list[str]) -> str:
    return "\n".join(f"[{index}] {sentence}" for index, sentence in enumerate(sentences))


def check_prompt(key: str, sentences: list[str], previous: Finding | None) -> str:
    requirement = BY_KEY[key]
    feedback = ""
    if previous and previous.get("rejected_ids"):
        feedback = (f"\n\nÖnceki denemede {sorted(set(previous['rejected_ids']))} numaralı cümleler gösterildi ama kontrolden geçmedi "
                    f"({previous.get('judge_reason', '')}). Eksik bileşeni içeren başka bir cümle varsa onu da ekle; yoksa present=false de.")
    return f"Şart: {requirement.title_tr}\nŞartın tanımı: {requirement.test_tr}\n\nMetin:\n{numbered(sentences)}{feedback}"


def check_node(state: ComplianceState) -> dict:
    findings = dict(state["findings"])
    calls = state["llm_calls"]
    for key in state["pending"]:
        previous = findings.get(key)
        answer = chat_json(check_prompt(key, state["sentences"], previous), CHECK_SYSTEM, max_tokens=300)
        calls += 1
        ids = [int(value) for value in answer.get("sentence_ids", []) if str(value).isdigit()]
        ids = sorted({value for value in ids if 0 <= value < len(state["sentences"])})
        findings[key] = {"present": bool(answer.get("present")) and bool(ids), "sentence_ids": ids,
                         "reason": str(answer.get("reason", ""))[:300], "verified": False,
                         "attempts": (previous.get("attempts", 0) if previous else 0) + 1,
                         "rejected_ids": list(previous.get("rejected_ids", [])) if previous else []}
    return {"findings": findings, "llm_calls": calls}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", fold(text.lower())).strip(" .\"'")


def judge_prompt(key: str, evidence: str) -> str:
    requirement = BY_KEY[key]
    parts = "\n".join(f"- {name}: {description}" for name, description, _ in requirement.components)
    shape = ", ".join(f"\"{name}\": \"alıntı\"" for name, _, _ in requirement.components)
    return (f"Şart: {requirement.title_tr}\nŞartın tanımı: {requirement.test_tr}\n\nBileşenler:\n{parts}\n\n"
            f"Kanıt cümleleri:\n{evidence}\n\nJSON biçimi: {{{shape}, \"satisfied\": true/false, \"reason\": \"kısa gerekçe\"}}")


def missing_components(key: str, verdict: dict, cited: list[str]) -> list[str]:
    missing = []
    joined = normalize(" ".join(cited))
    for name, _, pattern in BY_KEY[key].components:
        quote = normalize(str(verdict.get(name) or ""))
        if len(quote) < 3 or quote not in joined:
            missing.append(name)
            continue
        source = next((sentence for sentence in cited if quote in normalize(sentence)), quote)
        if pattern and not rule_matches(pattern, source):
            missing.append(name)
    return missing


def verify_node(state: ComplianceState) -> dict:
    findings = dict(state["findings"])
    calls = state["llm_calls"]
    retry: list[str] = []
    for key in state["pending"]:
        finding = dict(findings[key])
        if not finding["present"]:
            finding["verified"] = True
            findings[key] = finding
            continue
        cited = [state["sentences"][index] for index in finding["sentence_ids"]]
        evidence = "\n".join(f"[{index}] {sentence}" for index, sentence in zip(finding["sentence_ids"], cited))
        verdict = chat_json(judge_prompt(key, evidence), JUDGE_SYSTEM, max_tokens=400)
        calls += 1
        missing = missing_components(key, verdict, cited)
        finding["missing_components"] = missing
        finding["judge_reason"] = str(verdict.get("reason", ""))[:300]
        if verdict.get("satisfied") is True and not missing:
            finding["verified"] = True
        else:
            if missing:
                finding["judge_reason"] = f"eksik bileşen: {', '.join(missing)}. " + finding["judge_reason"]
            finding["rejected_ids"] = finding["rejected_ids"] + finding["sentence_ids"]
            finding["present"] = False
            if finding["attempts"] < MAX_ATTEMPTS:
                retry.append(key)
            else:
                finding["verified"] = True
        findings[key] = finding
    return {"findings": findings, "pending": retry, "llm_calls": calls, "retries": state["retries"] + len(retry)}


def route_after_verify(state: ComplianceState) -> Literal["check", "report"]:
    return "check" if state["pending"] else "report"


def report_node(state: ComplianceState) -> dict:
    findings = state["findings"]
    missing = [key for key in state["applicable"] if not findings.get(key, {}).get("present")]
    verdict = "uyumlu" if not missing else "eksik"
    audit = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "doc_id": state.get("doc_id", ""),
        "doc_sha256": hashlib.sha256(state["text"].encode("utf-8")).hexdigest(),
        "model": CHAT_MODEL,
        "verdict": verdict,
        "missing": missing,
        "special_data_terms": state["special_terms"],
        "llm_calls": state["llm_calls"],
        "retries": state["retries"],
        "seconds": round(time.perf_counter() - state["started"], 2),
        "requirements": {key: {"present": bool(findings[key].get("present")), "attempts": findings[key].get("attempts", 0),
                               "evidence": [mask_pii(state["sentences"][index]) for index in findings[key].get("sentence_ids", [])]
                               if findings[key].get("present") else [],
                               "rejected": [mask_pii(state["sentences"][index]) for index in findings[key].get("rejected_ids", [])],
                               "reason": mask_pii(findings[key].get("judge_reason") or findings[key].get("reason", ""))}
                         for key in state["applicable"]},
    }
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT_LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(audit, ensure_ascii=False) + "\n")
    return {"verdict": verdict, "missing": missing, "audit": audit}


def build_graph():
    graph = StateGraph(ComplianceState)
    graph.add_node("ocr", ocr_node)
    graph.add_node("segment", segment_node)
    graph.add_node("scan", scan_node)
    graph.add_node("check", check_node)
    graph.add_node("verify", verify_node)
    graph.add_node("report", report_node)
    graph.add_conditional_edges(START, route_input, {"ocr": "ocr", "segment": "segment"})
    graph.add_edge("ocr", "segment")
    graph.add_edge("segment", "scan")
    graph.add_edge("scan", "check")
    graph.add_edge("check", "verify")
    graph.add_conditional_edges("verify", route_after_verify, {"check": "check", "report": "report"})
    graph.add_edge("report", END)
    return graph.compile()


GRAPH = build_graph()


def check_document(text: str = "", image_path: str = "", doc_id: str = "", source: str = "eval") -> ComplianceState:
    return GRAPH.invoke({"text": text, "image_path": image_path, "doc_id": doc_id, "started": time.perf_counter()},
                        {"run_name": "compliance_check", "tags": [source], "metadata": {"doc_id": doc_id, "source": source}})
