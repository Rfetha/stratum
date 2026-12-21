# Builder

**Grup:** yaratım · **Kaynak:** GoF

## Niyet

Karmaşık bir nesneyi adım adım kur; yarım kurulmuş nesne dışarı çıkmasın. İstemci, kurucuya uzun bir isteğe bağlı parametre listesi vermek yerine adımları çağırır ve son adımda hazır nesneyi alır.

## Tetik

- Çok sayıda isteğe bağlı alan var ve kurucu çağrıları okunmuyor (`f(a, None, None, True)`).
- Çıktı parça parça birleşiyor ve parçaların sırası ya da varlığı koşullara bağlı.
- Kurma sırasında adımlar arası kural var (biri çağrılmadan öbürü anlamsız).

## Use case

**bizde yok.** Varsayımsal senaryo: Bir okul servisi takip uygulamasında bir servis veli için bildirim mesajı kuruyor: başlık, öğrenci adı, isteğe bağlı gecikme notu, isteğe bağlı harita bağlantısı. Alanların çoğu isteğe bağlı ve bazıları arası kural içerdiği için adım adım kurulur.

## Yapı

```mermaid
classDiagram
    class NotificationBuilder {
        delay(minutes)
        map_url(url)
        build() Notification
    }
    class Notification {
        title
        student
        delay_minutes
    }
    class Client
    Client --> NotificationBuilder : adımları çağırır
    NotificationBuilder --> Notification : build ile üretir
```

## Kod örneği

Çoğu zaman builder sınıfı gerekmez: keyword argümanlı değişmez `dataclass` aynı işi görür.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Notification:
    title: str
    student: str
    delay_minutes: int | None = None
    map_url: str | None = None


note = Notification(title="Servis yolda", student="Ada", delay_minutes=5)
```

Adım sırası ya da adımlar arası kural gerçekten gerekiyorsa builder yazılır; `build` doğrulamayı tek yerde yapar.

```python
class NotificationBuilder:
    def __init__(self, title: str, student: str) -> None:
        self._title = title
        self._student = student
        self._delay: int | None = None

    def delay(self, minutes: int) -> "NotificationBuilder":
        self._delay = minutes
        return self

    def build(self) -> Notification:
        if self._delay is not None and self._delay < 0:
            raise ValueError("delay must not be negative")
        return Notification(self._title, self._student, delay_minutes=self._delay)
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): Python'da keyword argümanları + `@dataclass(frozen=True)`, TS'te nesne literali çoğu zaman Builder'ın yerini tutar. Sınıf, yalnız adımlar arası kural ya da sıra varsa gerekir.
- Uzun parametre listesi önce parametre nesnesini çağırır (MM §8, Long Parameter List), Builder'ı değil.
- `build()` çağrılmadan yarım nesne kullanılabiliyorsa kalıp amacına ulaşmamıştır.
- Fluent zincirler `return self` ile değişken durum taşır; builder paylaşılıp eşzamanlı kullanılmamalı.
