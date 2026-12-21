# Decorator

**Grup:** yapısal · **Kaynak:** GoF

## Niyet

Bir nesne, aynı arayüzü koruyan bir sarmalayıcıyla çalışma anında yeni sorumluluk kazanır (retry, log, cache, metrik). Sarmalayıcılar istenen sırayla üst üste konabilir; alt sınıf açmak gerekmez.

## Tetik

- Davranış eklemek için `XWithRetry`, `XWithLogging`, `XWithRetryAndLogging` gibi alt sınıflar çoğalıyor.
- Aynı sarma kodu (süre ölçümü, yeniden deneme) birçok çağrıda tekrarlanıyor.
- Ekleme çalışma anında, yapılandırmaya göre açılıp kapanmalı.

## Use case

Bir backend servisinde bir ürün-API istemcisine ya da Bir LLM servisinde bir araç çağrısına yeniden deneme ve süre ölçümü eklenecek. İstemci arayüzü değişmez; `Retrying(Timed(client))` olarak sarılır ve çağıran fark etmez.

## Yapı

```mermaid
classDiagram
    class Client {
        <<protocol>>
        fetch(key) str
    }
    class HttpClient
    class Retrying {
        inner Client
    }
    class Timed {
        inner Client
    }
    HttpClient ..|> Client
    Retrying ..|> Client
    Timed ..|> Client
    Retrying o--> Client
    Timed o--> Client
```

## Kod örneği

```python
import time
from typing import Protocol


class Client(Protocol):
    async def fetch(self, key: str) -> str: ...


class Retrying:
    def __init__(self, inner: Client, attempts: int = 3) -> None:
        self._inner = inner
        self._attempts = attempts

    async def fetch(self, key: str) -> str:
        for attempt in range(self._attempts):
            try:
                return await self._inner.fetch(key)
            except ConnectionError:
                if attempt == self._attempts - 1:
                    raise
        raise AssertionError("attempts must be positive")


class Timed:
    def __init__(self, inner: Client, sink: list[float]) -> None:
        self._inner = inner
        self._sink = sink

    async def fetch(self, key: str) -> str:
        start = time.perf_counter()
        try:
            return await self._inner.fetch(key)
        finally:
            self._sink.append(time.perf_counter() - start)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): Python'da tek fonksiyonu sarmak için `@decorator` sözdizimi çoğu zaman yeter. GoF Decorator ise nesneyi (arayüzüyle birlikte) sarar; ikisi aynı şey değildir.
- ilgili modül Python dekoratörüdür ama davranış eklemez, fonksiyonu `HANDLERS` sözlüğüne kaydeder: bu bir Registry'dir, Decorator değildir.
- Sarılan nesnenin somut tipine bakan kod (`isinstance`) sarmalayıcının arkasında bozulur; sarmalayıcıya yalnız Protocol üzerinden güven.
- [Proxy](proxy.md) aynı arayüzle erişimi denetler (lazy, yetki), Decorator davranış ekler; fark niyettir, yapı neredeyse aynıdır. [Adapter](adapter-acl.md) arayüzü çevirir, [Facade](facade.md) sadeleştirir.
- Sıra anlamlıdır: `Retrying(Timed(x))` her denemeyi, `Timed(Retrying(x))` toplamı ölçer.
