---
name: architecture-review
description: "Use when reviewing a diff, a PR or your own change for architecture: SDK leaks, concrete construction in business code, inheritance, wrong abstractions, aggregate boundaries, removals from a published API. Load alongside requesting-code-review."
---

# Mimari review

Diff'i, PR'ı ya da kendi değişikliğini incelerken `requesting-code-review` ile birlikte yükle: o review'u ister ve inceleyen ajanı dağıtır, bu skill mimari maddeleri taşır.

Her madde evet ya da hayır diye cevaplanır. "Evet" bulguyu `dosya:sembol` ile gösterir. **1, 2, 9 ve 13'te "hayır" da kanıt ister:** diff üstünde koşulan arama komutu ve çıktısı. Aşağıdaki komutlar başlangıçtır; reponun dizinine ve diline göre uyarla.

1. SDK import'u adapter dışında mı?
   - Python: `git diff -U0 | rg '^\+.*(^|\s)(import|from) (stripe|boto3|firebase_admin|openai)'`
   - TS: `git diff -U0 | rg "^\+.*from '(stripe|firebase-admin)'"`
2. Somut sınıf iş kodunun içinde mi yaratılıyor? (iş kodu dosyalarında)
   - Python: `git diff -U0 -- <iş kodu> | rg '^\+.*= [A-Z]\w+\('`
   - TS: `git diff -U0 -- <iş kodu> | rg '^\+.*new [A-Z]\w+\('`
3. Metot zinciri var mı (Demeter)?
4. Somut sınıftan gerekçesiz kalıtım var mı?
5. Tek metotlu ve tek implementasyonlu hiyerarşi var mı?
6. Var olan soyutlamaya flag ya da parametre mi ekleniyor (Metz)?
7. Aynı iş kuralı iki yerde mi tanımlı? Burada tekrar bilgi tekrarıdır (DRY); benzer görünen kod ihlal sayılmaz.
8. Tek işlem çekirdek alanda birden fazla aggregate kökünü mü güncelliyor?
9. Çekirdek tabloya modülünün dışından ham SQL mi atılıyor?
   - Python ve TS: `git diff -U0 | rg '^\+.*(SELECT|INSERT|UPDATE|DELETE) '`
10. Yayımlanmış bir API'den (başka repo, mobil istemci ya da dış sistemin kullandığı HTTP endpoint, webhook, olay şeması, paylaşılan paket export'u) bir şey mi kaldırılıyor?
11. MM §3 ihlali: yapı ve davranış aynı commit'te mi?
12. MM §3 ihlali: ilgisiz komşu koda dokunulmuş mu?
13. Tetiği olan doğruluk kalıbı eksik mi: serbest string hata kodu, dual-write, modül-global durum, SDK tipinin sızması?
    - Python: `git diff -U0 | rg '^\+.*(code\s*=\s*"|global |: dict\[.*\] = \{\})'`
    - TS: `git diff -U0 | rg '^\+(.*code: "|let \w+ = \{\})'`

Madde 11-12'nin kuralı MM §3'te, madde 13'ün kalıpları `~/.stratum/core/docs/tasarim-kaliplari/README.md` dizininde; burada yalnız sorulur.

## Yargı soruları

- Bu değişiklik başka neleri de değiştirtiyor (bağlaşım)?
- Niyet koddan okunuyor mu?
- Karmaşıklığın üç belirtisinden biri var mı: küçük bir değişiklik birçok yere dokunuyor, okuyan çok şey akılda tutmak zorunda, neyin değişeceği görünmüyor?

**Bitiş:** 13 maddenin hepsi cevaplı. Kurallar çatışırsa MM §2'deki çatışma sırasına göre karar yaz.
