from compliance_guard import graph as graph_module
from compliance_guard.evalset import build_eval_set
from compliance_guard.evaluate import quote_found, score, empty_counts
from compliance_guard.graph import missing_components, route_after_verify, route_input
from compliance_guard.rules import applicable_keys, mask_pii, special_data_terms, split_sentences


def test_special_terms_detect_health_and_biometrics():
    assert special_data_terms("Sağlık raporu ve parmak izi verileriniz işlenir.") == ["parmak izi", "sağlık"]


def test_special_terms_ignore_similar_words():
    assert special_data_terms("Sağlıklı yaşam için dinlenme alanımızı kullanabilirsiniz.") == []


def test_conditional_requirement_only_when_special_data():
    assert "ozel_nitelikli" not in applicable_keys("Sipariş bilgileriniz işlenir.")
    assert "ozel_nitelikli" in applicable_keys("Tahlil sonuçlarınız işlenir.")


def test_sentence_split_keeps_abbreviations():
    assert split_sentences("Mavi A.Ş. Atatürk Cad. No:5, Ankara. Haklarınız vardır.") == [
        "Mavi A.Ş. Atatürk Cad. No:5, Ankara.", "Haklarınız vardır."]


def test_mask_pii_in_audit_text():
    masked = mask_pii("TC 10000000146, tel 0532 418 77 21, kvkk@ornek.com.tr")
    assert "10000000146" not in masked and "0532" not in masked and "@" not in masked


def test_legal_basis_component_needs_real_basis():
    cited = ["Verileriniz web sitesi ve çağrı merkezi aracılığıyla toplanır.", "Hukuki sebep olarak sözleşmenin ifası esas alınır."]
    good = {"yontem": "web sitesi ve çağrı merkezi", "hukuki_sebep": "sözleşmenin ifası"}
    assert missing_components("yontem_sebep", good, cited) == []
    vague = {"yontem": "web sitesi ve çağrı merkezi", "hukuki_sebep": "toplanır"}
    assert missing_components("yontem_sebep", vague, cited) == ["hukuki_sebep"]


def test_quote_must_exist_in_evidence():
    cited = ["KVKK'nın 11. maddesinde sayılan haklarınız saklıdır."]
    verdict = {"haklar": "bilgi talep etme, düzeltme, silme", "basvuru": "saklıdır"}
    assert "haklar" in missing_components("haklar", verdict, cited)


def test_rights_component_needs_three_rights():
    cited = ["Bilgi talep etme, düzeltme, silme ve itiraz haklarınızı kvkk@ornek.com adresine başvurarak kullanabilirsiniz."]
    verdict = {"haklar": "Bilgi talep etme, düzeltme, silme ve itiraz", "basvuru": "kvkk@ornek.com adresine başvurarak"}
    assert missing_components("haklar", verdict, cited) == []


def test_routes():
    assert route_input({"image_path": "a.png", "text": ""}) == "ocr"
    assert route_input({"text": "metin"}) == "segment"
    assert route_after_verify({"pending": ["amac"]}) == "check"
    assert route_after_verify({"pending": []}) == "report"


def test_eval_set_is_deterministic_and_balanced():
    first, second = build_eval_set(), build_eval_set()
    assert [doc.text for doc in first] == [doc.text for doc in second]
    assert len(first) == 36
    assert any(not all(doc.truth.values()) for doc in first) and any(all(doc.truth.values()) for doc in first)
    assert all(("ozel_nitelikli" in doc.truth) == bool(special_data_terms(doc.text)) for doc in first)


def test_score_counts_missed_violations():
    counts = empty_counts()
    score(counts, {"amac": False, "haklar": True}, {"amac": True, "haklar": True})
    assert counts["missed_violations"] == 1 and counts["false_alarms"] == 0 and counts["docs_exact"] == 0


def test_quote_found_normalizes_space():
    assert quote_found("haklarınız   saklıdır", "KVKK haklarınız saklıdır.")
    assert not quote_found("", "metin")


def test_graph_with_fake_llm(monkeypatch, tmp_path):
    def fake_chat_json(prompt, system="", max_tokens=0):
        if "Bileşenler" in prompt:
            return {"satisfied": False, "reason": "genel ifade"}
        return {"present": True, "sentence_ids": [1], "reason": "var"}

    monkeypatch.setattr(graph_module, "chat_json", fake_chat_json)
    monkeypatch.setattr(graph_module, "AUDIT_LOG", tmp_path / "audit.jsonl")
    state = graph_module.check_document("Başlık\n\nVerileriniz güvenle saklanır.", doc_id="t")
    assert state["verdict"] == "eksik"
    assert state["retries"] == 5
    assert all(not finding["present"] for finding in state["findings"].values())
    assert (tmp_path / "audit.jsonl").read_text(encoding="utf-8").count("\n") == 1


def test_ocr_text_without_turkish_letters_still_matches():
    from compliance_guard.rules import REQUIREMENTS, rule_matches

    assert special_data_terms("Saglik raporu ve tahlil sonuclariniz islenir.") == ["saglik", "tahlil"]
    assert rule_matches(REQUIREMENTS[3].components[1][2], "sozlesmenin ifasi esas alinir")


def test_quote_check_tolerates_lost_diacritics():
    cited = ["Hukuki sebep olarak KVKK m.5/2 kapsaminda sozlesmenin ifasi esas alinir.", "Verileriniz cagri merkezi uzerinden toplanir."]
    verdict = {"yontem": "çağrı merkezi", "hukuki_sebep": "sözleşmenin ifası"}
    assert missing_components("yontem_sebep", verdict, cited) == []


def test_ocr_dropped_letter_is_not_special_data():
    assert special_data_terms("Mavi Koy Turizm A.S. irket adresi") == []


def test_mask_pii_keeps_long_registry_numbers():
    from compliance_guard.rules import mask_pii

    assert mask_pii("MERSİS no: 0587752672049554") == "MERSİS no: 0587752672049554"
    assert mask_pii("tel 0532 123 45 67.") == "tel [TELEFON]."
