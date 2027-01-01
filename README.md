# Agentic Document Compliance Guard

**Problem:** checking whether a Turkish KVKK privacy notice (aydınlatma metni) actually contains the required elements, with evidence you can audit. **Skills:** LangGraph agents (conditional routing, verify-and-retry loop), LLM evaluation against a baseline, grounding / evidence verification, audit logging, OCR, local LLMs (Ollama), LangSmith tracing, FastAPI + Pydantic.

An agent that checks Turkish privacy notices against KVKK Art. 10 and the Disclosure Communiqué. It searches for each requirement separately, makes a verifier quote every component of the evidence word for word (code checks that the quote exists and passes a rule, e.g. "a real legal basis is named", "at least three rights are listed"), sends rejected requirements back for a second look and writes a PII-masked audit record for every decision. Everything runs locally.

**Try it live:** [unickai.com/lab/agentic-doc-compliance-guard](https://unickai.com/lab/agentic-doc-compliance-guard/). Paste a privacy notice or upload a scanned one; it goes to the real LangGraph agent on my machine (local gemma4:12b, OCR for images) and you get each requirement with its accepted and rejected evidence. Each run is traced in LangSmith. The page also lets you browse every benchmark document.

Run the demo API locally: `uv run uvicorn compliance_guard.api:app --port 8122` (`POST /api/check {"text": "..."}`, `POST /api/check-image` multipart).

![Result card](docs/card.png)

## Why

Every company in Türkiye publishes privacy notices, and many are copy-pasted: they name channels but no legal basis, say "your rights under Art. 11 are reserved" without listing them, or say "data may be shared with third parties" without saying who. A model asked "is this compliant?" in one prompt tends to accept such sentences. A compliance check is only useful if every "present" decision points to a sentence someone can verify later, and if the trail is kept.

## Results

<!-- results:start -->
36 synthetic Turkish privacy notices (6 sectors, about 300 words each, with definition sections and vague look-alike sentences), 204 requirement decisions, 73 of them real gaps. Same local model (gemma4:12b) and the same requirement definitions on both sides.

| | Single prompt (baseline) | Compliance Guard agent |
|---|---:|---:|
| Requirement decisions correct | 99% | **100%** |
| Missed gaps (said "present" but missing) | 2 / 73 | **0 / 73** |
| False alarms (said "missing" but present) | 0 | 0 |
| Documents with every requirement right | 34 / 36 | 36 / 36 |
| Compliant / non-compliant verdict correct | 100% | 100% |
| "Present" claims whose evidence is not in the text | 3 / 133 | 0 / 131 |
| Audit record per document | no | yes |
| Avg. time per document (RTX 4070) | 3.21 s | 10.19 s |
| LLM calls per document | 1 | 10.3 |

By requirement (accuracy):

| Requirement | Baseline | Agent |
|---|---:|---:|
| Identity of the data controller | 100% | 100% |
| Purposes of processing | 97.2% | 100% |
| Recipients and purpose of transfer | 100% | 100% |
| Collection method and legal basis | 100% | 100% |
| Data subject rights (Art. 11) | 100% | 100% |
| Explicit consent / basis for special-category data | 95.8% | 100% |

The agent sent 18 requirements back for a second look after the verifier rejected the first evidence.

Scanned input: 6 notices rendered to PNG and read with RapidOCR → 91.2% of 34 decisions correct, 91.2% identical to the text run, 16.45 s per page.
<!-- results:end -->

### Example run

`KLI-02` is a clinic notice where the single prompt said "purposes: present". Its only candidate is a special-category sentence ("teşhis, tedavi ve reçete bilgileriniz kayıt altına alınır"), which says what is recorded, not why the data is processed. Real output of `uv run compliance-guard check samples/KLI-02.txt` (shortened):

```json
{"doc_id": "KLI-02", "verdict": "eksik", "missing": ["amac", "yontem_sebep", "ozel_nitelikli"],
 "special_data_terms": ["reçete", "sağlık", "tedavi", "teşhis"], "llm_calls": 11, "retries": 1, "seconds": 9.37,
 "requirements": {
  "amac": {"present": false, "attempts": 2, "evidence": [],
           "rejected": ["Muayene sırasında teşhis, tedavi ve reçete bilgileriniz kayıt altına alınır."],
           "reason": "Metinde somut işleme amaçlarını (randevu yönetimi, faturalandırma vb.) belirten bir cümle bulunmamaktadır. [4] numaralı cümle özel nitelikli veri içerdiği için şart dışıdır; ..."},
  "yontem_sebep": {"present": false, "attempts": 1, "evidence": [],
           "reason": "Metin 11. cümlede toplama yöntemlerini (kayıt masası, web formu, telefon) belirtmekte ancak bu verilerin hangi hukuki sebebe ... dayandığına dair bir ifade içermemektedir."},
  "haklar": {"present": true, "attempts": 1,
           "evidence": ["KVKK'nın 11. maddesi uyarınca; ... itiraz etme ve zararın giderilmesini talep etme haklarına sahipsiniz.",
                        "Taleplerinizi [EPOSTA] adresine veya şirket adresimize yazılı olarak iletebilirsiniz."]}}}
```

## How it works

<!-- graph:start -->
```mermaid
graph TD;
	__start__([<p>__start__</p>]):::first
	ocr(ocr)
	segment(segment)
	scan(scan)
	check(check)
	verify(verify)
	report(report)
	__end__([<p>__end__</p>]):::last
	__start__ -.-> ocr;
	__start__ -.-> segment;
	check --> verify;
	ocr --> segment;
	scan --> check;
	segment --> scan;
	verify -.-> check;
	verify -.-> report;
	report --> __end__;
```
<!-- graph:end -->

- `ocr`: scanned notices (PNG/JPG) go through RapidOCR; text input skips it (conditional edge from `START`).
- `segment`: splits the notice into numbered sentences (Turkish abbreviations like `A.Ş.`, `Cad.` kept intact).
- `scan`: finds special-category data terms (health, biometrics, criminal records…). Only then is the "explicit consent / Art. 6 basis" requirement added.
- `check`: one LLM call per requirement, returning `present` and sentence ids.
- `verify`: the verifier must quote each component from the cited sentences; code checks the quote exists and passes the component rule. Rejected requirements go back to `check` with feedback (conditional edge, max 2 attempts).
- `report`: verdict, missing requirements, and one JSON line in `data/audit.jsonl` (document SHA-256, model, evidence, rejected evidence, reasons, timing; phone numbers, national IDs, IBANs and e-mails masked).

Baseline: the same model gets the same requirement definitions in a single prompt and returns present / not present + a quote for each.

## Run it

Needs [Ollama](https://ollama.com) with `gemma4:12b`.

```bash
uv sync
uv run compliance-guard check samples/SIG-01.png       # or a .txt file; prints the audit record
uv run compliance-guard eval                          # 36 notices + 6 scanned pages, writes results/results.json
uv run compliance-guard report                        # README table, docs page, result card
uv run compliance-guard serve                         # POST /check on http://127.0.0.1:8120
uv run pytest
```

Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` in `.env` to trace every node and LLM call in LangSmith (see `.env.example`).

## Limits

- The test set is synthetic: 36 notices, 6 sectors, about 300 words each. Real notices are longer and messier.
- My first two versions of the set were too easy: the single prompt was also at 100%. The gap only showed up after I added partial elements (channel without legal basis, rights only referenced by article number, "may be shared with third parties") and definition sections that use words like "açık rıza" and "veri sorumlusu".
- This is not legal advice. The agent marks whether elements are present, with evidence; a person makes the call.
- The agent is slower and makes many more LLM calls than the baseline. In return each "present" decision is tied to sentence ids and verbatim quotes in an audit log.
- Scanned input is weaker: on the 6 rendered pages, RapidOCR drops Turkish letters (ş → s, ı → i) and swallows spaces. Matching folds diacritics on both sides, but 3 of 34 decisions still failed; all 3 were false alarms ("missing" when present) because the rule check rejected a garbled quote, not missed gaps. While testing this I found that OCR read "Şirket" as "irket", which the folded stem for "ırk" (race, a special category) matched; that stem is now matched only with its Turkish letters.
- No real personal data; companies, addresses and numbers are made up.

## Source

The idea came from my daily AI radar: AWS's post [No human, no browser, no problem: governed model access with Amazon Bedrock AgentCore](https://aws.amazon.com/blogs/machine-learning/no-human-no-browser-no-problem-governed-model-access-with-amazon-bedrock-agentcore/) is about agents that run unattended (in CI, or processing incoming records) and still need auditing and control. This project is a small, local version of that idea for a Turkish compliance task: an unattended document check where every decision leaves an audit trail.

Requirements follow KVKK Art. 10, Art. 11 and the *Aydınlatma Yükümlülüğünün Yerine Getirilmesinde Uyulacak Usul ve Esaslar Hakkında Tebliğ*.

---

Built by **Batuhan Yegin – AI Developer** · [LinkedIn](https://linkedin.com/in/yeginbatuhan) · [GitHub](https://github.com/yeginbatuhan)
