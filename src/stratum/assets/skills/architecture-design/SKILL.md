---
name: architecture-design
description: "Use when adding a new module, class, interface, layer, external integration or table, before writing it: boundaries (adapter, composition root), module shape, DDD rules in the core domain, and when to open the pattern catalog."
---

# Mimari tasarım

Yeni modül, sınıf, arayüz, katman, dış entegrasyon ya da tablo yazmadan önce beş adımı sırayla yürüt. Kural metni `~/.stratum/core/docs/kodlama-metodolojisi.md` (MM), kalıp bilgisi `~/.stratum/core/docs/tasarim-kaliplari/` altında (TK). Bu skill onları yeniden anlatmaz, işaret eder.

**Yeri:** `writing-plans` sırasında, planın dosya yapısı yeni modül, arayüz ya da sınır içeriyorsa. Kod yazarken plan dışı bir modül çıkarsa yine. `brainstorming`'de değil (orada "ne", burada "nasıl"). TDD testin sırasını belirler, bu skill yapının şeklini.

## 1. Çekirdek alan mı?

Projenin `AGENTS.md` / `CLAUDE.md` dosyasında `Çekirdek alan: <ad>[, <ad>]` işareti varsa işi o alana ata. Çekirdek değilse düz kod yaz, adım 4'ü atla. Satırda işaret yoksa adım 4'ü atla ve bunu tek satırla söyle.
**Bitiş:** alan adı ve kararı tek cümleyle söylendi.

## 2. Sınır

- Dış SDK yalnız adapter içinde; adapter kendi tipini döndürür (ACL). Rehber: TK `adapter-acl.md`.
- Somut adapter ya da SDK sınıfı yalnız composition root'ta yaratılır. Rehber: TK `dependency-injection.md`.
- Arayüz yalnız sınırda: DB, SDK, test sahtesi.
- İç katman dış katmanı import etmez.
- Yeni sınırın yanına sınır testi yaz (örnek: `tests/architecture/test_boundaries.py`).

**Bitiş:** her dış bağımlılığın adapter'ı ve yaratıldığı composition root adlandırıldı.

## 3. Modül

- Önce dil özelliği: fonksiyon, modül ya da sum type yetiyor mu? Tek metotlu, tek implementasyonlu hiyerarşi yerine `Callable`.
- Somut sınıftan kalıtım gerekçe ister.
- Aynı işi görenler arasında en az elemanlı olanı seç (MM §2 çatışma sırasının son maddesi).
- Sınırda ham veri dar tipe çevrilir (parse don't validate); geçersiz durum tipte temsil edilemez (TK `sum-type.md`).
- Sade arayüz: `pass-through` metot ya da değişken yok; ayar parametresi yerine makul varsayılan (Ousterhout).

**Bitiş:** her yeni sınıf için "fonksiyon neden yetmedi" cevabı var.

## 4. Alan (yalnız çekirdekte)

- Kimliği önemliyse Entity, değerleri önemliyse Value Object (`frozen`).
- Bir işlem tek aggregate kökünü günceller; başka kökün durumu değişecekse outbox olayı (TK `outbox-uow.md`) ya da tek cümlelik gerekçe.
- Bir aggregate'e tek modülden erişilir (tek modül); okuma modeli repository sayılmaz.
- Adlandırma: use case uygulama akışıdır (`usecases/`); service yalnız Evans anlamında domain service.

**Bitiş:** her yeni tip Entity, Value Object ya da aggregate kökü diye etiketli.

## 5. Kalıp

Tetik görülünce TK `README.md` dizininden ilgili dosyayı oku, kuralına göre uygula. Doğruluk kalıbı ilk örnekte kurulur; soyutlama kalıbı MM §2 örnek sayısı kuralına tabidir. Tetik yoksa kalıp arama.
**Bitiş:** görülen her tetik için okunan TK dosyası ya da "tetik yok" yazıldı.
