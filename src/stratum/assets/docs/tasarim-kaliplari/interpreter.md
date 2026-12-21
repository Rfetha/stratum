# Interpreter

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Küçük bir dilin gramerini sınıflarla (her kural bir düğüm) tanımla ve o dildeki cümleleri bir ağaç üzerinde yorumla.

## Tetik

- Kullanıcının ya da operatörün ifade yazması gerekiyor (filtre, kural, koşul) ve bu ifadeler sabit bir gramere uyuyor.
- Kural listesi kodu her değiştirdiğinde yeniden dağıtmayı gerektiriyor.

## Use case

Bir backend servisinde bir ürün yöneticisi "gün 3'ten sonra ve kullanıcı kutuyu açmamışsa hatırlat" gibi hatırlatma kurallarını koda dokunmadan yazmak ister. Küçük bir koşul dili tanımlanır: `Gt(day, 3) AND Not(box_opened)`. Her kural bir düğümdür; ağaç kullanıcı durumuna karşı değerlendirilir.

## Yapı

```mermaid
classDiagram
    class Expr {
        <<protocol>>
        eval(ctx) bool
    }
    class Gt
    class Not
    class And
    Gt ..|> Expr
    Not ..|> Expr
    And ..|> Expr
    And o--> Expr
    Not o--> Expr
```

## Kod örneği

Her gramer kuralı küçük bir değer nesnesi; `eval` ağacı gezer.

```python
from dataclasses import dataclass
from typing import Protocol


class Expr(Protocol):
    def eval(self, ctx: dict) -> bool: ...


@dataclass(frozen=True)
class Gt:
    key: str
    value: int

    def eval(self, ctx: dict) -> bool:
        return ctx[self.key] > self.value


@dataclass(frozen=True)
class Flag:
    key: str

    def eval(self, ctx: dict) -> bool:
        return bool(ctx[self.key])


@dataclass(frozen=True)
class Not:
    inner: Expr

    def eval(self, ctx: dict) -> bool:
        return not self.inner.eval(ctx)


@dataclass(frozen=True)
class And:
    left: Expr
    right: Expr

    def eval(self, ctx: dict) -> bool:
        return self.left.eval(ctx) and self.right.eval(ctx)


rule = And(Gt("day", 3), Not(Flag("box_opened")))
assert rule.eval({"day": 4, "box_opened": False})
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): çoğu zaman bir `dict` ya da koşul tablosu ile fonksiyon listesi yeter; ifadeyi konfigürasyon verisi (JSON eşiği, enum) olarak ver, dil yazma.
- Gramer büyürse sınıf sayısı patlar ve hata ayıklama zorlaşır; o noktada parser üreteci ya da hazır bir ifade kütüphanesi kullan.
- Kullanıcıdan gelen ifadeyi `eval`/`exec` ile çalıştırma; ağaç tabanlı yorumlayıcı yalnız tanımlı düğümleri çalıştırdığı için bu riski taşımaz; girdiyi yine kenarda doğrula.
- Gramerin düğümleri bir ağaç oluşturur; ağaç yapısı için [Composite](composite.md), üstünde yeni işlem eklemek için [Visitor](visitor.md).
