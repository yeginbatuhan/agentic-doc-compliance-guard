from __future__ import annotations

import random
from dataclasses import dataclass, field

SECTORS = {
    "sigorta": {
        "company": ["Anadolu Kalkan Sigorta A.Ş.", "Mavi Liman Sigorta A.Ş.", "Bereket Güvence Sigorta A.Ş."],
        "title": "Poliçe Sahiplerine Yönelik Aydınlatma Metni",
        "purposes": "poliçe düzenlenmesi, hasar dosyalarının yönetimi, prim tahsilatı ve mevzuattan doğan raporlama yükümlülüklerinin yerine getirilmesi",
        "recipients": "reasürans şirketlerine, eksper ve servis firmalarına, Sigorta Bilgi ve Gözetim Merkezine ve yetkili kamu kurumlarına",
        "channels": "acente başvuru formları, çağrı merkezi ve mobil uygulama",
        "special": "Sağlık poliçeleri kapsamında sağlık raporu ve tahlil sonuçlarınız da işlenmektedir.",
        "special_basis": "Sağlık verileriniz yalnızca açık rızanız alınarak işlenir.",
        "special_vague": "Sağlık verileriniz KVKK'ya uygun şekilde ve sıkı gizlilik kuralları çerçevesinde işlenir.",
    },
    "klinik": {
        "company": ["Işıkkent Diş Polikliniği Ltd. Şti.", "Çınaraltı Fizik Tedavi Merkezi Ltd. Şti.", "Yeşilvadi Göz Kliniği A.Ş."],
        "title": "Hasta Aydınlatma Metni",
        "purposes": "randevu planlaması, muayene ve tedavi hizmetlerinin sunulması, faturalandırma ve Sağlık Bakanlığı bildirimlerinin yapılması",
        "recipients": "Sosyal Güvenlik Kurumuna, anlaşmalı özel sigorta şirketlerine, laboratuvar hizmeti aldığımız iş ortaklarına ve Sağlık Bakanlığına",
        "channels": "kayıt masası, web sitesindeki randevu formu ve telefon",
        "special": "Muayene sırasında teşhis, tedavi ve reçete bilgileriniz kayıt altına alınır.",
        "special_basis": "Sağlık verileriniz KVKK 6. maddesindeki istisna kapsamında, sır saklama yükümlülüğü altındaki sağlık personeli tarafından işlenir.",
        "special_vague": "Sağlık verilerinizin gizliliği bizim için çok önemlidir.",
    },
    "spor": {
        "company": ["Formda Kal Spor Kulüpleri A.Ş.", "Dinamik Yaşam Spor Merkezi Ltd. Şti.", "Kuzey Rüzgârı Fitness Ltd. Şti."],
        "title": "Üyelerimize Yönelik Aydınlatma Metni",
        "purposes": "üyelik sözleşmesinin kurulması, aidat tahsilatı, salon girişlerinin yönetimi ve ders programlarının planlanması",
        "recipients": "ödeme kuruluşlarına, muhasebe hizmeti aldığımız firmaya ve talep halinde yetkili kamu kurumlarına",
        "channels": "üyelik formu, turnike sistemi ve mobil uygulama",
        "special": "Salon girişlerinde parmak izi okuyucu kullanılmaktadır.",
        "special_basis": "Parmak izi verileriniz yalnızca açık rızanız alınarak işlenir; rıza vermeyen üyeler girişte üyelik kartı kullanabilir.",
        "special_vague": "Parmak izi verileriniz şifreli olarak saklanır.",
    },
    "eticaret": {
        "company": ["Sepetim Burada Elektronik Ticaret A.Ş.", "Pazaryeri Kapında E-Ticaret A.Ş.", "Hızlı Kargo Market A.Ş."],
        "title": "Müşteri Aydınlatma Metni",
        "purposes": "siparişlerin alınması ve teslim edilmesi, ödeme işlemleri, iade ve değişim taleplerinin yönetimi ve fatura düzenlenmesi",
        "recipients": "kargo şirketlerine, ödeme hizmeti sağlayıcılarına, satıcı iş ortaklarına ve yasal talep halinde yetkili kamu kurumlarına",
        "channels": "web sitesi, mobil uygulama ve müşteri hizmetleri",
        "special": "",
        "special_basis": "",
        "special_vague": "",
    },
    "ik": {
        "company": ["Ufuk Lojistik A.Ş.", "Demirbağ Yapı Malzemeleri A.Ş.", "Telveri Bilişim Teknolojileri A.Ş."],
        "title": "Çalışan Adaylarına Yönelik Aydınlatma Metni",
        "purposes": "işe alım sürecinin yürütülmesi, adayların yetkinliklerinin değerlendirilmesi, mülakat planlaması ve iş sözleşmesinin kurulması",
        "recipients": "işe alım danışmanlık firmalarına, referans olarak gösterdiğiniz kişilere ve yasal yükümlülük halinde yetkili kamu kurumlarına",
        "channels": "kariyer sitesi başvuru formu, e-posta ile gönderilen özgeçmişler ve yüz yüze mülakatlar",
        "special": "Bazı pozisyonlar için adli sicil kaydı ve sağlık raporu talep edilmektedir.",
        "special_basis": "Adli sicil kaydı ve sağlık raporu, yalnızca ilgili mevzuatın öngördüğü pozisyonlarda kanuni yükümlülük gereği ve KVKK 6. maddesine uygun olarak işlenir.",
        "special_vague": "Bu belgeler insan kaynakları biriminde kilitli dolaplarda saklanır.",
    },
    "otel": {
        "company": ["Mavi Koy Turizm Otelcilik A.Ş.", "Kaya Teras Butik Otel Ltd. Şti.", "Altın Kum Tatil Köyü A.Ş."],
        "title": "Misafir Aydınlatma Metni",
        "purposes": "rezervasyonların alınması, konaklama hizmetinin sunulması, kimlik bildirimlerinin yapılması ve ödemelerin tahsil edilmesi",
        "recipients": "Emniyet Genel Müdürlüğü Kimlik Bildirim Sistemine, acentelere, ödeme kuruluşlarına ve yetkili kamu kurumlarına",
        "channels": "rezervasyon sitesi, resepsiyon kayıt formu ve çağrı merkezi",
        "special": "",
        "special_basis": "",
        "special_vague": "",
    },
}

CITIES = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Eskişehir"]

INTRO_NAMED = [
    "{company} (\"Şirket\") olarak, 6698 sayılı Kişisel Verilerin Korunması Kanunu (\"KVKK\") kapsamında veri sorumlusu sıfatıyla sizi bilgilendirmek isteriz. "
    "Şirket adresi: {street}, {city}; MERSİS no: {mersis}.",
    "Bu metin, veri sorumlusu {company} tarafından KVKK'nın 10. maddesi uyarınca hazırlanmıştır. Adresimiz {street}, {city}.",
]
INTRO_ANON = [
    "Bu metin, hizmetlerimizden yararlanan kişileri kişisel verilerin işlenmesi konusunda bilgilendirmek amacıyla hazırlanmıştır.",
    "Kişisel verilerinizin güvenliği bizim için önemlidir; bu nedenle sizi bilgilendirmek isteriz.",
]
PURPOSE_OK = [
    "Kişisel verileriniz {purposes} amaçlarıyla işlenmektedir.",
    "Toplanan verileriniz; {purposes} amacıyla kullanılır.",
]
PURPOSE_VAGUE = [
    "Kişisel verileriniz mevzuata uygun şekilde ve gerekli durumlarda işlenmektedir.",
    "Verileriniz yalnızca ihtiyaç duyulduğu ölçüde ve hukuka uygun amaçlarla kullanılır.",
    "Kişisel verileriniz, faaliyetlerimizin yürütülmesi için gerekli olan amaçlarla işlenebilecektir.",
]
TRANSFER_OK = [
    "Kişisel verileriniz yukarıdaki amaçlarla sınırlı olarak {recipients} aktarılabilir.",
    "Verileriniz, hizmetin sunulabilmesi için {recipients} aktarılabilmektedir.",
]
TRANSFER_VAGUE = [
    "Verileriniz güvenli sunucularda saklanır ve yetkisiz erişime karşı korunur.",
    "Verilerinizin korunması için gerekli tüm teknik ve idari tedbirler alınmaktadır.",
    "Kişisel verileriniz gerektiğinde üçüncü kişilerle paylaşılabilir.",
    "Verileriniz, mevzuatın izin verdiği hallerde ilgili taraflarla paylaşılabilecektir.",
]
METHOD_OK = [
    "Kişisel verileriniz {channels} aracılığıyla, otomatik ve kısmen otomatik yollarla toplanmakta; KVKK 5. maddesindeki sözleşmenin kurulması ve ifası, "
    "kanuni yükümlülük ve meşru menfaat hukuki sebeplerine dayanılarak işlenmektedir.",
    "Verileriniz {channels} üzerinden elektronik ve fiziki ortamda toplanır. Hukuki sebep olarak KVKK m.5/2 kapsamında sözleşmenin ifası ve "
    "hukuki yükümlülüğün yerine getirilmesi esas alınır.",
]
METHOD_VAGUE = [
    "Kişisel verileriniz çeşitli kanallardan elde edilebilir.",
    "Kişisel verileriniz {channels} aracılığıyla elektronik ortamda toplanmaktadır.",
    "Verileriniz {channels} üzerinden, otomatik ve kısmen otomatik yollarla tarafımıza ulaşmaktadır.",
]
RIGHTS_OK = [
    "KVKK'nın 11. maddesi uyarınca; kişisel verilerinizin işlenip işlenmediğini öğrenme, bilgi talep etme, eksik veya yanlış işlenmişse düzeltilmesini, "
    "silinmesini veya yok edilmesini isteme, itiraz etme ve zararın giderilmesini talep etme haklarına sahipsiniz. Taleplerinizi {email} adresine "
    "veya şirket adresimize yazılı olarak iletebilirsiniz.",
    "İlgili kişi olarak KVKK m.11 kapsamındaki haklarınızı (bilgi talebi, düzeltme, silme, aktarılan üçüncü kişileri öğrenme, itiraz ve tazminat) "
    "kullanmak için başvurunuzu {email} adresine iletebilirsiniz; talepler en geç 30 gün içinde ücretsiz sonuçlandırılır.",
]
RIGHTS_VAGUE = [
    "Müşteri memnuniyeti bizim için önemlidir; her türlü soru ve öneriniz için {email} adresine yazabilirsiniz.",
    "KVKK kapsamındaki tüm yükümlülüklerimizi eksiksiz yerine getirdiğimizi bildiririz.",
    "KVKK'nın 11. maddesinde sayılan haklarınız saklıdır.",
]
FILLER = [
    "Web sitemizde yalnızca zorunlu çerezler kullanılmaktadır. Çerez tercihlerinizi tarayıcı ayarlarınızdan değiştirebilirsiniz.",
    "Bu metin gerektiğinde güncellenebilir; güncel hali web sitemizde yayımlanır.",
    "Kampanya duyurularını almak istemiyorsanız bildirim ayarlarınızdan kapatabilirsiniz.",
]

LONG_FILLER = [
    "Kişisel verileriniz, işleme amacının gerektirdiği süre boyunca ve ilgili mevzuatta öngörülen zamanaşımı süreleri kadar saklanır; süre sonunda silinir, yok edilir veya anonim hale getirilir.",
    "Bilgi güvenliği politikamız kapsamında sistemlerimiz düzenli olarak denetlenmekte, çalışanlarımıza kişisel verilerin korunması eğitimi verilmektedir.",
    "Kimlik, iletişim, müşteri işlem ve finans bilgileriniz bu metin kapsamında işlenen veri kategorileri arasındadır.",
    "Tanımlar: Açık rıza; belirli bir konuya ilişkin, bilgilendirilmeye dayanan ve özgür iradeyle açıklanan rızadır. Anonim hale getirme; kişisel verilerin başka verilerle eşleştirilerek dahi belirli bir kişiyle ilişkilendirilemeyecek hale getirilmesidir.",
    "Veri sorumlusu; kişisel verilerin işleme amaçlarını ve vasıtalarını belirleyen, veri kayıt sisteminin kurulmasından ve yönetilmesinden sorumlu olan gerçek veya tüzel kişiyi ifade eder.",
    "İlgili kişi; kişisel verisi işlenen gerçek kişiyi, kişisel veri ise kimliği belirli veya belirlenebilir gerçek kişiye ilişkin her türlü bilgiyi ifade eder.",
    "Kişisel verilerin işlenmesinde hukuka ve dürüstlük kurallarına uygun olma, doğru ve gerektiğinde güncel olma, amaçla bağlantılı, sınırlı ve ölçülü olma ilkelerine uyulmaktadır.",
    "Erişim yetkileri görev tanımlarına göre sınırlandırılmakta, yetkisiz erişim girişimleri kayıt altına alınmakta ve düzenli olarak incelenmektedir.",
    "Şifreler ve ödeme bilgileri gibi kritik veriler şifreleme yöntemleriyle korunmakta, sunucularımız güvenlik duvarı arkasında barındırılmaktadır.",
    "Web sitemizde başka sitelere verilen bağlantıların gizlilik uygulamalarından ilgili siteler sorumludur.",
    "Hizmetlerimiz 18 yaşından küçük kişilere yönelik değildir.",
    "Verilerinizin doğru ve güncel olması için bilgilerinizde bir değişiklik olduğunda bizi bilgilendirmenizi rica ederiz.",
    "Kişisel veri ihlali yaşanması halinde durum en kısa sürede ilgili kişilere bildirilir.",
    "Bu aydınlatma metni, 6698 sayılı Kanun ve Aydınlatma Yükümlülüğünün Yerine Getirilmesinde Uyulacak Usul ve Esaslar Hakkında Tebliğ dikkate alınarak hazırlanmıştır.",
]

STANDARD_KEYS = ["veri_sorumlusu", "amac", "aktarim", "yontem_sebep", "haklar"]


@dataclass
class Document:
    doc_id: str
    sector: str
    company: str
    text: str
    truth: dict[str, bool] = field(default_factory=dict)


def build_document(index: int, sector: str, rng: random.Random, missing_rate: float = 0.35) -> Document:
    info = SECTORS[sector]
    company = info["company"][index % len(info["company"])]
    present = {key: rng.random() >= missing_rate for key in STANDARD_KEYS}
    has_special = bool(info["special"])
    if has_special:
        present["ozel_nitelikli"] = rng.random() >= 0.45
    values = {"company": company, "street": f"{rng.choice(['Atatürk', 'Cumhuriyet', 'İnönü', 'Gazi'])} Cad. No:{rng.randint(2, 180)}",
              "city": rng.choice(CITIES), "mersis": "0" + "".join(str(rng.randint(0, 9)) for _ in range(15)),
              "email": "kvkk@" + "".join(ch for ch in company.split()[0].lower() if ch.isascii() and ch.isalpha()) + ".com.tr",
              "purposes": info["purposes"], "recipients": info["recipients"], "channels": info["channels"]}
    pick = lambda options: rng.choice(options).format(**values)
    paragraphs = [info["title"] if present["veri_sorumlusu"] else info["title"].replace("Aydınlatma Metni", "Bilgilendirme")]
    paragraphs.append(pick(INTRO_NAMED) if present["veri_sorumlusu"] else pick(INTRO_ANON))
    paragraphs.append(pick(PURPOSE_OK) if present["amac"] else pick(PURPOSE_VAGUE))
    if has_special:
        paragraphs.append(info["special"] + " " + (info["special_basis"] if present["ozel_nitelikli"] else info["special_vague"]))
    paragraphs.append(pick(TRANSFER_OK) if present["aktarim"] else pick(TRANSFER_VAGUE))
    paragraphs.append(pick(METHOD_OK) if present["yontem_sebep"] else pick(METHOD_VAGUE))
    paragraphs.append(pick(RIGHTS_OK) if present["haklar"] else pick(RIGHTS_VAGUE))
    fillers = rng.sample(LONG_FILLER, 9)
    body = paragraphs[2:]
    for filler in fillers:
        body.insert(rng.randint(0, len(body)), filler)
    paragraphs = paragraphs[:2] + body + rng.sample(FILLER, 2)
    return Document(f"{sector.upper()[:3]}-{index + 1:02d}", sector, company, "\n\n".join(paragraphs), present)


def build_eval_set(per_sector: int = 6, seed: int = 31) -> list[Document]:
    rng = random.Random(seed)
    return [build_document(index, sector, rng) for sector in SECTORS for index in range(per_sector)]
