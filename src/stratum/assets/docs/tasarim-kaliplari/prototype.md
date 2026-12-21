# Prototype

**Grup:** yaratım · **Kaynak:** GoF

## Niyet

Yeni nesneyi sıfırdan kurmak yerine var olanı kopyalayarak yarat; gereken farkı kopyanın üstüne uygula. İstemci kopyanın somut sınıfını bilmek zorunda kalmaz.

## Tetik

- Değişmez bir nesnenin yalnız birkaç alanı farklı bir kopyası lazım.
- Nesnenin kurulumu pahalı ya da karmaşık, ama varyantları temel nesneye çok benziyor.
- Şablon bir nesne var ve her kullanımda biraz değiştirilerek çoğaltılıyor.

## Use case

Bir backend servisinde bir oyun senaryosu şablonu (zorluk, ipuçları, süre) var; her oyuncu için şablon kopyalanır ve yalnız zorluk ile süre değiştirilir. Şablon bozulmaz, her oyuncunun örneği bağımsızdır.

## Yapı

```mermaid
classDiagram
    class Prototype {
        <<protocol>>
        copy_with(changes) Prototype
    }
    class ScenarioTemplate {
        difficulty
        hints
        copy_with(changes)
    }
    ScenarioTemplate ..|> Prototype
    class Client
    Client --> Prototype : kopyalatır
```

## Kod örneği

Ayrı bir `clone()` arayüzü yazmak yerine `dataclasses.replace` (Python 3.13'ten itibaren `copy.replace` de) kopyayı ve farkı tek çağrıda verir.

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Scenario:
    difficulty: str
    time_limit_s: int
    hints: tuple[str, ...]


template = Scenario(difficulty="normal", time_limit_s=300, hints=("a", "b"))
hard = replace(template, difficulty="hard", time_limit_s=180)  # template unchanged
```

Pydantic modellerinde karşılığı `model_copy(update=...)`.

## Dikkat

- Önce dil özelliği yeter mi (Norvig): `dataclasses.replace`, `copy.replace` (Python 3.13+), Pydantic `model_copy`, TS'te nesne yayılımı (`{ ...base, x }`). Kendi `clone()` arayüzünü yazmak çoğu zaman gereksizdir.
- Derin ve sığ kopyayı ayırt et. `replace` ve `model_copy` varsayılan olarak sığdır; liste ve sözlükler kopya ile asıl nesne arasında paylaşılır ve sessizce değişir. Değişmez alan (`tuple`, `frozenset`) bu sorunu kökünden çözer.
- `model_copy(update=...)` doğrulamayı yeniden çalıştırmaz: geçersiz değer sessizce yerleşebilir. Doğrulama gerekiyorsa yeni modeli kurucuyla yarat.
- Kopyalanan nesne bir kaynak (bağlantı, dosya) tutuyorsa kopyalama kaynağı da paylaşır; bu kalıbın alanı değildir.
