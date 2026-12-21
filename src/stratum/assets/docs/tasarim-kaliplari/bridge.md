# Bridge

**Grup:** yapısal · **Kaynak:** GoF

## Niyet

Soyutlama ile gerçekleme iki bağımsız eksen olarak ayrılır ve kompozisyonla bağlanır. Sınıf sayısı çarpım (`A × B`) yerine toplam (`A + B`) olarak büyür.

## Tetik

- `XWithY` biçiminde adlandırılmış sınıflar çoğalıyor (`OpenAIWithRedisCache`, `GeminiWithRedisCache`, ...).
- Bir eksene yeni değer eklemek, diğer eksendeki her değer için yeni sınıf gerektiriyor.
- İki boyut birbirinden bağımsız değişiyor (sağlayıcı ve depolama, bildirim türü ve kanal).

## Use case

Bir sohbet uygulamasında mesaj gönderme iki boyutlu: ne gönderiliyor (sohbet özeti, hatırlatma) ve nereye (push, e-posta). Her ikisini aynı hiyerarşide tutmak dört sınıf, yenisiyle altı sınıf verir. Bridge ile "ne" soyutlaması "nereye" gerçeklemesini taşır; her eksen kendi başına büyür.

## Yapı

```mermaid
classDiagram
    class Message {
        channel Channel
        send()
    }
    class Channel {
        <<protocol>>
        deliver(text)
    }
    class Reminder
    class Summary
    class PushChannel
    class EmailChannel
    Reminder --|> Message
    Summary --|> Message
    PushChannel ..|> Channel
    EmailChannel ..|> Channel
    Message o--> Channel
```

## Kod örneği

```python
from typing import Protocol


class Channel(Protocol):
    def deliver(self, text: str) -> None: ...


class PushChannel:
    def deliver(self, text: str) -> None: ...


class EmailChannel:
    def deliver(self, text: str) -> None: ...


class Message:
    def __init__(self, channel: Channel) -> None:
        self._channel = channel

    def body(self) -> str:
        raise NotImplementedError

    def send(self) -> None:
        self._channel.deliver(self.body())


class Reminder(Message):
    def body(self) -> str:
        return "Okul servisi 5 dakika içinde kapında."
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): ikinci eksen tek bir fonksiyon parametresi (callable) olabiliyorsa sınıf hiyerarşisi gerekmez; Python'da çoğu Bridge bir Protocol ve kurucu parametresine iner.
- İkinci eksende tek değer varsa Bridge kurulmaz (Rule of Three): tek gerçekleme için ayrı arayüz boşa soyutlamadır.
- [Strategy](strategy.md) ile yapısı aynıdır; fark niyettir: Strategy bir algoritmayı değiştirir, Bridge iki hiyerarşiyi baştan ayrı tasarlar. [Adapter](adapter-acl.md) var olan iki arayüzü sonradan uyumlar, Bridge baştan ayırır.
- Eksenler gerçekten bağımsız değilse (her kanal her mesajda farklı davranıyorsa) kalıp çoğalan arayüz yükü getirir.
