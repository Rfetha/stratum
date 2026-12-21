# Flyweight

**Grup:** yapısal · **Kaynak:** GoF

## Niyet

Çok sayıda benzer nesnenin değişmez ortak durumu (intrinsic) paylaşılır; nesneye özgü, değişken durum (extrinsic) dışarıdan verilir. Amaç bellek tasarrufudur.

## Tetik

- Ölçülmüş bir bellek sorunu var: aynı değerleri taşıyan çok sayıda (on binlerce) nesne yaşıyor.
- Nesne durumunun büyük kısmı değişmez ve nesneler arasında aynı.
- Değişken kısım nesneden ayrılıp çağırana taşınabiliyor.

## Use case

bir uygulama oyun içi koçta bir maç için on binlerce olay nesnesi tutuluyor ve her olay aynı uzun etiket ve kural metnini taşıyor. Ortak etiket bir kez yaratılıp paylaşılırsa olay başına yalnız zaman damgası ve değer kalır. Ölçüm bunu göstermedikçe bu optimizasyon yapılmaz.

## Yapı

```mermaid
classDiagram
    class EventKind {
        label str
        rule_text str
    }
    class KindPool {
        get(label) EventKind
    }
    class Event {
        kind EventKind
        at float
        value int
    }
    KindPool --> EventKind : paylaşır
    Event o--> EventKind
```

## Kod örneği

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EventKind:
    label: str
    rule_text: str


class KindPool:
    def __init__(self) -> None:
        self._kinds: dict[str, EventKind] = {}

    def get(self, label: str, rule_text: str) -> EventKind:
        if label not in self._kinds:
            self._kinds[label] = EventKind(label, rule_text)
        return self._kinds[label]


@dataclass(frozen=True, slots=True)
class Event:
    kind: EventKind
    at: float
    value: int
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): `@dataclass(slots=True)`, `sys.intern` ve değişmez `frozen` değer nesneleri çoğu bellek derdini çözer; Python'da küçük tamsayılar ve internlenmiş string'ler zaten paylaşılır.
- Yalnız ölçülmüş bellek sorununda kur; önce profil al. Havuz modül-global olursa [Singleton](singleton.md) borcu doğar ve [Dependency Injection](dependency-injection.md) bozulur; havuzu composition root'ta yarat (örnekteki gibi).
- Paylaşılan durum kesinlikle değişmez olmalı; biri değiştirirse tüm paylaşanlar etkilenir.
- [Prototype](prototype.md) kopya üretir, Flyweight kopyalamaz paylaşır; [Composite](composite.md) ile birlikte sık görülür (yapraklar flyweight).
