# Facade

**Grup:** yapısal · **Kaynak:** GoF

## Niyet

Karmaşık bir alt sisteme tek, sade bir giriş noktası verilir. Çağıran alt sistemin parçalarını, sırasını ve hata yollarını bilmez; Facade yeni işlev eklemez, var olanı sadeleştirir.

## Tetik

- Çağıran, tek bir işi yapmak için alt sistemin 4–5 parçasını doğru sırayla çağırmak zorunda.
- Aynı çağrı dizisi birden çok yerde kopyalanıyor.
- Üst katman, alt sistemin iç ayrıntılarına (kurulum sırası, ara nesneler) bağımlı hale geliyor.

## Use case

bir uygulama oyun içi koç ve sohbet servisi sohbeti aynı yoldan bir LLM yanıtı ister. Hangi sağlayıcının seçileceği, maliyet kaydının açılması, hata olunca yedeğe düşülmesi çağıranı ilgilendirmez. Çağıran tek bir `call(req)` görür; arkada yönlendirme, istemci seçimi ve maliyet kovası sırayla çalışır.

## Yapı

```mermaid
classDiagram
    class Caller
    class LLMFacade {
        call(req) Response
    }
    class Routing
    class ClientPool
    class CostBucket
    Caller --> LLMFacade
    LLMFacade --> Routing
    LLMFacade --> ClientPool
    LLMFacade --> CostBucket
```

## Kod örneği

Alt sistem parçaları ayrı kalır; Facade yalnız sırayı bilir.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    purpose: str
    text: str


class Router:
    def model_for(self, purpose: str) -> str:
        return "primary" if purpose == "chat" else "cheap"


class ClientPool:
    async def send(self, model: str, text: str) -> str: ...


class CostMeter:
    def record(self, model: str, reply: str) -> None: ...


class LLMFacade:
    def __init__(self, router: Router, pool: ClientPool, meter: CostMeter) -> None:
        self._router = router
        self._pool = pool
        self._meter = meter

    async def call(self, req: Request) -> str:
        model = self._router.model_for(req.purpose)
        reply = await self._pool.send(model, req.text)
        self._meter.record(model, reply)
        return reply
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): alt sistem çağrıları tek bir düz fonksiyona sığıyorsa sınıf gerekmez; Facade sınıfı durum ya da bağımlılık tutuyorsa değer üretir.
- Facade alt sistemi kilitlemez; ihtiyacı olan doğrudan alt parçaya inebilir. Yeni işlev biriktiren Facade "god object"e döner.
- [Adapter](adapter-acl.md) arayüzü çevirir, Facade arayüzü sadeleştirir. [Proxy](proxy.md) aynı arayüzle erişimi denetler, [Decorator](decorator.md) aynı arayüze davranış ekler.
- Tek parçaya delege eden ince sarmalayıcı Facade değildir; deletion testinde karmaşıklığı çağıranlara yayıyorsa modül değer üretiyor demektir.
