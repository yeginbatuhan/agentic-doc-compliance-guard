from __future__ import annotations

import time

from langsmith import traceable

from .llm import chat_json
from .rules import REQUIREMENTS

BASELINE_SYSTEM = "Sen bir KVKK uyum denetçisisin. Sadece JSON döndür."


def baseline_prompt(text: str) -> str:
    lines = "\n".join(f"- {requirement.key}: {requirement.title_tr}. {requirement.test_tr}" for requirement in REQUIREMENTS)
    return ("Aşağıdaki aydınlatma metnini KVKK 10. madde ve Aydınlatma Yükümlülüğü Tebliği açısından değerlendir. Her şart için metinde "
            "karşılanıp karşılanmadığını söyle ve karşılandıysa metinden birebir alıntı ver. 'ozel_nitelikli' şartı sadece metin özel nitelikli "
            "veri işlediğini söylüyorsa geçerlidir; değilse present yerine \"not_applicable\" yaz.\n\n"
            f"Şartlar:\n{lines}\n\nJSON biçimi: {{\"<şart>\": {{\"present\": true/false/\"not_applicable\", \"quote\": \"...\"}}, ...}}\n\nMetin:\n{text}")


@traceable(name="baseline_single_prompt")
def baseline_check(text: str) -> dict:
    started = time.perf_counter()
    answer = chat_json(baseline_prompt(text), BASELINE_SYSTEM, max_tokens=900)
    results: dict[str, dict] = {}
    for requirement in REQUIREMENTS:
        item = answer.get(requirement.key, {})
        if not isinstance(item, dict):
            item = {"present": item}
        present = item.get("present")
        results[requirement.key] = {"present": "not_applicable" if present == "not_applicable" else present is True,
                                    "quote": str(item.get("quote", ""))}
    return {"requirements": results, "seconds": round(time.perf_counter() - started, 2)}
