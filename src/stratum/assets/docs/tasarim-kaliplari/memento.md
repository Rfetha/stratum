# Memento

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Nesnenin iç yapısını dışarı açmadan durumunu bir anlık görüntü olarak kaydet; sonra o görüntüden durumu geri yükle. Görüntüyü saklayan taraf içeriğini yorumlamaz.

## Tetik

- Undo, sürüm geri alma ya da checkpoint isteniyor.
- Bir işlem başarısız olursa önceki duruma dönmek gerekiyor.
- Geri yükleme, nesnenin iç ayrıntısını bilmek zorunda kalmadan yapılmalı.

## Use case

Bir backend servisinde koç, kullanıcının oyun profilini bir turda değiştirir. Tur yarıda hata verirse ya da kullanıcı "geri al" derse profil, turdan önceki anlık görüntüsüne döner. Anlık görüntüyü saklayan katman profilin içini bilmez, yalnız saklar ve geri verir.

## Yapı

```mermaid
classDiagram
    class Originator {
        -state
        save() Memento
        restore(memento)
    }
    class Memento {
        <<immutable>>
        state
    }
    class Caretaker {
        history list~Memento~
    }
    Originator ..> Memento : üretir
    Caretaker o--> Memento
```

## Kod örneği

Değişmez anlık görüntü; bakıcı (caretaker) yalnız yığar.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Snapshot:
    text: str
    cursor: int


class Editor:
    def __init__(self) -> None:
        self.text = ""
        self.cursor = 0

    def save(self) -> Snapshot:
        return Snapshot(self.text, self.cursor)

    def restore(self, snapshot: Snapshot) -> None:
        self.text, self.cursor = snapshot.text, snapshot.cursor


history: list[Snapshot] = []
editor = Editor()
history.append(editor.save())
editor.text = "draft"
editor.restore(history.pop())  # back to the empty state
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): değişmez değerlerde (`frozen` dataclass, `tuple`) eski değeri tutmak zaten snapshot'tır; Python'da `copy.deepcopy`, TS'te `structuredClone` çoğu durumda yeter. Ayrı memento sınıfı yalnız iç durum kapsüllü kalmalıysa gerekir.
- Büyük durumda snapshot bellek ya da depolama ister. Gerekirse görüntü yerine fark (delta) sakla.
- Derin kopya gerekir: sığ kopya, paylaşılan liste ve sözlükleri sessizce bozar ([Prototype](prototype.md) Dikkat satırı).
- Geri yükleme dış yan etkileri (gönderilmiş mail, yeniden dizinleme) geri almaz; rollback yolunda bunlar ayrıca ele alınır (plugin için `_reindex_plugin` çağrısı bu yüzden rollback'in parçasıdır).
- İsteğin kendisini geri alınabilir yapmak (undo komutu) gerekiyorsa [Command](command.md).
