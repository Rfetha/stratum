# Observer

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Konu değişince kayıtlı abonelerin hepsi haberdar olur; konu onların somut tipini bilmez, aboneler de birbirinden habersizdir.

## Tetik

- Bir olaya birden çok, birbirinden habersiz tüketici tepki veriyor.
- Üretici, tüketicileri doğrudan çağırdığı için her yeni tüketicide değişiyor.
- Tüketici sayısı çalışma anında değişiyor (bağlanan, kopan istemciler).

## Use case

bir uygulama oyununda koç yeni bir mesaj ürettiğinde bu mesajı canlı akışa bağlı kullanıcı arayüzü alır; ileride aynı olayı bir analitik tüketicisi ya da bir hatırlatıcı da dinleyebilir. Koç kodu kimin dinlediğini bilmez, yalnız `notify` der.

## Yapı

```mermaid
classDiagram
    class Subject {
        subscribe(observer)
        unsubscribe(observer)
        notify(event)
    }
    class Observer {
        <<protocol>>
        update(event)
    }
    class UiStream
    class Analytics
    Subject o--> Observer
    UiStream ..|> Observer
    Analytics ..|> Observer
```

## Kod örneği

Abonelik ve bildirim; `unsubscribe` unutulursa konu aboneyi sonsuza dek tutar (bellek sızıntısı).

```python
from typing import Protocol


class Observer(Protocol):
    def update(self, event: dict) -> None: ...


class EventSubject:
    def __init__(self) -> None:
        self._observers: list[Observer] = []

    def subscribe(self, observer: Observer) -> None:
        self._observers.append(observer)

    def unsubscribe(self, observer: Observer) -> None:
        self._observers.remove(observer)

    def notify(self, event: dict) -> None:
        for observer in list(self._observers):  # copy: observers may unsubscribe while being notified
            observer.update(event)
```

## Dikkat

- Bildirim sırasına güvenilmez; abone sırası sözleşme değildir.
- Abonelikten çıkılmazsa bellek sızar; `finally` ile temizle (SSEHub bunu `subscribe`'ın `finally` bloğunda yapar). Yavaş abone üreticiyi bloklamasın: sınırlı kuyruk ve eskiyi at politikası.
- Önce dil özelliği yeter mi (Norvig): tek abonelik için `Callable` listesi, TS'te `EventTarget` ya da küçük bir `emitter` yeter; abone sınıfı gerekmez.
- Kalıcılık gerekiyorsa (olay kaybolmamalı, süreç ölebilir) bellek içi Observer yetmez; [Outbox / Unit of Work](outbox-uow.md). Global durumla Observer kurmak MM §10'a takılır.
- Bire-çok yayın değil çoktan-çoğa koordinasyon gerekiyorsa [Mediator](mediator.md) (README'deki ayırt etme tablosu).
