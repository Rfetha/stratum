# Proxy

**Grup:** yapısal · **Kaynak:** GoF

## Niyet

Gerçek nesnenin önüne aynı arayüzü taşıyan bir vekil konur ve erişimi o denetler: gerektiğinde yaratma (lazy), uzak çağrı ya da yetki kontrolü. Çağıran vekille gerçek nesneyi ayırt etmez.

## Tetik

- Pahalı nesne yalnız gerçekten gerektiğinde yaratılmalı.
- Erişim bir koşula (yetki, hazır olma) bağlı ve bu koşul çağıranlara sızmamalı.
- Verilmemesi gereken bir bağımlılığa erişimde gürültülü hata isteniyor.

## Use case

bir uygulama oyun içi koçta büyük bir oyun-bağlamı nesnesi yalnızca oyuncu koç ekranını açınca gerekir. Vekil nesneyi ilk `messages()` çağrısında yükler; yüklenmediyse hiç yüklemez.

## Yapı

```mermaid
classDiagram
    class Subject {
        <<protocol>>
        messages() list
    }
    class RealSubject
    class LazyProxy {
        real Subject
    }
    RealSubject ..|> Subject
    LazyProxy ..|> Subject
    LazyProxy --> RealSubject : ilk erişimde yaratır
```

## Kod örneği

```python
from typing import Callable, Protocol


class Context(Protocol):
    def messages(self) -> list[str]: ...


class LazyContext:
    def __init__(self, factory: Callable[[], Context]) -> None:
        self._factory = factory
        self._real: Context | None = None

    def messages(self) -> list[str]:
        if self._real is None:
            self._real = self._factory()
        return self._real.messages()
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): lazy için `functools.cached_property` ya da `lru_cache`, TS'te `Proxy` yerine basit bir getter çoğu zaman yeter. Vekil sınıfı yalnız arayüzün tamamını aynen yansıtmak gerekiyorsa kurulur.
- [Decorator](decorator.md) davranış ekler, Proxy erişimi denetler; yapı benzerdir, niyet farklıdır. [Adapter](adapter-acl.md) arayüzü çevirir, [Facade](facade.md) sadeleştirir.
- Vekil gerçek nesneyle aynı arayüzü taşımalı; yoksa çağıran vekili ayırt etmek zorunda kalır ve kalıp bozulur.
- JS `Proxy` sözdizimi kalıbın kendisi değildir: sarılan gerçek nesne ve aynı arayüz yoksa (`noDb` gibi) ortada vekil değil yer tutucu vardır. Üretimde sessizce başka değer döndüren yer tutucu silent fallback olur.
