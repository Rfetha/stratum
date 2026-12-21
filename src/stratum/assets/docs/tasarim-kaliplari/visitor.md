# Visitor

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Eleman kümesi sabitken yeni işlemi elemanlara dokunmadan ekle. İşlem, eleman sınıflarının içinde değil ayrı bir "ziyaretçi"de yaşar.

## Tetik

- Eleman tipleri nadiren değişiyor ama üstlerinde yapılacak işlemler sürekli çoğalıyor (dışa aktar, doğrula, özetle).
- Her yeni işlem için bütün eleman sınıflarını açmak gerekiyor.

## Use case

Bir okul servisi takip uygulamasında bir yolculuk planı farklı durak tiplerinden oluşur: ev, okul, ara durak. "Planın toplam süresi", "veliye gösterilecek metin", "bildirim listesi" ayrı işlemlerdir. Durak tipleri sabit; işlemler çoğalıyor. Her işlem tek bir ziyaretçi fonksiyonu olarak yazılır, durak sınıfları değişmez.

## Yapı

```mermaid
classDiagram
    class Stop {
        <<union>>
    }
    class Home
    class School
    class Waypoint
    class Visitor {
        <<function>>
        visit(stop)
    }
    Home --|> Stop
    School --|> Stop
    Waypoint --|> Stop
    Visitor ..> Stop : match
```

## Kod örneği

Python'da klasik `accept`/`visit` ikili dağıtımı gerekmez: kapalı küme + `match` aynı işi görür, yeni durak tipi eklenince tip denetleyicisi unutulan işlemi gösterir.

```python
from dataclasses import dataclass
from typing import assert_never


@dataclass(frozen=True)
class Home:
    minutes: int


@dataclass(frozen=True)
class School:
    minutes: int


@dataclass(frozen=True)
class Waypoint:
    minutes: int
    name: str


Stop = Home | School | Waypoint


def describe(stop: Stop) -> str:
    match stop:
        case Home():
            return "home"
        case School():
            return "school"
        case Waypoint(name=name):
            return f"via {name}"
        case _:
            assert_never(stop)


def total_minutes(stops: list[Stop]) -> int:
    return sum(s.minutes for s in stops)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): Python ve TS'te sum type + `match` (TS'te discriminated union + `switch`) çoğu zaman yeter; klasik Visitor dilin bu özelliği olmadığı ortamların çözümüdür.
- Yeni eleman tipi bütün ziyaretçileri bozar: kalıp işlem eklemeyi kolaylaştırır, eleman eklemeyi zorlaştırır. Elemanlar sık değişiyorsa kullanma. `assert_never` ile bu kırılma derleme/tip aşamasında görünür kalır.
- Ziyaretçi elemanın iç durumunu okumak zorunda kalır; kapsülleme gevşer.
- Ağaç yapısı (Composite) üstünde gezilecekse [Composite](composite.md) ile birlikte düşün; gezme için [Iterator](iterator.md).
