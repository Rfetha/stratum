# Factory Method

**Grup:** yaratım · **Kaynak:** GoF

## Niyet

Hangi somut sınıfın yaratılacağı tek yerde seçilir; istemci yalnız soyut tipi (ya da Protocol'ü) görür. Yeni bir tür eklenince seçim yeri değişir, istemciler değişmez.

## Tetik

- Aynı `if tür == ...: X()` seçimi birden çok yerde tekrarlanıyor.
- Servis türüne ya da sağlayıcıya göre farklı istemci yaratılıyor ve yaratım ayrıntısı (anahtar, import) çağıranlara sızıyor.
- Yaratım sırasında doğrulama gerekiyor ve çağıran yarım kurulmuş nesne almamalı.

## Use case

sohbet servisi sohbeti ve bir uygulama aynı kod tabanında farklı dış istemcilere konuşuyor: OpenAI uyumlu bir LLM istemcisi, Gemini istemcisi, gömme istemcisi. Hangi istemcinin hangi anahtarla kurulacağı tek bir fonksiyonda toplanır; kapalı bir enum üzerinde `match` ve `assert_never` kullanıldığı için yeni tür eklenip dal unutulursa tip denetleyicisi hata verir ([Sum type](sum-type.md)).

## Yapı

```mermaid
classDiagram
    class ServiceType {
        <<enum>>
        LLM
        GEMINI
        EMBEDDING
    }
    class ClientFactory {
        for_service(service) Client
    }
    class Client {
        <<protocol>>
    }
    class OpenAIClient
    class GeminiClient
    ClientFactory ..> ServiceType : match
    ClientFactory --> Client : döndürür
    OpenAIClient ..|> Client
    GeminiClient ..|> Client
```

## Kod örneği

Sınıf hiyerarşisi kurmadan, tek `match`'li fonksiyon (simple factory): yaratım yeri tek, tür kapalı.

```python
from enum import Enum
from typing import Protocol, assert_never


class ServiceType(Enum):
    LLM = "llm"
    EMBEDDING = "embedding"


class Client(Protocol):
    async def call(self, text: str) -> str: ...


class OpenAIClient:
    def __init__(self, api_key: str) -> None:
        self._key = api_key

    async def call(self, text: str) -> str: ...


class EmbeddingClient:
    def __init__(self, api_key: str) -> None:
        self._key = api_key

    async def call(self, text: str) -> str: ...


def client_for(service: ServiceType, *, api_key: str) -> Client:
    if not api_key:
        raise RuntimeError(f"api key is required for {service.value}")  # fail at the boundary
    match service:
        case ServiceType.LLM:
            return OpenAIClient(api_key)
        case ServiceType.EMBEDDING:
            return EmbeddingClient(api_key)
        case _:
            assert_never(service)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): tek `match`'li bir fonksiyon (simple factory) çoğu zaman yeter. Sınıf hiyerarşisi ve alt sınıfta ezilen fabrika metodu yalnız yaratım gerçekten alt sınıfa göre değişiyorsa kurulur.
- Fabrika önbellek tutuyorsa önbellek global olmasın; fabrikayı ve önbelleğini composition root'ta yarat ve geçir.
- İki ya da daha çok ürün birlikte değişiyorsa [Abstract Factory](abstract-factory.md) devreye girer; tek ürün için o fazla.
- Yaratım dalı yalnız tek yerde yaşar; seçimi başka yerde de yapan kod fabrikayı delmiş demektir.
