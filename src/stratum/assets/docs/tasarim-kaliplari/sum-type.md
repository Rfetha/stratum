# Sum type + exhaustiveness

**Grup:** doğruluk · **Kaynak:** Minsky (*make illegal states unrepresentable*), Wlaschin (*errors as values*)

## Niyet

Kapalı bir küme, tipte ifade edilir. Yeni bir üye eklendiğinde, kümeyi tüketen her yer tip denetiminde kırılır; çalışma anına kadar beklemez. Hata da bir değer olarak döner: çağıran "bulunamadı", "reddedildi" ve "kontrol edilemedi" arasındaki farkı tipten okur.

## Tetik

- Tip, durum ya da sonuç alanı üstünde `if/elif` ya da `if (x.type === ...)` zinciri.
- Hata kodu serbest string; yazım hatası derlemede değil prod'da çıkar.
- `None` / `null` hem "yok" hem "hata" anlamına geliyor.

## Use case

Bir sohbet uygulamasında gelen bir Firebase token'ın üç ayrı sonucu var: geçerli (kimlik), geçersiz (401) ve anahtar kaynağı çökmüş (503). Üçü tek bir `bool` ya da `None`'a sıkıştırılırsa, anahtar kaynağı kesintisi 401 olarak döner ve mobil uygulama oturumu kapatır. Sonuç, üç üyeli bir birlik olarak modellenir; route'taki `match` her üyeyi ayrı yanıtlar. Dördüncü bir sonuç eklenirse `match` tip denetiminde kırılır.

## Yapı

```mermaid
classDiagram
    class AuthResult {
        <<union>>
    }
    class Claims {
        uid
    }
    class Rejected {
        reason
    }
    class Unavailable
    AuthResult <|-- Claims
    AuthResult <|-- Rejected
    AuthResult <|-- Unavailable
    class Consumer {
        match result
        assert_never
    }
    Consumer ..> AuthResult : her üyeyi ele alır
```

## Kod örneği

Python: üyeler `frozen` dataclass, birlik `|` ile, tüketici `match` + `assert_never`.

```python
from dataclasses import dataclass
from typing import assert_never


@dataclass(frozen=True, slots=True)
class Claims:
    uid: str


@dataclass(frozen=True, slots=True)
class Rejected:
    reason: str


@dataclass(frozen=True, slots=True)
class Unavailable:
    """Token judged neither valid nor invalid: the key source is down."""


AuthResult = Claims | Rejected | Unavailable


def status_of(result: AuthResult | None) -> int:
    match result:
        case Claims():
            return 200
        case Unavailable():
            return 503
        case Rejected() | None:
            return 401
        case _:
            assert_never(result)  # yeni üye eklenirse tip denetimi burada kırılır
```

TS: discriminated union; `satisfies never` aynı işi görür.

```ts
type AuthResult =
  | { kind: "claims"; uid: string }
  | { kind: "rejected"; reason: string }
  | { kind: "unavailable" };

function statusOf(result: AuthResult): 200 | 401 | 503 {
  switch (result.kind) {
    case "claims":
      return 200;
    case "rejected":
      return 401;
    case "unavailable":
      return 503;
    default:
      return result satisfies never; // yeni üye eklenirse burada derleme hatası
  }
}

// Hata kodu da kapalı küme olabilir: serbest string yerine literal birlik.
type ErrorCode = "forbidden" | "not_found" | "household_full";
```

## Dikkat

- `else: raise` exhaustiveness değildir: çalışma anında yakalar. `assert_never` / `never` tip denetiminde yakalar. Fark, bir üyenin eklendiği gün CI'ın kırılmasıdır.
- İki ya da üç durum için sum type + `match` yeter; State ya da Strategy kurma ([State](state.md)).
- Hata üyesi, ham exception yerine değer olarak dönerse çağıran onu yutamaz; ama gerçekten programcı hatası olan durumlar (invariant ihlali) exception olarak kalır (§5).
- Üye eklemek tüketicileri bilerek kırar. Bu bir bedel değil, amaçtır; kırılan yerleri tek tek karara bağla.
