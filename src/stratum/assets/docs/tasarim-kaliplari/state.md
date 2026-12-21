# State

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Nesnenin davranışı iç durumuna göre değişir; her durum kendi davranışını taşır, böylece her metotta tekrarlanan `if/elif` zinciri ortadan kalkar.

## Tetik

- Aynı durum alanı üstünde birden çok metotta tekrarlanan `if/elif` var.
- Geçerli geçişler belli ve yanlış geçiş bug demek (sipariş "teslim edildi"den "hazırlanıyor"a dönemez).
- Durum eklendikçe her metotta yeni dal açmak gerekiyor.

## Use case

Bir backend servisinde bir oyun turu şu durumlardan geçer: kullanıcı mesajı hazırlanır, çıkarım yapılır, kayıt yazılır, koç yanıtlar, tur kapanır. Kullanıcı onay beklerken tur durur, bir buton basışıyla kaldığı yerden sürer. Her durumda hangi işin yapılacağı ve sonraki durum tek yerde tanımlanır.

## Yapı

```mermaid
classDiagram
    class Turn {
        -state TurnState
        advance()
    }
    class TurnState {
        <<protocol>>
        handle(turn)
    }
    class Preparing
    class WaitingConfirm
    class Done
    Turn o--> TurnState
    Preparing ..|> TurnState
    WaitingConfirm ..|> TurnState
    Done ..|> TurnState
```

## Kod örneği

Her durum nesnesi bir sonraki durumu döndürür; `Turn` durum içini bilmez.

```python
from typing import Protocol


class TurnState(Protocol):
    def handle(self, turn: "Turn") -> "TurnState": ...


class Preparing:
    def handle(self, turn: "Turn") -> TurnState:
        turn.log.append("prepared")
        return WaitingConfirm()


class WaitingConfirm:
    def handle(self, turn: "Turn") -> TurnState:
        if not turn.confirmed:
            return self  # stay until the tap arrives
        return Done()


class Done:
    def handle(self, turn: "Turn") -> TurnState:
        return self


class Turn:
    def __init__(self) -> None:
        self.state: TurnState = Preparing()
        self.confirmed = False
        self.log: list[str] = []

    def advance(self) -> None:
        self.state = self.state.handle(self)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): iki ya da üç durum için sum type + `match` yeter ([Sum type](sum-type.md)); geçiş tablosu (`dict[(durum, olay)] -> durum`) de çoğu zaman sınıfsız çözer. Karmaşık, kalıcılaşan akışta ise LangGraph `StateGraph` zaten durum makinesidir; elle State sınıfları kurma.
- Strategy / State / Template Method ayrımı README'deki [tabloda ve karar ağacında](README.md): State'te nesne kendi iç durumuna göre kendi davranışını değiştirir; strateji dışarıdan verilir ([Strategy](strategy.md)).
- Geçersiz geçişi tipte ya da testte yakala; durum nesnesi yeni durumu döndürdüğü için geçiş kuralları tek yerde toplanır.
- Durumlar çoğaldıkça sınıf sayısı patlar; durumlar veri farkıysa (yalnız bir alan) State yerine enum + tablo.
