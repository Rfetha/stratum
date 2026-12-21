# Singleton

**REJECTED** (MM §10)

**Grup:** yaratım · **Kaynak:** GoF

## Niyet

Bir sınıfın yalnız tek örneği olsun ve bu örneğe her yerden erişilsin. Bizde sorun ikinci yarısı: "her yerden erişim" modül-global bir değişken demek, yani gizli bağımlılık.

Reddin gerekçesi:
- Test sırası yük taşıyıcı olur: bir test örneğin durumunu değiştirir, sonraki test onu devralır.
- Bağımlılık imzada görünmez; fonksiyon neye bağlı olduğunu söylemez.
- Test sahtesi koymak için setter ya da monkeypatch gerekir.

İhtiyaç olan şey "tek örnek" ise karşılığı [Dependency Injection](dependency-injection.md): örnek composition root'ta bir kez yaratılır ve parametre olarak geçirilir.

## Tetik

- "Tek örnek olsun" isteği, modül seviyesi `_x = X()` ve onu döndüren `get_x()`.
- Fonksiyon içinde `global _x`.
- `X.instance()` ya da `__new__` ile örnek önbelleği.
- Sınıf seviyesinde `_cache: dict = {}` ve yalnız testler için `reset()`.

## Use case

Bizde ret edilen biçim: Bir LLM servisinde SSE hub'ı ve plugin fabrikası modül değişkeni olarak duruyor. Hub'ı kullanan endpoint onu import ederek alır; testte hub'a başka bir örnek koymak için modül değişkenini ezmek gerekir. Doğru biçimde hub lifespan'de bir kez yaratılır, uygulama state'ine konur ve endpoint'e `Depends` ile verilir.

## Yapı

```mermaid
classDiagram
    class SseHubGlobal {
        _hub : modül değişkeni
        get_hub()
    }
    class Endpoint
    Endpoint ..> SseHubGlobal : import eder, gizli bağımlılık
    class Lifespan {
        yaratır, ömrünü sahiplenir
    }
    class SseHub
    class EndpointDI {
        hub : parametre
    }
    Lifespan --> SseHub : bir kez yaratır
    EndpointDI --> SseHub : alır
```

## Kod örneği

Önce: modül-global örnek ve erişici.

```python
class SseHub:
    def publish(self, channel: str, line: str) -> None: ...


_hub = SseHub()


def get_hub() -> SseHub:
    return _hub


async def notify(channel: str) -> None:
    get_hub().publish(channel, "ping")  # hidden dependency
```

Sonra: örnek composition root'ta yaratılır, tüketici onu alır.

```python
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request


class SseHub:
    def publish(self, channel: str, line: str) -> None: ...


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.hub = SseHub()  # created once, owned here
    yield


def hub_dep(request: Request) -> SseHub:
    return request.app.state.hub


app = FastAPI(lifespan=lifespan)


@app.post("/notify")
async def notify(hub: SseHub = Depends(hub_dep)) -> dict:
    hub.publish("room", "ping")
    return {"ok": True}
```

Test yalnız `hub_dep`'i değiştirir; modül değişkenine dokunulmaz.

## Dikkat

- Önce dil özelliği yeter mi (Norvig): Python'da modül zaten tek örnektir, "Singleton sınıfı" yazmak gereksizdir. Ama modülün değişkenini bağımlılık olarak okumak da aynı gizli bağımlılıktır; çözüm sınıf değil, parametre.
- "Pahalı nesne bir kez yaratılsın" gerekçesi Singleton'ı haklı çıkarmaz: bir kez yaratıp geçirmek aynı sonucu verir.
- Sınıf seviyesi önbellek de aynı sorundur; fabrikanın önbelleği composition root'ta tutulmalı.
- Öneri ya da refactor'da Singleton sunuyorsan "REJECTED: gerekçe" yaz (MM §10).
