# Chain of Responsibility

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

İstek, onu işleyebilen bir halkaya ulaşana dek bir zincirde dolaşır. Gönderen hangi halkanın işleyeceğini bilmez; her halka işler, reddeder ya da bir sonrakine geçirir. Web'de bunun adı middleware.

## Tetik

- Her isteğin geçmesi gereken bir kapı (kimlik, izin, hız sınırı, hata çevirisi) route'lara tek tek konuyor.
- Kapıların sırası önemli ve ayrı ayrı değiştirilebilir olmalı.
- Yeni bir kapı eklemek tüm route'lara dokunmayı gerektirmemeli.

## Use case

Bir backend servisinde gelen her HTTP isteği önce kimlik okunur, sonra hız sınırlayıcıdan, sonra route'a geçer. Hız sınırlayıcı doğrulanmış kullanıcıyı anahtar olarak kullanabilsin diye kimlik doğrulaması ondan önce çalışmalıdır; sıra davranışın parçasıdır.

## Yapı

```mermaid
classDiagram
    class Handler {
        <<protocol>>
        handle(request, next)
    }
    class Identity
    class RateLimit
    class Route
    Identity ..|> Handler
    RateLimit ..|> Handler
    Identity --> RateLimit : next
    RateLimit --> Route : next
```

## Kod örneği

Her halka `next`'i çağırarak devam eder ya da çağırmayıp zinciri keser.

```python
from collections.abc import Awaitable, Callable

Request = dict
Next = Callable[[Request], Awaitable[str]]
Middleware = Callable[[Request, Next], Awaitable[str]]


async def identity(req: Request, next_: Next) -> str:
    req["user"] = req.get("token", "anonymous")  # reads the token, never refuses
    return await next_(req)


async def rate_limit(req: Request, next_: Next) -> str:
    if req.get("calls", 0) > 100:
        return "429"  # short-circuit: chain stops here
    return await next_(req)


def chain(middlewares: list[Middleware], route: Callable[[Request], Awaitable[str]]) -> Next:
    handler: Next = route
    for mw in reversed(middlewares):
        handler = (lambda mw, nxt: (lambda req: mw(req, nxt)))(mw, handler)
    return handler
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): framework middleware'i zaten zincirdir (ASGI, Hono, Express); elle halka sınıfı kurma, framework'ün `use` / `add_middleware`'ini kullan.
- Halkaların sırası davranışı belirler; sıra değişince güvenlik açılabilir. Sırayı kodda tek yerde ve görünür tut (`main.py`, `app.ts`).
- İsteğin hiç işlenmeme ihtimalini sonda yakala (varsayılan 404/401); sessiz düşme yok.
- Halka iptali (`CancelledError`) yutmamalı; geçirmeli.
- Gevşek koordinasyon ve çoktan-çoğa iletişim değil, doğrusal geçit: çoktan-çoğa için [Mediator](mediator.md).
