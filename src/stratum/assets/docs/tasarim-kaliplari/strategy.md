# Strategy

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Aynı iş için birbirinin yerine geçen algoritmalar ortak bir sözleşme arkasına konur; kullanan taraf hangisinin çalıştığını bilmez, seçim dışarıdan (config, sağlayıcı, test) yapılır.

## Tetik

- Aynı iş için iki ya da daha çok algoritma var; seçim sağlayıcıya, config'e ya da teste göre yapılıyor.
- Algoritma farkı çağıran koda `if provider == ...` dalları olarak sızıyor.
- Testte gerçek bağımlılığı sahtesiyle değiştirmek gerekiyor.

## Use case

Bir sohbet uygulamasında LLM çağrısı sırasında istem önbelleği kullanılıp kullanılmayacağı sağlayıcıya göre değişiyor: bazı sağlayıcılar örtük önbellekler, Gemini ise açıkça oluşturulan bir önbellek tutamacı ister. Adaptör hangisinin çalıştığını bilmez; kendisine verilen stratejiyi çağırır.

## Yapı

```mermaid
classDiagram
    class Adapter {
        -cache CacheStrategy
        call(req)
    }
    class CacheStrategy {
        <<protocol>>
        apply(wire, req, caps)
    }
    class NoOpCache
    class GeminiExplicitCache
    Adapter o--> CacheStrategy
    NoOpCache ..|> CacheStrategy
    GeminiExplicitCache ..|> CacheStrategy
```

## Kod örneği

Sözleşme `Protocol`; strateji kurucudan enjekte edilir, varsayılan "hiçbir şey yapma" olur.

```python
from typing import Any, Protocol


class CacheStrategy(Protocol):
    async def apply(self, wire: dict[str, Any]) -> dict[str, Any]: ...


class NoOpCache:
    async def apply(self, wire: dict[str, Any]) -> dict[str, Any]:
        return wire


class ExplicitCache:
    def __init__(self, handle: str) -> None:
        self._handle = handle

    async def apply(self, wire: dict[str, Any]) -> dict[str, Any]:
        without_system = {k: v for k, v in wire.items() if k != "system"}
        return {**without_system, "cached_content": self._handle}


class Adapter:
    def __init__(self, cache: CacheStrategy | None = None) -> None:
        self._cache = cache or NoOpCache()

    async def call(self, wire: dict[str, Any]) -> dict[str, Any]:
        return await self._cache.apply(wire)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): TS'te fonksiyon tipi, Python'da `Callable` ya da isim → fonksiyon `dict`'i çoğu zaman yeter; tek metotlu sınıf kurma. Python'da `dict` dispatch da Strategy sayılır.
- Strategy / State / Template Method ayrımı ve karar ağacı için README'deki [ayırt etme tablosuna](README.md) bak. Kısaca: strateji dışarıdan seçilir ve kendini değiştirmez; nesne kendi durumuna göre davranış değiştiriyorsa [State](state.md), iskelet sabit adımlar değişiyorsa [Template Method](template-method.md).
- Seçimin kendisi bir yerde yapılmalı: `if` zincirini fabrikaya taşımak için [Factory Method](factory-method.md).
- Strateji sabit ve iki üç değerliyse sum type + `match` yeter ([Sum type](sum-type.md)).
