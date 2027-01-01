from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Requirement:
    key: str
    title_tr: str
    title_en: str
    test_tr: str
    components: tuple[tuple[str, str, str], ...] = ()
    conditional: bool = False


REQUIREMENTS: list[Requirement] = [
    Requirement("veri_sorumlusu", "Veri sorumlusunun kimliği", "Identity of the data controller",
                "Metin, kişisel verileri işleyen veri sorumlusunu adıyla (şirket unvanı) tanıtıyor; tercihen adres veya MERSİS gibi tanımlayıcı bilgi veriyor. "
                "Sadece 'şirketimiz', 'biz' gibi isimsiz ifadeler yetmez.",
                (("unvan", "veri sorumlusu şirketin tam unvanı", r"a\.ş\.|ltd|şti|anonim|limited"),)),
    Requirement("amac", "İşleme amaçları", "Purposes of processing",
                "Metin, metindeki kişisel verilerin genel olarak hangi somut amaçlarla işlendiğini sayıyor (ör. sözleşmenin kurulması, faturalandırma, randevu yönetimi). "
                "'Mevzuata uygun işlenir', 'gerekli durumlarda kullanılır', 'faaliyetlerimiz için gerekli amaçlar' gibi amaç belirtmeyen genel ifadeler yetmez. Hukuki sebepler (sözleşmenin ifası, kanuni yükümlülük vb.) amaç değildir. Özel nitelikli veriye (sağlık, biyometrik, adli sicil vb.) ilişkin cümleler bu şart için kanıt sayılmaz; onlar ayrı bir şarttır.",
                (("amac", "en az bir somut işleme amacı (ör. sipariş teslimi, faturalandırma)", ""),)),
    Requirement("aktarim", "Kime ve hangi amaçla aktarıldığı", "Recipients and purpose of transfer",
                "Metin, verilerin hangi kişi veya kurum gruplarına (ör. tedarikçiler, kamu kurumları, iş ortakları) ve hangi amaçla aktarılabileceğini söylüyor "
                "ya da hiçbir üçüncü kişiye aktarılmadığını açıkça belirtiyor. 'Verileriniz güvenle saklanır' gibi saklama/güvenlik cümleleri aktarım bilgisi değildir; "
                "'üçüncü kişilerle / ilgili taraflarla paylaşılabilir' gibi alıcısı belirsiz ifadeler de yetmez.",
                (("alici", "aktarılan alıcı grubunun adı (ör. kargo şirketleri, kamu kurumları)", ""),)),
    Requirement("yontem_sebep", "Toplama yöntemi ve hukuki sebep", "Collection method and legal basis",
                "Metin, verilerin hangi yöntemle/kanalla toplandığını (ör. web formu, çağrı merkezi, kamera) VE hangi hukuki sebebe dayandığını "
                "(ör. KVKK 5. madde, sözleşmenin ifası, kanuni yükümlülük, meşru menfaat, açık rıza) belirtiyor. 'Çeşitli kanallardan elde edilebilir' yetmez; "
                "sadece kanal sayıp hukuki sebep vermeyen metin de yetmez. Özel nitelikli veriye (sağlık, biyometrik, adli sicil vb.) ilişkin cümleler bu şart için kanıt sayılmaz; onlar ayrı bir şarttır.",
                (("yontem", "verinin toplandığı kanal veya yöntem", ""),
                 ("hukuki_sebep", "KVKK 5. maddedeki hukuki sebebin adı", r"sözleşme|kanuni yükümlülü|hukuki yükümlülü|yasal yükümlülü|meşru menfaat|açık rıza|kanunlarda|hakkın tesisi|m\.?\s?5|5\.\s?madde"))),
    Requirement("haklar", "İlgili kişinin hakları (KVKK md. 11)", "Data subject rights (Art. 11)",
                "Metin, ilgili kişinin KVKK 11. madde haklarını (bilgi talep etme, düzeltme, silme, itiraz, zararın giderilmesi gibi) ve bu haklar için "
                "nasıl başvurulacağını anlatıyor. Hakları tek tek saymadan 'haklarınız saklıdır' demek, 'soru ve önerileriniz için bize ulaşın' veya "
                "'tüm yükümlülüklerimizi yerine getiriyoruz' gibi ifadeler yetmez.",
                (("haklar", "tek tek sayılan haklar (ör. bilgi talep etme, düzeltme, silme, itiraz)", r"(?:bilgi talep|düzelt|silin|silme|itiraz|zarar|tazminat|öğrenme)(?:.*?(?:bilgi talep|düzelt|silin|silme|itiraz|zarar|tazminat|öğrenme)){2}"),
                 ("basvuru", "başvurunun nereye/nasıl yapılacağı", r"başvur|ilet|adres|kep|yazılı"))),
    Requirement("ozel_nitelikli", "Özel nitelikli veri için açık rıza / hukuki sebep", "Explicit consent / basis for special-category data",
                "Metin, işlenen özel nitelikli kişisel veriler (sağlık, biyometrik, din, ceza mahkûmiyeti vb.) için açık rıza alındığını ya da "
                "KVKK 6. maddedeki istisnai hukuki sebebi açıkça belirtiyor. Sadece 'gizli tutulur', 'güvenle saklanır' veya 'KVKK'ya uygun işlenir' demek yetmez.",
                (("dayanak", "özel nitelikli veri için açık rıza veya KVKK 6. madde sebebi", r"açık rıza|6\.\s?madde|m\.?\s?6|kanuni yükümlülük|kanunlarda"),),
                conditional=True),
]

BY_KEY = {requirement.key: requirement for requirement in REQUIREMENTS}

SPECIAL_STEMS = [r"sağlık", r"sağlığ\w*", r"hastalık\w*", r"tahlil\w*", r"teşhis\w*", r"tedavi\w*", r"reçete\w*", r"engellilik\w*",
                 r"kan grub\w*", r"biyometrik\w*", r"parmak iz\w*", r"yüz tanıma\w*", r"dini inanç\w*", r"mezhep\w*", r"(?-i:[ıI]rk\w{0,3})",
                 r"etnik\w*", r"siyasi\w*", r"sendika\w*", r"ceza mahkûmiyet\w*", r"adli sicil\w*", r"sabıka\w*", r"cinsel\w*", r"genetik\w*"]

SPECIAL_PATTERN = re.compile(r"(?<![\wçğıöşü])(" + "|".join(SPECIAL_STEMS) + r")(?![\wçğıöşü])", re.I)


FOLD = str.maketrans("çğıöşüâîûÇĞIİÖŞÜÂÎÛ", "cgiosuaiuCGIIOSUAIU")


def fold(text: str) -> str:
    return text.translate(FOLD).replace("\u0307", "")


FOLDED_PATTERN = re.compile(r"(?<![\wçğıöşü])(" + "|".join(fold(stem) for stem in SPECIAL_STEMS if "rk" not in stem) + r")(?![\wçğıöşü])", re.I)


def special_data_terms(text: str) -> list[str]:
    found = {match.group(1).lower() for match in SPECIAL_PATTERN.finditer(text)}
    known = {fold(term) for term in found}
    found |= {term for term in (match.group(1).lower() for match in FOLDED_PATTERN.finditer(fold(text))) if term not in known}
    return sorted(found)


def rule_matches(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text, re.I) or re.search(fold(pattern), fold(text), re.I))


def applicable_keys(text: str) -> list[str]:
    keys = [requirement.key for requirement in REQUIREMENTS if not requirement.conditional]
    if special_data_terms(text):
        keys.append("ozel_nitelikli")
    return keys


PII_PATTERNS = [
    (re.compile(r"\b[1-9]\d{10}\b"), "[TCKN]"),
    (re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.I), "[IBAN]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EPOSTA]"),
    (re.compile(r"(?<![\d+])(?:\+90\s?|0)?\(?5\d{2}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}(?!\d)"), "[TELEFON]"),
]


def mask_pii(text: str) -> str:
    for pattern, label in PII_PATTERNS:
        text = pattern.sub(label, text)
    return text


ABBREVIATIONS = ("Cad.", "Sok.", "Mah.", "Şti.", "Ltd.", "A.Ş.", "No.", "m.", "md.", "vb.", "vs.", "Dr.", "Av.")


def split_paragraph(paragraph: str) -> list[str]:
    sentences: list[str] = []
    current: list[str] = []
    words = paragraph.split()
    for index, word in enumerate(words):
        current.append(word)
        next_word = words[index + 1] if index + 1 < len(words) else ""
        ends = word.endswith((".", "!", "?")) and not word.endswith(ABBREVIATIONS)
        if ends and (not next_word or next_word[0].isupper() or next_word[0] in "\"'(•-"):
            sentences.append(" ".join(current))
            current = []
    if current:
        sentences.append(" ".join(current))
    return sentences


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for paragraph in re.split(r"\n\s*\n|\n(?=\s*(?:[-•*]|\d+[.)])\s)", text):
        paragraph = " ".join(paragraph.split())
        if paragraph:
            sentences.extend(part for part in split_paragraph(paragraph) if len(part) > 2)
    return sentences
