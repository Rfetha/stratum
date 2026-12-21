# `swarm` skill — kısa tasarım

## Amaç
Tek oturum içinde, olabildiğince çok alt ajanla bağımsız işleri paralel yürütmek ve
sonucu bağımsız bir doğrulayıcıdan geçirmek. Hedef: hız ve daha az hata.

## Hedef olmayanlar
- Oturumlar ya da farklı ajanlar arası koordinasyon.
- Yeni CLI komutu, sunucu, veritabanı, bağımlılık. Teslimat yalnız skill metnidir.
- "Hatasız" garantisi. Kurallar prompt'ta durur, kodla zorlanmaz.

## Yaklaşımlar
| Yol | Artı | Eksi |
|---|---|---|
| A. pi-swarm'ı kullanmak | Kurallar zorlanıyor, kod yazılmaz | Yalnız Pi |
| **B. stratum `swarm` skill'i (seçildi)** | Alt ajanı olan her araçta çalışır | Kurallar zorlanmaz |
| C. Claude Code Workflow script'i | Denetim adımı atlanamaz | Yalnız Claude Code, serbest board yok |

## Akış
1. **Böl.** Koordinatör (ana ajan) işi bağımsız parçalara ayırır; her parçanın dosyaları
   ve kabul kriteri yazılır. Aynı dosyaya dokunan parçalar birleştirilir. Bağımlı parçalar
   sonraki dalgaya kalır. Koordinatör kod yazmaz.
2. **Aç.** Parça başına bir alt ajan, her biri ayrı git worktree'de. Sayı: bağımsız parça
   sayısı, en çok aracın eşzamanlılık sınırı. Model: kullanıcının alt ajan ayarı.
3. **Board.** Ana çalışma ağacında `.swarm/<run-id>/board.md`; `.git/info/exclude`'a eklenir.
   Yalnız sona eklenir, her gönderi tek satır: `@gönderen · tür · mesaj`
   (tür: `claim`, `done <SHA>`, `finding`, `blocked`, `verdict`).
4. **İşçi kuralları.** Board'u oku; parçanı `claim` et; küçük commit at; bitmeden board'u
   tekrar oku; test çıktısı olmadan `done` yazma. Parçanın dışına çıkman gerekirse `blocked`.
5. **Birleştir.** Koordinatör `done` commit'lerini sırayla entegrasyon dalına alır, her
   birinden sonra testleri koşar.
6. **Doğrula.** Taze bir alt ajan, kod değiştirmez. Testleri koşar, her kabul kriterini
   işçinin kullanmadığı bir yoldan kontrol eder, ne koştuğunu ve ne çıktığını yazar;
   bakamadığına "not checked" der.
7. **Bitir.** Son commit için `verdict pass` yoksa iş bitmiş sayılmaz. Kalan hata bir
   düzeltme ajanına gider; iki tur sonunda geçmiyorsa kullanıcıya raporlanır.

## Benim kararlarım (kontrol edin)
- Skill yalnız istenince çalışır ("swarm ile yap"); token maliyeti yüksek olduğu için
  kendiliğinden tetiklenmez.
- Parçaları koordinatör atar; işçi board'dan iş seçmez. Düz dosyada kilit olmadığı için
  iki ajan aynı işi alabilirdi.
- `subagent-driven-development` değişmez; `dispatching-parallel-agents` kaldırıldı. Farkı:
  paralel yazma + ortak board + son doğrulayıcı.
- Alt ajanı olmayan araçta skill `executing-plans`'a yönlendirir.
- Entegrasyon dalı `main`'e kullanıcı onayı olmadan birleştirilmez.

## Kapsam
- `src/stratum/assets/skills/swarm/` (`SKILL.md`, işçi ve doğrulayıcı prompt'ları).
- `src/stratum/assets/AGENTS.md` tablosuna bir satır.

## Başarı ölçütü
Deneme reposunda 3 bağımsız parça: işçiler paralel çalışır, board'da her parçanın `claim`
ve `done` satırı vardır, bilerek bırakılan bir hatayı doğrulayıcı yakalar.

## Kaynak
Rol, claim ve "başka yoldan doğrula" fikirleri `huggingface/pi-swarm` (Apache-2.0) ve
`huggingface/smol-swarm` `team.md` dosyasından uyarlanmıştır.
