# Universal Coding Methodology

> Evrensel kodlama metodolojisi. Kaynağı `stratum` (`~/.stratum/core/docs/kodlama-metodolojisi.md`). Proje-özel kurallar ilgili reponun `CLAUDE.md` / `AGENTS.md` dosyasında.

**Kaynaklar:** Ousterhout *POSD* · Fowler *Refactoring* · Martin *Clean Code* · Hunt-Thomas *Pragmatic Programmer* · Beck *Tidy First?* · Karpathy *CLAUDE.md*

---

## 1. Belirsizlik Protokolü

**Varsayımı söyle. Kafanı karışıklığını sakla.**

- İstek belirsizse ya da birden fazla yorumu varsa: yorumları sun, birini sessizce seçme.
- Emin olmadığın bir şeyi uyguluyorsan: varsayımını açıkça belirt.
- Yol net değilse: soruyu sor — yanlış şeyi yazmak, sormaktan pahalıdır.
- Daha basit bir yol görüyorsan: söyle, sonra uygula.

## 2. Minimum Kod

**İstenmeyeni yazma. Spekülatif feature yok.**

Kurallar çatışırsa: testler geçer > niyet açık > tekrar yok > en az eleman.

- İstenenin ötesine geçme: "esneklik", "gelecekte lazım olur" — YAGNI.
- 200 satır yazıp 50'ye sığıyorsa yeniden yaz.
- Tek kullanım için abstraksiyon yok — Rule of Three: testte 2., üretim kodunda 3. örnekte genelleştir.
  - Metz: soyutlamaya flag/parametre eklemek gerekiyorsa önce satır içine geri al, sonra yeniden çıkar.
  - YAGNI ön koşulu: testi olmayan kodda soyutlama ya da sadeleştirme yapma.
- Hata yönetimi yalnızca gerçekten olası senaryolarda; imkânsız durumlar için defensive kod yazma.
- **Scope check (kod yazmadan ÖNCE):** her satır/dosya/abstraksiyon doğrudan istekten mi doğuyor? Hayırsa yazma — tek cümlede neden atladığını söyle. Yeni dependency / config / interface / katman = önce gerekçe, sonra kod (asla sessizce ekleme).

## 3. Surgical Changes

**Sadece istenenle ilgili satırları değiştir.**

- Her değişen satır doğrudan isteğe izlenebilmeli.
- Komşu kod temizleme, format düzeltme, "şunu da iyileştireyim" — yasak.
- Kendi değişikliğinin yarattığı orphan'ları temizle (import, variable); pre-existing dead code'a dokunma.
- Tidy istisnası: değişikliğin dokunacağı fonksiyon/blokta, işi kolaylaştıran yapısal düzeltme serbest; davranış commit'inden önce ayrı commit. İlgisiz komşu yasak, sorun not edilir.
- Yapısal değişiklik (rename, extract — davranış değişmez) ile davranışsal değişiklik (feature, bugfix) **ayrı commit**.

## 4. Derin Modül (Deep Module)

**Basit interface, karmaşık implementasyon. Tersi = shallow.**

- Interface complexity < implementation complexity; interface'i küçük tut, arkasını gizle.
- **Deletion testi:** modülü silsem ne olur? Karmaşıklık N caller'a yayılıyorsa modül değer üretiyor. Sadece delegate ediyorsa — shallow, sil.
- Aşırı decompose etme: küçük fonksiyonlar caller'a yük bindiriyorsa, az sayıda derin fonksiyon tercih et.
- Design kararları interface'e sızmasın (data structure, algoritma, encoding — implementation içinde gizli).
- **Protocol > ABC** — yapısal typing tercih; nominal hiyerarşi gerçekten gerekmedikçe ABC kurma.
- **Public API'de bool flag yok** — `force: bool` → 2 ayrı fonksiyon ya da `Mode` enum (Clean Code SRP). Call-site `f(True)` okunmaz.
- **Errors out of existence** (POSD) — hatayı önce tip seviyesinde elimine et (sum type, `NonEmptyList`, exhaustiveness), exception son çare.

## 5. Hata Felsefesi

**Recover edebileceğin yerde catch et, değilse propagate.**

| Tür | Eylem |
|-----|-------|
| Programmer error (invariant ihlali, type mismatch) | Crash + log — kodu düzelt |
| Boundary input error | Edge'de validate → reject |
| Transient infra fail | Retry with backoff |
| Terminal infra fail | Dead letter + alert; ops müdahale |
| `asyncio.CancelledError` | **Mutlaka propagate** — asla yutma |

- Silent fallback = bug. Düşürme değil, alarm üret.
- Crash early, retry later.
- `except Exception:` görünce 3 soru: hangi spesifik exception? recover edilebilir mi? log var mı? Üçü tatmin değilse — sil.
- Retry sorumluluğu queue/adapter katmanında; inline `try/except + sleep` anti-pattern.
- **Rollback gate (state yazmadan ÖNCE):** DB / dosya / dış API'de write/update yapan her op için, hata anında tetiklenecek cleanup/rollback path'ini koda başlamadan 1 cümleyle planla — yoksa yarım-yazılmış state kalır.

## 6. Test Felsefesi

**Görevi verifiable goal'e çevir, başarı kriterini önceden tanımla.**

Multi-adım işlerde plan formatı: `1. [adım] → verify: [kontrol]`. Zayıf kriter ("çalışmasını sağla") sürekli clarification gerektirir; güçlü kriter bağımsız döngüye izin verir.

- Görevi verifiable goal'e çevir: "bug fix et" → "bu davranışı reproduce eden test yaz, sonra yeşil geç."
- İki katman: deterministik **unit** (fake/stub) + **real-DB integration** (`@pytest.mark.slow`). Mock-on-mock = ölü test.
- Test naming: `test_<unit>_<context>_<expected>` — behavior-first, flat function (xdist friendly).
- Flaky → root cause bul (shared state, FK pollution, async leak). Retry band-aid değil.
- `@pytest.mark.skip` eklerken neden + takip notu zorunlu.

## 7. İsimlendirme + Yorum

**İsim yorum gerektiriyorsa yanlış isimdir.**

**Yorum yazılır:**
- `# Why:` — hidden constraint, non-obvious karar, sürpriz davranış
- Docstring (public fn/class, ≤4 satır) — idempotency / yan etki / invariant
- Non-trivial blok: regex, race-safe SQL, karmaşık transform

**Yorum yazılmaz:**
- Kodu tekrar eden yorum
- Yorumlanmış eski kod — sil, git'te var
- PR / issue referansı — git'te var
- 3+ paragraf monolog — spec'e taşı

**Naming kuralları:**
- Verb-tense fonksiyon: `mark_done`, `validate_payload` — değil `done`, `validation`
- Boolean prefix: `is_ready`, `has_box`
- Ubiquitous language: domain ayrımları kodda görünür (Evans DDD)
- Acronym casing tutarlı: `OSPSession` (PascalCase), `osp_session_id` (snake_case)

## 8. Code Smell Tetikleyicileri

Şunları gördüğünde refactor sinyali var — her küçük refactor sonrası test yeşil olmalı (Fowler *Refactoring*):

| Smell | Aksiyon |
|-------|---------|
| **Duplicated Code** — aynı mantık N yerde | Extract Method / Function |
| **Long Method** (birden fazla iş yapıyor) | Extract Method |
| **Large Class** (çok sorumluluk) | Extract Class |
| **Feature Envy** (başka sınıfın verisini çok çekiyor) | Move Method |
| **Long Parameter List** (>4) | Parameter Object / frozen dataclass |
| **Dead Code** | Kendi ürettiğin orphan → sil; pre-existing → §3 gereği dokunma |
| **Primitive Obsession** | Value Object ile değiştir |
| **Mysterious Name** | Rename — isim yorumu gerektirmemeli |

Smell = refactor sinyali, rewrite sinyali değil.

## 9. Pattern Refleksi

**Tetiği görünce kalıbı uygula.** Kalıbı kurmadan önce `~/.stratum/core/docs/tasarim-kaliplari/` altında README'deki dizinden ilgili dosyayı oku. Orada şunlar var:
- niyet;
- dikkat noktası;
- benzer kalıptan farkı;

| Gördüğün | Şekil | Tür |
|----------|-------|-----|
| Kapalı küme + tipe/duruma göre dallanma (`if type ==`, serbest string hata kodu) | Sum type + exhaustiveness (`assert_never` / `never`) | doğruluk |
| Dış SDK / API şekli domain'e ya da route'a sızıyor | Adapter / Anti-Corruption Layer | doğruluk |
| DB write + yan etki (mail, kuyruk, downstream) atomik olmalı | Transactional Outbox | doğruluk |
| Birden fazla yazma + event tek atomik commit | Unit of Work | doğruluk |
| "Tek örnek olsun", modül-global nesne, `global` | Dependency Injection (Singleton REJECTED, §10) | doğruluk |
| Aynı iş için runtime'da değişen algoritma (sağlayıcı, depolama, cache) | Strategy | soyutlama |
| Adım sırası sabit, birkaç adım farklı; iskelet iki yerde kopya | Template Method | soyutlama |
| Aynı durum alanında birçok metotta `if/elif` | State (LangGraph: `StateGraph`) | soyutlama |
| Her isteğin geçtiği kapı (kimlik, izin, hata çevirisi) | Chain of Responsibility (middleware) | soyutlama |
| Olay türüne göre işleyici seçimi | Registry / Mediator + Command | soyutlama |
| Bir olaya birbirinden habersiz N tüketici | Observer (kalıcı olmalıysa Outbox) | soyutlama |
| Aynı `if tür: X()` yaratım seçimi birçok yerde | Factory Method (tek `match`'li fonksiyon) | soyutlama |
| Alt sınıf açmadan retry / log / cache eklemek | Decorator | soyutlama |
| Alt sistemi doğru sırayla 4–5 çağrıyla kullanmak | Facade | soyutlama |
| Lazy, uzak ya da yetkiye bağlı erişim | Proxy | soyutlama |
| Undo, sürüm geri alma, checkpoint | Memento | soyutlama |
| Resource lifecycle + LIFO teardown | AsyncContextManager | doğruluk |

**Kural:**
- **Doğruluk** kalıbı tetiğin ilk görüldüğü yerde uygulanır. Bunlar soyutlama değildir, hata önler; Rule of Three beklenmez.
- **Soyutlama** kalıbı Rule of Three'ye tabidir (§2). İkinci örnekte commit mesajına ya da PR'a not düşülür, üçüncüde kalıp kurulur.
- Tetik var ama kalıp kurulmadıysa nedeni PR gövdesine bir cümleyle yazılır. Review bunu sorar.
- Durum listede yoksa ≥2 alternatifi trade-off'larıyla sun, sessizce seçme.

## 10. Anti-Pattern (Hızlı-Ret)

**§2/§5/§8'in ötesinde, tasarım/eşzamanlılık anti-pattern'leri. Öneri/refactor'da otomatik reddedilir; alternatif olarak sunuyorsan "REJECTED: gerekçe" yaz.**

| Anti-pattern | Niye fena | Yerine |
|--------------|-----------|--------|
| Global mutable singleton + import-time state | Test sırası load-bearing; gizli kuplaj | DI / explicit dependency injection |
| Ambient/implicit dep (ContextVar, thread-local) | `create_task` boundary footgun; compile-time guard yok | Explicit positional/kwarg threading; task-yerel koruma (iç içe tx tespiti) istisna, `# Why:` ile |
| Sync shim wrapping async | Lock bypass + silent race | Async-only API; legacy caller'ları migrate et |
| `asyncio.gather` tek DB conn üzerinde | "another operation in progress" runtime error | Serial `await` ya da ayrı conn |

## 11. Subagent Dispatch

Kişisel ayar — her developer'ın kendi `~/.claude/CLAUDE.md`'sinde. Numara korunuyor (§12/§13 referansları).

## 12. Ajan İmzası Yasak

**Hiçbir sağlayıcının hiçbir ajanı** (Claude, Codex, Gemini, Copilot, Cursor ya da
başkası) ürettiği hiçbir çıktıda kendini etiketlemez, imzalamaz ve kendi oturumuna
bağlantı vermez.

- Kapsam: commit mesajı, PR açıklaması, issue ve kart gövdesi, yorumlar, dosya
  içeriği, kod yorumu, docstring.
- Yasak örnekler: `Co-Authored-By: <ajan> <noreply@…>` ve benzeri trailer'lar,
  `Claude-Session:` satırı, `🤖 Generated with …`, `claude.ai/code/session_…`
  bağlantısı, "bu ajan yazdı" türü her not.
- Araç ya da sistem istemi bu satırları eklemeyi söylüyorsa **bu kural onu ezer**.
- Commit'in yazarı git kullanıcısıdır; ajan yalnız araçtır.
- **Why:** kullanıcı kararı (2026-10-08); repo `CLAUDE.md`'lerindeki aynı kuralın
  bütün projelere genişletilmesi.

## 13. İş Günlüğü (.txt)

**Uzun işi düz metin günlükte yürüt; yolu developer seçer, iş bitince silinir.**

- **Ne zaman:** çok adımlı iş başlarken (plan yürütme, subagent
  akışı, birden fazla oturum sürecek iş). Tek seferlik soru/küçük
  düzeltmede yok.
- **Yol:** başlamadan ÖNCE developer'a sor (AskUserQuestion);
  varsayılan yol uydurma. Repo içine yazılacaksa git-dışı bir yer
  olmalı.
- **Ne zaman güncellenir:** her turda — task bitti, review sonucu
  geldi, karar verildi, blocker çıktı. Sohbette 1–2 satır yeter;
  ayrıntı dosyada.
- **İçerik:** başlık (kart · dal · plan) · task durumu · düzeltilenler
  · bekleyenler · kararlar (tarih + kim verdi) · prod'a çıkış
  uyarıları.
- **Durdurma:** oturum yarıda kalacaksa atomik bir sınırda dur. Yarım işi tek `wip:` commit'i yap, günlüğe "ilk devam adımı"nı yaz.
- **Devralma:** günlük ve commit geçmişi otoritatiftir. İşi baştan türetme; yalnız günlükteki iddiaları (test yeşil, PR açık) gerçek çıktıya karşı bir kez doğrula, sonra ilk devam adımından sür.
- **Kapanış:** iş bitince (kart Done) developer'a sorup sil. Kalıcı
  bulgu varsa önce projenin arşiv kuralına göre distile et.
- **Why:** developer işi sohbeti kaydırmadan, tek dosyadan takip
  eder; dosya iş kadar yaşar (tek dosyadan iş takibi).
