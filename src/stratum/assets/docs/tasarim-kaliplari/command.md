# Command

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

İsteği bir nesneye (ya da veriye) dönüştür; böylece kuyruğa alınır, loglanır, yeniden denenir ya da geri alınır. İsteği veren ile işi yapan birbirini tanımaz.

## Tetik

- İş hemen değil sonra çalışacak (kuyruk, zamanlayıcı).
- Aynı iş hata sonrası yeniden denenecek ya da geri alınacak.
- İsteğin kaydı (log, denetim) işin kendisi kadar önemli.

## Use case

Bir backend servisinde kullanıcı bir hatırlatıcı kurduğunda "şu zamanda şu kullanıcıya şu mesajı gönder" isteği o an gönderilmez; bir komut olarak saklanır, zamanı gelince bir işleyici çalıştırır, başarısız olursa yeniden denenir.

## Yapı

```mermaid
classDiagram
    class Command {
        <<protocol>>
        execute()
    }
    class SendReminder {
        user_id
        text
        execute()
    }
    class Invoker {
        queue(command)
        run_next()
    }
    class Receiver
    SendReminder ..|> Command
    SendReminder --> Receiver
    Invoker o--> Command
```

## Kod örneği

Komut sınıf değil veridir: tür adı + yük. İşleyici ayrı bir kayıtta durur, böylece kuyruğa serileştirilebilir.

```python
from collections.abc import Awaitable, Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    kind: str
    payload: dict


Handler = Callable[[dict], Awaitable[None]]
HANDLERS: dict[str, Handler] = {}


async def run(command: Command) -> None:
    handler = HANDLERS.get(command.kind)
    if handler is None:
        raise LookupError(f"no handler for {command.kind}")
    await handler(command.payload)  # queue, log and retry wrap this single call
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): her eylem için sınıf açılmaz; `functools.partial`, closure ya da veri (`kind` + `payload`) + handler kaydı yeter. Sınıf, yalnız geri alma (`undo`) gerektiğinde değer katar.
- Komut serileştirilecekse yük JSON'a sığmalı; closure kuyruğa konamaz.
- Yeniden deneme güvenli olsun diye işleyici idempotent olmalı (`idempotency_key`).
- Command isteği nesne yapar; o nesnenin DB commit'iyle birlikte kaydedilmesini garanti eden [Outbox](outbox-uow.md)'tır (README ayırt etme tablosu). Geri alma için durum kaydı gerekiyorsa [Memento](memento.md).
