from __future__ import annotations

import json
from html import escape
from importlib import resources
from pathlib import Path

from .rules import REQUIREMENTS, SPECIAL_STEMS

RESULTS = Path("results/results.json")
README = Path("README.md")
PAGE = Path("docs/index.html")
CARD = Path("docs/card.html")
START, END = "<!-- results:start -->", "<!-- results:end -->"
GRAPH_START, GRAPH_END = "<!-- graph:start -->", "<!-- graph:end -->"
SLUG = "agentic-doc-compliance-guard"


def pct(value: float) -> str:
    return f"%{round(value * 100, 1):g}".replace(".", ",")


def tr(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def pct_en(value: float) -> str:
    return f"{round(value * 100, 1):g}%"


def load() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def requirement_rows(report: dict) -> list[tuple[str, str, float | None, float | None]]:
    return [(requirement.title_tr, requirement.title_en, report["baseline"]["by_requirement"][requirement.key],
             report["agent"]["by_requirement"][requirement.key]) for requirement in REQUIREMENTS]


def eval_intro_en(report: dict) -> str:
    return (f"{report['documents']} synthetic Turkish privacy notices (6 sectors, about 300 words each, with definition sections and "
            f"vague look-alike sentences), {report['decisions']} requirement decisions, {report['violations']} of them real gaps. "
            f"Same local model ({report['model']}) and the same requirement definitions on both sides.")


def eval_intro_tr(report: dict) -> str:
    return (f"{report['documents']} sentetik Türkçe aydınlatma metni (6 sektör, ortalama ~300 kelime, tanım bölümleri ve şartı karşılıyormuş gibi "
            f"görünen belirsiz cümlelerle), {report['decisions']} şart kararı, bunların {report['violations']} tanesi gerçek eksik. "
            f"İki tarafta da aynı yerel model ({report['model']}) ve aynı şart tanımları.")


def readme_block(report: dict) -> str:
    base, agent = report["baseline"], report["agent"]
    lines = [eval_intro_en(report), "",
             "| | Single prompt (baseline) | Compliance Guard agent |", "|---|---:|---:|",
             f"| Requirement decisions correct | {pct_en(base['accuracy'])} | **{pct_en(agent['accuracy'])}** |",
             f"| Missed gaps (said \"present\" but missing) | {base['missed_violations']} / {report['violations']} | **{agent['missed_violations']} / {report['violations']}** |",
             f"| False alarms (said \"missing\" but present) | {base['false_alarms']} | {agent['false_alarms']} |",
             f"| Documents with every requirement right | {base['docs_exact']} / {report['documents']} | {agent['docs_exact']} / {report['documents']} |",
             f"| Compliant / non-compliant verdict correct | {pct_en(base['verdict_accuracy'])} | {pct_en(agent['verdict_accuracy'])} |",
             f"| \"Present\" claims whose evidence is not in the text | {base['claims_without_valid_evidence']} / {base['claims']} | {agent['claims_without_valid_evidence']} / {agent['claims']} |",
             f"| Audit record per document | no | yes |",
             f"| Avg. time per document (RTX 4070) | {base['avg_seconds']} s | {agent['avg_seconds']} s |",
             f"| LLM calls per document | 1 | {report['agent_llm_calls_per_doc']} |", "",
             "By requirement (accuracy):", "", "| Requirement | Baseline | Agent |", "|---|---:|---:|"]
    lines += [f"| {title_en} | {pct_en(b)} | {pct_en(a)} |" for _, title_en, b, a in requirement_rows(report) if a is not None]
    lines += ["", f"The agent sent {report['agent_retries']} requirements back for a second look after the verifier rejected the first evidence."]
    ocr = report.get("ocr")
    if ocr:
        lines += ["", f"Scanned input: {ocr['documents']} notices rendered to PNG and read with RapidOCR → {pct_en(ocr['accuracy'])} of "
                      f"{ocr['decisions']} decisions correct, {pct_en(ocr['same_as_text'])} identical to the text run, {ocr['avg_seconds']} s per page."]
    return "\n".join(lines)


def graph_mermaid() -> str:
    from .graph import GRAPH

    lines = [line for line in GRAPH.get_graph().draw_mermaid().splitlines()
             if not line.lstrip().startswith("classDef") and line.strip() not in ("---", "config:", "flowchart:", "curve: linear")]
    return "```mermaid\n" + "\n".join(lines) + "\n```"


def write_readme(report: dict) -> None:
    text = README.read_text(encoding="utf-8")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    text = f"{head}{START}\n{readme_block(report)}\n{END}{tail}"
    head, rest = text.split(GRAPH_START, 1)
    _, tail = rest.split(GRAPH_END, 1)
    README.write_text(f"{head}{GRAPH_START}\n{graph_mermaid()}\n{GRAPH_END}{tail}", encoding="utf-8")


def page_rows(report: dict) -> list[dict]:
    rows = []
    for row in report["rows"]:
        audit = row["audit"]["requirements"]
        rows.append({"id": row["doc_id"], "sector": row["sector"], "company": row["company"], "sentences": row["sentences"],
                     "truth": row["truth"], "baseline": row["baseline"], "agent": row["agent"],
                     "evidence": {key: value["evidence"] for key, value in audit.items()},
                     "rejected": {key: value["rejected"] for key, value in audit.items()},
                     "attempts": {key: value["attempts"] for key, value in audit.items()},
                     "reason": {key: value["reason"] for key, value in audit.items()},
                     "audit": row["audit"]})
    return rows


def big_html(report: dict) -> str:
    base, agent = report["baseline"], report["agent"]
    return (f"<div><small>Doğru şart kararı</small><b>{pct(base['accuracy'])} → <span class='good'>{pct(agent['accuracy'])}</span></b>"
            f"<small>tek prompt → ajan</small></div>"
            f"<div><small>Kaçırılan eksik (\"var\" dedi ama yok)</small><b><span class='bad'>{base['missed_violations']}</span> → "
            f"<span class='good'>{agent['missed_violations']}</span></b><small>{report['violations']} gerçek eksik içinde</small></div>"
            f"<div><small>Kanıtı metinde doğrulanan \"var\" kararı</small><b>{agent['claims'] - agent['claims_without_valid_evidence']} / {agent['claims']}</b>"
            f"<small>her biri cümle numarasıyla denetim kaydında</small></div>"
            f"<div><small>Belge başına süre (RTX 4070)</small><b>{tr(base['avg_seconds'])} → {tr(agent['avg_seconds'])} sn</b>"
            f"<small>1 → {tr(report['agent_llm_calls_per_doc'])} LLM çağrısı</small></div>")


def requirement_table_html(report: dict) -> str:
    rows = "".join(f"<tr><td>{escape(title_tr)}</td><td class='n'>{pct(b)}</td><td class='n'><b>{pct(a)}</b></td></tr>"
                   for title_tr, _, b, a in requirement_rows(report) if a is not None)
    return f"<table><thead><tr><th>Şart</th><th>Tek prompt</th><th>Ajan</th></tr></thead><tbody>{rows}</tbody></table>"


def ocr_html(report: dict) -> str:
    ocr = report.get("ocr")
    if not ocr:
        return ""
    return (f"<p>Taranmış girdi: {ocr['documents']} metin PNG'ye basılıp RapidOCR ile okundu → {ocr['decisions']} kararın "
            f"{pct(ocr['accuracy'])}'i doğru, {pct(ocr['same_as_text'])}'i metin girişiyle aynı, sayfa başına {tr(ocr['avg_seconds'])} sn. "
            f"Hataların hepsi yanlış alarm (\"yok\" dedi ama var): OCR Türkçe harfleri ve boşlukları bozunca kural kontrolü alıntıyı reddetti.</p>")


def write_page(report: dict) -> None:
    template = resources.files("compliance_guard").joinpath("page.html").read_text(encoding="utf-8")
    requirements = [{"key": requirement.key, "title": requirement.title_tr, "components": [list(component) for component in requirement.components],
                     "conditional": requirement.conditional} for requirement in REQUIREMENTS]
    page = (template.replace("__INTRO__", escape(eval_intro_tr(report)))
            .replace("__BIG__", big_html(report))
            .replace("__REQ_TABLE__", requirement_table_html(report))
            .replace("__OCR__", ocr_html(report))
            .replace("__RETRIES__", str(report["agent_retries"]))
            .replace("__ROWS_JSON__", json.dumps(page_rows(report), ensure_ascii=False).replace("</", "<\\/"))
            .replace("__REQS_JSON__", json.dumps(requirements, ensure_ascii=False))
            .replace("__SPECIAL_JSON__", json.dumps([stem for stem in SPECIAL_STEMS if "rk" not in stem], ensure_ascii=False)))
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(page, encoding="utf-8")


def write_card(report: dict) -> None:
    base, agent = report["baseline"], report["agent"]
    rows = "".join(f"<div class='r'><span>{escape(title_tr)}</span><span class='v'>{pct(b)} → <b>{pct(a)}</b></span></div>"
                   for title_tr, _, b, a in requirement_rows(report) if a is not None)
    html = f"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><style>
body{{margin:0;background:#0b0d12;color:#e7ebf2;font-family:"Segoe UI",system-ui,sans-serif}}
.c{{width:1200px;height:1480px;box-sizing:border-box;padding:66px 70px;display:flex;flex-direction:column}}
.k{{color:#38bdf8;font-size:25px;font-weight:600;letter-spacing:.06em;text-transform:uppercase}}
h1{{font-size:66px;line-height:1.06;margin:16px 0 14px;letter-spacing:-.02em}} h1 b{{color:#38bdf8}}
.s{{font-size:28px;color:#9aa4b6;margin:0 0 34px;line-height:1.4}}
.duo{{display:flex;gap:22px;margin-bottom:26px}} .duo .box{{flex:1}}
.box{{background:#141821;border:1px solid #232a36;border-radius:22px;padding:26px 28px}}
.lab{{font-size:22px;color:#8b95a7;margin-bottom:10px}}
.num{{font-size:60px;font-weight:800;line-height:1}} .red{{color:#f87171}} .green{{color:#34d399}}
.sub{{font-size:22px;color:#8b95a7;margin-top:8px}}
.flow{{font-size:24px;line-height:1.5;color:#c9d1dc}} .flow b{{color:#38bdf8}}
.grid{{display:grid;grid-template-columns:1fr;gap:2px;font-size:25px;margin-top:6px}}
.r{{display:flex;justify-content:space-between;border-bottom:1px solid #232a36;padding:8px 0}} .r b{{color:#34d399}} .v{{color:#9aa4b6}}
.f{{margin-top:auto;display:flex;justify-content:space-between;font-size:23px;color:#8b95a7;white-space:nowrap;padding-top:20px}} .f b{{color:#e7ebf2}}
</style></head><body><div class="c">
<div class="k" lang="en">LangGraph · LangSmith · {escape(report['model'])} · OCR · Audit log</div>
<h1>KVKK aydınlatma metni denetçisi:<br>her karar <b>kanıtıyla</b> kayıtta</h1>
<p class="s">Ajan her şartı ayrı arıyor, gösterdiği cümleyi bileşen bileşen doğruluyor, geçmezse yeniden bakıyor ve denetim kaydı yazıyor.</p>
<div class="duo">
<div class="box"><div class="lab">Doğru şart kararı</div><div class="num">{pct(base['accuracy'])} → <span class="green">{pct(agent['accuracy'])}</span></div><div class="sub">tek prompt → ajan · {report['decisions']} karar</div></div>
<div class="box"><div class="lab">Kaçırılan eksik</div><div class="num"><span class="red">{base['missed_violations']}</span> → <span class="green">{agent['missed_violations']}</span></div><div class="sub">{report['violations']} gerçek eksik içinde</div></div>
</div>
<div class="duo">
<div class="box"><div class="lab">Tüm şartları doğru belge</div><div class="num">{base['docs_exact']} → {agent['docs_exact']}</div><div class="sub">{report['documents']} sentetik aydınlatma metni</div></div>
<div class="box"><div class="lab">Belge başına süre</div><div class="num">{tr(base['avg_seconds'])} → {tr(agent['avg_seconds'])} sn</div><div class="sub">1 → {tr(report['agent_llm_calls_per_doc'])} LLM çağrısı (RTX 4070)</div></div>
</div>
<div class="box" style="margin-bottom:26px"><div class="lab">Şart bazında doğruluk (tek prompt → ajan)</div><div class="grid">{rows}</div></div>
<div class="box"><div class="flow">Metin / taranmış görsel (<b>OCR</b>) → cümlelere böl → özel nitelikli veri taraması → <b>her şart için ara</b> → <b>kanıtı doğrula</b> (birebir alıntı + kural) → geçmezse yeniden ara → <b>denetim kaydı</b></div></div>
<div class="f"><span><b>unickai.com/lab/{SLUG}</b></span><span>Batuhan Yegin – AI Developer</span></div>
</div></body></html>"""
    CARD.write_text(html, encoding="utf-8")


def write_all() -> None:
    report = load()
    write_page(report)
    write_readme(report)
    write_card(report)
    print("README.md, docs/index.html, docs/card.html updated")
