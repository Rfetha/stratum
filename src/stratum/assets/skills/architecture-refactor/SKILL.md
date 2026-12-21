---
name: architecture-refactor
description: "Use when the user asks to refactor, restructure or clean up code, or when a function is too long or a change is hard to make: load this before looking for or touching the code. Pin behavior with a test first, tidy only what the change touches, keep structure and behavior commits apart, undo wrong abstractions, migrate through a shim."
---

# Mimari refactor

Değişiklik zor görünüyorsa ya da refactor isteniyorsa yedi adımı sırayla yürüt. Hata ayıklıyorsan önce `systematic-debugging` bitsin, sonra bu skill.

1. **Davranışı sabitle.** Test yoksa önce mevcut davranışı sabitleyen test yaz (nasıl: `test-driven-development`). Testsiz soyutlama yapılmaz.
   **Bitiş:** sabitleyen test yeşil.
2. **Sınır.** Yalnız değişikliğin dokunacağı alanı düzelt (MM §3 tidy istisnası). Yapı commit'i davranış commit'inden önce gelir.
   **Bitiş:** düzeltme listesi dokunulacak fonksiyon ya da bloklarla sınırlı.
3. **Karar soruları.** Maliyet, gelir, bağlaşım, kohezyon. Düzeltme şimdi mi, sonra mı, hiç mi?
   **Bitiş:** her kalem için tek kelimelik karar.
4. **Teknikler.** Çıkar, değiştir, gerekirse geri al; guard clause; ölü kod silme. Yalnız doğrulanmış tidying'ler; her adımdan sonra test yeşil.
5. **Yanlış soyutlama.** Satır içine geri al, sonra yeniden çıkar (Metz; MM §2).
6. **Yayımlanmış API.** Ekleyerek evril; kaldırmadan önce deprecate et.
7. **Kademeli taşıma.** Eski yerde bir `shim` bırak, çağıranları taşı, en son `shim`'i sil. Her adım ayrı commit.

**Bitiş:** testler yeşil, yapı ve davranış commit'leri ayrı.
