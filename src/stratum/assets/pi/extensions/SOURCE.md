# pi eklentileri — kaynak

pi'de yerleşik alt ajan ve soru aracı yok (README: "skips features like sub-agents"). Buradaki dosyalar pi'nin **resmi örnek eklentileri**, değiştirilmeden kopyalandı:

- repo: `earendil-works/pi` · etiket `v1.6.0` · commit `faac585884ae2c013a6b1400f3e9e77f10b34bac`
- `extensions/subagent/` ← `packages/coding-agent/examples/extensions/subagent/` (index.ts, agents.ts, README.md)
- `agents/*.md` ← aynı klasörün `agents/` alt klasörü (planner, reviewer, scout, worker)
- `extensions/question.ts` ← `packages/coding-agent/examples/extensions/question.ts`

Neden npm paketi değil: eklenti ajanın içinde tam yetkiyle çalışır; üçüncü taraf paket yerine upstream'in kendi örneği sabit commit'ten alındı.
Gereken pi sürümü: ≥ 1.6.0 (proje `.pi/mcp.json` desteği de bu sürümde).
Güncelleme: elle, PR ile (yeni etiketten aynı dosyaları kopyala, bu dosyadaki commit'i değiştir).
