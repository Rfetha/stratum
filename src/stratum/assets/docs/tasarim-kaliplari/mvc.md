# MVC

**Grup:** birleşik · **Kaynak:** GoF (Observer + Strategy + Composite birleşimi)

## Niyet

Uygulamayı üç role ayır: model (veri ve kurallar), görünüm (gösterim), denetleyici (girdiyi modele çeviren). Model görünümü tanımaz; görünüm modeli izler ([Observer](observer.md)), denetleyici görünüme takılan değiştirilebilir bir davranıştır ([Strategy](strategy.md)), görünüm ağacı iç içe bileşenlerden kurulur ([Composite](composite.md)).

## Tetik

- Aynı veriyi birden çok yerde gösteriyorsun (liste, özet, rozet) ve veri değişince hepsi güncel kalmalı.
- İş kuralı, ekran kodunun içine karışmış; ekran değişince kural da değişiyor.
- Girdi işleme (tıklama, form) gösterimden bağımsız test edilmek isteniyor.

## Use case

Bir okul servisi takip uygulamasında veli, çocuğunun yolculuk durumunu hem ana ekranda bir kart olarak hem bildirimde bir özet olarak görür. Yolculuk durumu (model) bir kez tutulur; kart ve özet (görünümler) durum değişince kendini yeniler; "yolculuğu başlat" düğmesi (denetleyici) yalnız modele komut verir, ekrana doğrudan dokunmaz.

## Yapı

```mermaid
classDiagram
    class Model {
        -observers
        subscribe(view)
        set_status(status)
    }
    class View {
        <<protocol>>
        refresh(model)
    }
    class Controller {
        on_start_pressed()
    }
    class CardView
    class SummaryView
    CardView ..|> View
    SummaryView ..|> View
    Model o--> View : Observer
    Controller --> Model : günceller
    View --> Controller : Strategy
```

## Kod örneği

Model yalnız aboneleri bilir; denetleyici modele yazar, görünümler okur.

```python
from typing import Protocol


class View(Protocol):
    def refresh(self, status: str) -> None: ...


class RideModel:
    def __init__(self) -> None:
        self._status = "idle"
        self._views: list[View] = []

    def subscribe(self, view: View) -> None:
        self._views.append(view)
        view.refresh(self._status)

    def set_status(self, status: str) -> None:
        self._status = status
        for view in self._views:
            view.refresh(status)


class RideController:
    def __init__(self, model: RideModel) -> None:
        self._model = model

    def on_start_pressed(self) -> None:
        self._model.set_status("riding")


class CardView:
    def refresh(self, status: str) -> None:
        print(f"card: {status}")
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): React/Vue gibi çerçeveler durum + bileşen ayrımını hazır getirir; elle model-görünüm aboneliği kurma. Sunucu tarafında route + servis + repository katmanlaması çoğu zaman MVC'nin işini görür.
- MVC üç kalıbın birleşimidir; kalıp aramadan önce hangisinin tetiği var diye bak: yayın için [Observer](observer.md), değiştirilebilir girdi davranışı için [Strategy](strategy.md), iç içe görünüm ağacı için [Composite](composite.md).
- Denetleyici şişer (tanrı sınıf); iş kuralı modelde ya da servis katmanında kalmalı.
- Görünüm aboneliğinden çıkmazsa model onu tutar ve bellek sızar ([Observer](observer.md) Dikkat satırı).
