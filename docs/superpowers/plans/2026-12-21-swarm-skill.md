# swarm Skill Implementation Plan

**Goal:** İstendiğinde paralel alt ajan + board + doğrulayıcı ile çalışan `swarm` skill'i.

**Architecture:** Yalnız Markdown. Koordinatör kuralları `SKILL.md`'de, alt ajan metinleri iki prompt dosyasında.

**Tech Stack:** Markdown, git worktree, Python `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-21-swarm-skill-design.md`

## Global Constraints
- Yeni CLI komutu ve bağımlılık yok. Skill metni İngilizce (diğer skill'ler gibi).
- Yalnız istenince çalışır. Model adı yazılmaz: kullanıcının alt ajan ayarı.
- `main`'e kullanıcı onayı olmadan birleştirme yok. Ajan imzası yok.

## Review Focus
- İşçi `done` yazmadan ölür ya da boş döner: parça "bitti" sayılmamalı.
- Entegrasyonda çakışma: koordinatör elle kod yazmamalı, düzeltme ajanı açmalı.
- Kirli çalışma ağacı: commit'lenmemiş değişiklik worktree'lere gitmez; başta durup sormalı.
- Projede test komutu yok: doğrulayıcı `pass` yerine `not checked` yazmalı.
- İşçi worktree'den ana ağaçtaki board'a göreli yolla yazar: board yolu mutlak verilmeli.

## Tasks
### Task 1: RED baseline
- [ ] Skill olmadan taze alt ajanlardan koordinasyon planı ve dispatch prompt'u iste; eksikleri kaydet.

### Task 2: Skill
**Files:** Create `src/stratum/assets/skills/swarm/{SKILL.md,worker-prompt.md,verifier-prompt.md}`;
Modify `src/stratum/assets/AGENTS.md`, `README.md`, `llms.txt`, `tests/test_cli.py`.
- [ ] `tests/test_cli.py`: `"29 core"` bekle, kırmızı gör.
- [ ] Skill'i ve prompt'ları yaz; tabloya satır ekle; sayıları 29 yap.
- [ ] `python -m unittest discover -s tests` yeşil. Commit: `feat: add swarm skill`.

### Task 3: GREEN ve uçtan uca
- [ ] Aynı senaryoyu skill ile koştur; baseline eksikleri kapanmış olmalı.
- [ ] Deneme reposunda 3 parça: board'da her parça için `claim` ve `done`; gizli kabul kriterini doğrulayıcı yakalar.
- [ ] Taze reviewer diff'i inceler; bulguları düzelt.
