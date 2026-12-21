# Composite

**Grup:** yapısal · **Kaynak:** GoF

## Niyet

Parça-bütün ağacında yaprak ve düğüm aynı arayüzü taşır; çağıran tek nesneyle de nesne grubuyla da aynı biçimde konuşur.

## Tetik

- Ağaç yapısında "bu yaprak mı, düğüm mü" kontrolü (`isinstance`, `if node.children`) birçok yerde tekrarlanıyor.
- Bir işlem (toplam, fiyat, çizim) hem tek öğede hem öğe grubunda aynı anlamı taşıyor.
- İç içe gruplar derinliği önceden bilinmeden kurulabiliyor.

## Use case

Bir okul servisi takip uygulamasında bir rota, durak ve alt rotalardan oluşur; "toplam yolculuk süresi" hem tek durak hem iç içe rota için sorulur. Durak ve rota aynı `duration()` arayüzünü taşırsa süre hesabı tür kontrolsüz yazılır.

## Yapı

```mermaid
classDiagram
    class Component {
        <<protocol>>
        duration() int
    }
    class Stop
    class Route {
        children Component
    }
    Stop ..|> Component
    Route ..|> Component
    Route o--> Component
```

## Kod örneği

```python
from dataclasses import dataclass
from typing import Protocol


class Component(Protocol):
    def duration(self) -> int: ...


@dataclass(frozen=True)
class Stop:
    minutes: int

    def duration(self) -> int:
        return self.minutes


@dataclass(frozen=True)
class Route:
    children: tuple[Component, ...]

    def duration(self) -> int:
        return sum(child.duration() for child in self.children)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): sabit derinlikte bir liste ya da tek bir özyinelemeli fonksiyon (`def total(node)`) çoğu zaman yeter. Composite, yaprak ve düğümün birbirinin yerine geçmesi gerçekten gerekiyorsa kurulur.
- Birleşik arayüz yaprağa anlamsız metotlar (`add_child`) taşıtmaya başlıyorsa kalıp zorlanmıştır; yalnız ortak işlemi arayüze koy.
- Composite ağacı kurar, [Iterator](iterator.md) onu gezer; ikisi birlikte kullanılır ama ayrı sorumluluktur.
- [Decorator](decorator.md) tek nesneyi sarar, Composite çok nesneyi tek arayüz altında toplar.
