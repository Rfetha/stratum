# stratum — Evrensel AI-Assisted SDLC Çekirdeği

Kodlama metodolojisi: `~/.stratum/core/docs/kodlama-metodolojisi.md`
Tasarım kalıpları kataloğu: `~/.stratum/core/docs/tasarim-kaliplari/`

Proje-özel kurallar ilgili reponun `CLAUDE.md` / `AGENTS.md` dosyasında veya aktif bir `stratum` overlay'inde yaşar.

## İş akışı

Her işe aşağıdan ilgili skill'i yükleyerek başla; birden fazla satır tutuyorsa hepsini. Aciliyet ya da "direkt başla" isteği skill'i atlatmaz, yalnız kısaltır: soruları azalt, varsayılanını söyle, adımı yine de yürüt.

| İş | Skill |
|---|---|
| Yeni özellik, ekran, davranış değişikliği | `brainstorming` → `writing-plans`; `spec + plan` işinde onaydan ve yürütmeden önce `goldfish-review` |
| Plan yürütme | `executing-plans` · `subagent-driven-development` |
| Kullanıcı "swarm" isterse: alt ajanlarla paralel iş | `swarm` |
| Her kod değişikliği | `test-driven-development` |
| Bug, kırık test, beklenmeyen davranış | `systematic-debugging`; aynı varsayıma dayanan iki fix düştüyse `attack-the-premise` |
| "Bitti" / "geçiyor" demeden önce | `verification-before-completion` |
| Değişiklik başka yerde ne kırar, güvenmediğin diff | `blast-radius` |
| Yeni modül, arayüz, sınır kurmak · diff'i mimari açıdan incelemek · refactor | `architecture-design` · `architecture-review` · `architecture-refactor` |
| Kod neden böyle (karar, eşik, regresyon) | `why` |
| Review isteme / alma | `requesting-code-review` · `receiving-code-review` · `architecture-review` |
| PR gövdesi | `pr` |
| Domain terimi, GLOSSARY, ADR | `domain-modeling` |
| Atılacak prototip | `prototype` |
| Birincil kaynaktan araştırma | `research` |
| Skill, AGENTS.md, CLAUDE.md yazmak | `writing-for-agents`; baskı altında çiğnenebilecek bir kural ekliyorsan ayrıca `writing-skills` |
| Frontend / UI ekranı | `impeccable` |
| Diyagram, çizim | `drawing-diagrams` |
| İzole çalışma ağacı / dal kapanışı | `using-git-worktrees` · `finishing-a-development-branch` |
| Öğretmen / salt-okuma mentor modu | `rfetha-teacher` |

`grilling` yalnız kullanıcı istediğinde ("grill me").

## Paylaşılan Bilgi Tabanı (Shared Knowledge Base)

Vendor bağımsız kalıcı hafıza `~/.stratum/memory/` altında düz Markdown olarak yaşar. Tüm ajanlar (Claude Code, Antigravity, OpenCode, Pi) ve Windows/WSL aynı kaynağı paylaşır.

- **Okuma:** Oturum başında proje bağlamı gerektiğinde `~/.stratum/memory/global/MEMORY.md` dosyasını ve `stratum memory path` komutunun döndürdüğü klasördeki `MEMORY.md` dosyasını oku.
- **Yazma:** Kalıcı karar, kullanıcı tercihi, mimari gerçek ya da bug notu kaydederken vendor-özel klasörlere (`~/.claude/projects/...`) değil doğrudan `~/.stratum/memory/projects/<slug>/` (veya genel bilgiyse `~/.stratum/memory/global/`) altına yaz ve `MEMORY.md` dizinine bir satır ekle.
- **Arama:** Geçmiş kararları taramak için `stratum memory search <sorgu>` kullan.
