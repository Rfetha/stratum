# Abstract Factory

**Grup:** yaratım · **Kaynak:** GoF

## Niyet

Birbiriyle uyumlu nesne ailesini tek fabrikadan üret. İstemci hangi ailenin kullanıldığını bilmez; ürünlerin hepsini aynı fabrikadan aldığı için karışık aile (bir sağlayıcının istemcisi, ötekinin gömmesi) oluşamaz.

## Tetik

- Birlikte değişmesi gereken iki ya da daha çok ürün var (sağlayıcıya göre istemci + gömme + önbellek).
- Ürünlerin yanlış eşleşmesi gerçek bir hata kaynağı: biri bir sağlayıcıdan, öbürü başkasından gelince çalışma zamanında bozuluyor.
- Aile sayısı küçük ve kapalı, ürün türü sayısı sabit.

## Use case

**bizde yok.** Varsayımsal senaryo: Bir oyun koçu servisi hem model istemcisini hem gömme istemcisini aynı sağlayıcıdan almalı. "Gemini ailesi" ve "OpenAI ailesi" birer fabrika olur; koç yalnız fabrikayı görür ve karışık aile kuramaz.

## Yapı

```mermaid
classDiagram
    class ProviderFactory {
        <<protocol>>
        make_llm() Llm
        make_embedder() Embedder
    }
    class GeminiFactory
    class OpenAIFactory
    class Llm {
        <<protocol>>
    }
    class Embedder {
        <<protocol>>
    }
    GeminiFactory ..|> ProviderFactory
    OpenAIFactory ..|> ProviderFactory
    ProviderFactory --> Llm
    ProviderFactory --> Embedder
```

## Kod örneği

```python
from typing import Protocol


class Llm(Protocol):
    async def complete(self, prompt: str) -> str: ...


class Embedder(Protocol):
    async def embed(self, text: str) -> list[float]: ...


class ProviderFactory(Protocol):
    def make_llm(self) -> Llm: ...
    def make_embedder(self) -> Embedder: ...


class GeminiLlm:
    async def complete(self, prompt: str) -> str: ...


class GeminiEmbedder:
    async def embed(self, text: str) -> list[float]: ...


class GeminiFactory:
    def make_llm(self) -> Llm:
        return GeminiLlm()

    def make_embedder(self) -> Embedder:
        return GeminiEmbedder()


class CoachService:
    def __init__(self, factory: ProviderFactory) -> None:
        self._llm = factory.make_llm()
        self._embedder = factory.make_embedder()  # same family by construction
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): ürün sayısı iki-üç ise `llm` ve `embedder` alanlarını taşıyan bir `dataclass` ("sağlayıcı paketi") ve onu seçen tek fonksiyon çoğu zaman yeter; fabrika sınıfları gereksizdir.
- Yeni ürün türü eklemek bütün fabrikaları değiştirir; kalıbın bedeli budur. Ürün türleri sık değişiyorsa uygun değildir.
- Tek ürün için Abstract Factory kurma; o [Factory Method](factory-method.md) işidir.
- Fabrikayı composition root'ta seç ve bağımlılık olarak geçir ([Dependency Injection](dependency-injection.md)); modül-global fabrika [Singleton](singleton.md) tuzağıdır.
