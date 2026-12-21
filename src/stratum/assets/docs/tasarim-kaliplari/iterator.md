# Iterator

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Koleksiyonu iç yapısını açmadan sırayla gezmeyi sağla. Tüketici verinin liste, sayfalı API ya da akış olduğunu bilmeden aynı döngüyle gezer.

## Tetik

- Tüketici koleksiyonun liste mi, sayfalı API mi, akış mı olduğunu bilmek zorunda kalıyor.
- Aynı gezinme mantığı (sayfa sayfa çekme, tembel okuma) birden çok yerde kopyalanıyor.
- Veri büyük ya da sınırsız; hepsini belleğe almak istemiyorsun.

## Use case

Bir okul servisi takip uygulamasında bir veli, çocuğunun geçmiş yolculuk kayıtlarını listeler. Kayıtlar sunucuda sayfa sayfa gelir. Ekran kodu sayfa imleçleriyle uğraşmak yerine tek bir `for await` ile kayıtları gezer; sayfalama ayrıntısı gezgin içinde kalır.

## Yapı

```mermaid
classDiagram
    class Iterable {
        <<protocol>>
        __iter__() Iterator
    }
    class Iterator {
        <<protocol>>
        __next__() Item
    }
    class PagedRecords {
        __iter__() Iterator
    }
    class Screen
    PagedRecords ..|> Iterable
    Screen --> Iterable : for döngüsü
```

## Kod örneği

Elle iterator sınıfı yok; generator sayfalamayı gizler.

```python
from collections.abc import Callable, Iterator


def iter_records(fetch_page: Callable[[str | None], tuple[list[dict], str | None]]) -> Iterator[dict]:
    cursor: str | None = None
    while True:
        items, cursor = fetch_page(cursor)
        yield from items
        if cursor is None:
            return


# usage: the caller never sees pages
# for record in iter_records(api.list_rides): ...
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): Python'da generator ve `__iter__`, TS'te `for…of` ve async generator. Elle iterator sınıfı yazılmaz.
- Gezerken koleksiyonu değiştirmek tanımsız davranıştır; gerekirse kopyasını gez.
- Async akışta tüketici döngüden erken çıkarsa generator'ı kapat (`aclose`, `async with`); aksi halde kaynak (bağlantı) açık kalır.
- Composite ağacı kurar, Iterator onu gezer ([Composite](composite.md), README ayırt etme tablosu).
