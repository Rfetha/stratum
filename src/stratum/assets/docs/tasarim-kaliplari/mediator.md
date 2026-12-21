# Mediator / Registry

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Bileşenler birbirini değil aracıyı bilir; aralarındaki koordinasyon tek yerde toplanır. Registry, aracının en sade biçimidir: "bu tür olay için hangi işleyici?" sorusunu cevaplayan bir kayıt.

## Tetik

- Olay türüne göre işleyici seçiliyor (`if event == ...` zinciri ya da dağınık dispatch).
- Bileşenler çoktan çoğa birbirini çağırıyor, bağımlılıklar ağa dönüşüyor.
- Yeni işleyici eklemek, onu çağıran kodu değiştirmeyi gerektiriyor.

## Use case

Bir LLM servisinde bir sohbet odasındaki mesaj, bildirim ve ödeme olayları farklı işleyicilere gider. Üretici "şu türde olay oldu" der; hangi işleyicinin çalışacağını kayıt bilir. Yeni olay türü yeni bir işleyici kaydı demektir.

## Yapı

```mermaid
classDiagram
    class Registry {
        register(kind, handler)
        dispatch(kind, payload)
    }
    class Handler {
        <<protocol>>
        __call__(payload)
    }
    class Producer
    class MailHandler
    class PushHandler
    Producer --> Registry : dispatch
    Registry o--> Handler
    MailHandler ..|> Handler
    PushHandler ..|> Handler
```

## Kod örneği

Kayıt çift tanımı baştan reddeder, bilinmeyen türü sessizce yutmaz.

```python
from collections.abc import Awaitable, Callable

Handler = Callable[[dict], Awaitable[None]]


class UnhandledEventError(Exception):
    pass


class Registry:
    def __init__(self) -> None:
        self._handlers: dict[str, Handler] = {}

    def register(self, kind: str, handler: Handler) -> None:
        if kind in self._handlers:
            raise RuntimeError(f"duplicate handler: {kind}")  # fail-fast at import time
        self._handlers[kind] = handler

    async def dispatch(self, kind: str, payload: dict) -> None:
        handler = self._handlers.get(kind)
        if handler is None:
            raise UnhandledEventError(kind)
        await handler(payload)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): `dict[str, Callable]` zaten registry'dir; sınıf yalnız çift kayıt koruması, test enjeksiyonu ya da tipli hata gibi bir değer katıyorsa gerekir.
- Aracı zamanla tanrı sınıfa dönüşebilir: yalnız yönlendirsin, iş mantığı taşımasın.
- Observer yayın yapar (bir olay, çok abone); Mediator koordine eder (README ayırt etme tablosu): [Observer](observer.md). İsteğin kendisi nesneye çevriliyorsa [Command](command.md).
- Kayıtsız türü fail-fast ele al; yeniden denemek eksik işleyiciyi düzeltmez, doğrudan dead letter.
