# Tasarım Kalıpları: katalog

Metodoloji §9'daki tetik tablosundan buraya gelinir. Önce aşağıdaki tetik dizininden kalıbın dosyasını bul, kurmadan önce o dosyayı oku. Her kalıp dosyası aynı yedi başlığı taşır: Niyet, Tetik, Use case, Yapı, Kod örneği, Bizde, Dikkat.

Birincil kaynak GoF (Gamma, Helm, Johnson, Vlissides, *Design Patterns*). Doğruluk kalıplarında Evans (DDD), Fowler ve microservices.io da kaynaktır; her dosya kendi kaynağını başlığın altında söyler.

Bütün kalıpların ortak teması: **değişeni değişmeyenden ayır.** Kalıp aranarak bulunmaz, tetik görülünce tanınır. Basit çözüm yetiyorsa kalıp kurulmaz (§2).

## Önekler

"Bizde" bölümlerindeki yollar sembol adıyla verilir, satır numarasıyla verilmez. İki önek var:

- `MA` = `backend servisi/apps/backend servisi/backend/app/`
- `VE` = `bir servis/apps/`

Ref biçimi yalnız aşağıdaki blokta gösterilir. Kalıp dosyalarında satır içi yazılan her ref gerçek bir dosyaya ve sembole işaret eder; `python -m scripts.check_pattern_paths` bunu `origin/develop`'a karşı denetler.

```text
`<dosya>#<Sembol>`
`<dosya>#<Sembol>`
```

Sembol yazılmazsa yalnız yol denetlenir. Bir sembol, kalıbın Niyet'teki rolünü gerçekten oynuyorsa "Bizde"ye girer; benzer görünmesi yetmez.

## 1. Temel OOP kavramları

Dört kavram, her biri bir soru sorar:

| Kavram | Sorduğu soru | Araç |
|---|---|---|
| Encapsulation (kapsülleme) | Bu alanı kim değiştirebilir? İç durum tek yerde mi korunuyor? | `_ad`, `frozen=True`, `readonly` |
| Abstraction (soyutlama) | Kullanıcı ne bilmek zorunda? Sözleşme yeterince dar mı? | interface, `Protocol`, fonksiyon tipi |
| Inheritance (kalıtım) | Gerçekten "bir çeşit" mi? | `class B(A)`, `extends` |
| Polymorphism (çok biçimlilik) | Çağıran, somut tipi bilmeden çağırabiliyor mu? | aynı sözleşmeyi uygulayan birden çok tip |

Kapsülleme ve soyutlama içeriyi gizler; çok biçimlilik sayesinde yeni tip eklemek, onu çağıran kodu değiştirmeyi gerektirmez.

### Kalıtım ya da kompozisyon

| | Kalıtım (IS-A) | Kompozisyon (HAS-A) |
|---|---|---|
| Bağlılık | Güçlü: alt sınıf üst sınıfın iç ayrıntısına bağlı | Gevşek: yalnız sözleşmeye bağlı |
| Zamanlama | Tanım anında sabitlenir | Çalışma anında değiştirilebilir |
| Tercih | Gerçek bir "bir çeşit" ilişkisi var ve Liskov tutuyorsa | Davranış çeşitleniyorsa (varsayılan) |

**Liskov:** alt tip, üst tipin beklendiği her yerde, çağıranı şaşırtmadan kullanılabilmeli. Alt sınıf bir metodu `NotImplementedError` ile kapatıyorsa ya da girdiyi daraltıyorsa ilişki IS-A değildir; kompozisyona çevir.

**Cohesion / coupling:** bir modülün içindekiler aynı sebeple değişmeli (yüksek cohesion); modüller birbirinin iç ayrıntısını bilmemeli (düşük coupling). Kalıpların çoğu bu ikisini birlikte iyileştirir.

## 2. Tasarım ilkeleri

| İlke | Anlamı | Uygulayan kalıplar |
|---|---|---|
| Değişeni kapsülle | Değişen kısmı ayır, değişmeyen ondan bağımsız kalsın | Strategy, State, Observer, Factory |
| Kalıtım yerine kompozisyon | HAS-A, IS-A'dan esnektir; davranış çalışma anında değişir | Strategy, Decorator, State |
| Arayüze programla | Değişken tipi soyut olsun; somut sınıf yalnız yaratımda görünsün | Strategy, Command, Observer |
| Gevşek bağlılık | Etkileşen nesneler birbirini en az bilsin | Observer, Mediator, Facade |
| Open-Closed | Genişlemeye açık, değişikliğe kapalı | Decorator, Observer |
| Dependency Inversion | Somut sınıfa değil soyutlamaya bağımlı ol | Factory Method, Abstract Factory |
| Least Knowledge | Yalnız yakın dostlarla konuş (Demeter) | Facade, Adapter |
| Hollywood | Üst seviye alt seviyeyi çağırır, tersi olmaz | Template Method, Observer |
| Single Responsibility | Bir sınıfın değişmesi için tek sebep olsun | Iterator, Composite |

Python'da soyutlama `Protocol` olur (§4, ABC değil). TS'te interface ya da fonksiyon tipi kullanılır. Tek implementasyonu olan soyutlama kurulmaz.

## 3. Doğruluk ve soyutlama

Dört kalıp doğruluk kalıbıdır: soyutlama değil, hata önler. Tetik ilk görüldüğü yerde uygulanır, Rule of Three beklenmez. Diğerleri soyutlamadır ve Rule of Three'ye tabidir (§2, §9).

## 4. Tetik → kalıp dizini

Metodoloji §9'daki tablonun her satırı bir dosyaya gider.

| Gördüğün | Kalıp | Tür |
|---|---|---|
| Kapalı küme + tipe/duruma göre dallanma (`if type ==`, serbest string hata kodu) | [Sum type + exhaustiveness](sum-type.md) | doğruluk |
| Dış SDK / API şekli domain'e ya da route'a sızıyor | [Adapter / ACL](adapter-acl.md) | doğruluk |
| DB write + yan etki (mail, kuyruk, downstream) atomik olmalı | [Transactional Outbox](outbox-uow.md) | doğruluk |
| Birden fazla yazma + event tek atomik commit | [Unit of Work](outbox-uow.md) | doğruluk |
| "Tek örnek olsun", modül-global nesne, `global` | [Dependency Injection](dependency-injection.md); reddedilen yol: [Singleton](singleton.md) | doğruluk |
| Resource lifecycle + LIFO teardown | AsyncContextManager: [Dependency Injection](dependency-injection.md) (Dikkat satırı) | doğruluk |
| Aynı iş için runtime'da değişen algoritma (sağlayıcı, depolama, cache) | [Strategy](strategy.md) | soyutlama |
| Adım sırası sabit, birkaç adım farklı; iskelet iki yerde kopya | [Template Method](template-method.md) | soyutlama |
| Aynı durum alanında birçok metotta `if/elif` | [State](state.md) | soyutlama |
| Her isteğin geçtiği kapı (kimlik, izin, hata çevirisi) | [Chain of Responsibility](chain-of-responsibility.md) | soyutlama |
| Olay türüne göre işleyici seçimi | [Mediator / Registry](mediator.md) + [Command](command.md) | soyutlama |
| Bir olaya birbirinden habersiz N tüketici | [Observer](observer.md) (kalıcı olmalıysa [Outbox](outbox-uow.md)) | soyutlama |
| Aynı `if tür: X()` yaratım seçimi birçok yerde | [Factory Method](factory-method.md) | soyutlama |
| Alt sınıf açmadan retry / log / cache eklemek | [Decorator](decorator.md) | soyutlama |
| Alt sistemi doğru sırayla 4–5 çağrıyla kullanmak | [Facade](facade.md) | soyutlama |
| Lazy, uzak ya da yetkiye bağlı erişim | [Proxy](proxy.md) | soyutlama |
| Undo, sürüm geri alma, checkpoint | [Memento](memento.md) | soyutlama |

## 5. Kalıpların niyeti

Her satır kalıbın dosyasına gider. Dosya adı kalıp adıdır.

| Grup | Kalıp | Tek satırda niyet |
|---|---|---|
| doğruluk | [Sum type](sum-type.md) | Kapalı kümeyi tipte ifade et; yeni üye her tüketiciyi tip denetiminde kırsın. |
| doğruluk | [Adapter / ACL](adapter-acl.md) | Dış arayüzü kendi sözleşmene çevir; dışarının şekli içeri sızmasın. |
| doğruluk | [Outbox / Unit of Work](outbox-uow.md) | DB yazısı ve yan etkisi tek commit'te kaydedilsin. |
| doğruluk | [Dependency Injection](dependency-injection.md) | Bağımlılık dışarıdan verilsin, ömrü composition root sahiplensin. |
| yaratım | [Singleton](singleton.md) | Tek örnek ve global erişim; bizde reddedildi, DI kullanılır. |
| yaratım | [Factory Method](factory-method.md) | Hangi somut sınıfın yaratılacağı tek yerde seçilsin. |
| yaratım | [Abstract Factory](abstract-factory.md) | Birbiriyle uyumlu nesne ailesini tek fabrikadan üret. |
| yaratım | [Builder](builder.md) | Karmaşık nesneyi adım adım kur. |
| yaratım | [Prototype](prototype.md) | Yeni nesneyi var olanı kopyalayarak yarat. |
| yapısal | [Facade](facade.md) | Karmaşık alt sisteme tek, sade bir giriş ver. |
| yapısal | [Decorator](decorator.md) | Aynı arayüzü koruyarak nesneye sorumluluk ekle. |
| yapısal | [Proxy](proxy.md) | Aynı arayüzle erişimi denetleyen bir vekil koy. |
| yapısal | [Composite](composite.md) | Parça-bütün ağacında yaprak ve düğümü aynı arayüzle kullan. |
| yapısal | [Bridge](bridge.md) | Soyutlama ile gerçeklemeyi iki bağımsız eksen olarak ayır. |
| yapısal | [Flyweight](flyweight.md) | Çok sayıda benzer nesnenin değişmez ortak durumunu paylaş. |
| davranışsal | [Strategy](strategy.md) | Aynı iş için değiştirilebilir algoritma. |
| davranışsal | [Observer](observer.md) | Konu değişince aboneler haberdar olur; konu onları tanımaz. |
| davranışsal | [Command](command.md) | İsteği nesne yap: kuyruğa al, logla, yeniden dene, geri al. |
| davranışsal | [Template Method](template-method.md) | İskelet sabit, adımlar değişsin. |
| davranışsal | [Iterator](iterator.md) | Koleksiyonu iç yapısını açmadan gez. |
| davranışsal | [State](state.md) | Davranış iç duruma göre değişsin. |
| davranışsal | [Chain of Responsibility](chain-of-responsibility.md) | İstek, işleyebilen halkaya dek zincirde dolaşsın. |
| davranışsal | [Mediator / Registry](mediator.md) | Bileşenler birbirini değil aracıyı bilsin. |
| davranışsal | [Memento](memento.md) | Kapsüllemeyi bozmadan durumu kaydet ve geri yükle. |
| davranışsal | [Visitor](visitor.md) | Eleman kümesi sabitken yeni işlemi elemanlara dokunmadan ekle. |
| davranışsal | [Interpreter](interpreter.md) | Küçük bir dilin gramerini sınıflarla tanımla. |
| birleşik | [MVC](mvc.md) | Observer + Strategy + Composite birlikte: model, görünüm, denetleyici ayrımı. |

## 6. Benzer kalıpları ayırt etme

| Benzer kalıplar | Fark |
|---|---|
| Decorator / Proxy / Adapter / Facade | Aynı arayüz + yeni davranış / aynı arayüz + erişim denetimi / arayüzü çevirir / arayüzü sadeleştirir. |
| Factory Method / Abstract Factory | Tek ürün / uyumlu ürün ailesi. |
| Observer / Mediator | Bire-çok yayın / çoktan-çoğa iletişimi merkezde toplama. |
| Iterator / Composite | Composite ağacı kurar, Iterator onu gezer. |
| Command / Outbox | Command isteği nesne yapar; Outbox o nesnenin DB commit'iyle birlikte kaydedilmesini garanti eder. |
| Strategy / State | Strategy'yi dışarıdan seçersin ve strateji kendini değiştirmez; State'te nesne kendi iç durumuna göre kendi davranışını değiştirir. |
| Strategy / Template Method | Strategy kompozisyonla çalışma anında değişir (adımı enjekte edersin); Template Method kalıtımla derleme zamanında sabitlenir. Adımlar enjekte edilebiliyorsa Strategy tercih edilir. |

### Strategy, Template Method, State: hangisi?

```text
Davranış değişiyor mu?
├─ Çalışma anında, dışarıdan verilerek       → Strategy
├─ İskelet sabit, adımlar değişiyor           → Template Method
└─ Nesnenin kendi iç durumuna göre            → State
```

İki ya da üç durum için sum type + `match` yeter ([Sum type](sum-type.md)). Python'da isim → fonksiyon `dict`'i de Strategy sayılır.
