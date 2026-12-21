# Transactional Outbox + Unit of Work

**Grup:** doğruluk · **Kaynak:** Fowler (Unit of Work), microservices.io (Transactional Outbox), Cosmic Python

## Niyet

Bir DB yazısı ve onun yan etkisi (mail, audit, kuyruk mesajı) tek commit'te kaydedilsin: ya ikisi de olur ya hiçbiri. Unit of Work birden fazla yazmayı tek atomik birim yapar ve sınırı kendisi çizer; Outbox yan etkiyi, doğrudan göndermek yerine aynı transaction'da bir tabloya (ya da kuyruğa) yazar, ayrı bir tüketici sonra işler.

## Tetik

- Aynı istekte DB yazısı ve bir dış çağrı ya da mesaj var.
- Commit'ten sonra `send_mail()` gibi doğrudan bir çağrı yazılmak isteniyor (dual-write).
- Birden fazla tablo yazısı birlikte başarılı ya da başarısız olmalı.

## Use case

Bir backend servisinde bir oyuncu lisans satın aldığında lisans satırı yazılır ve "lisansın hazır" maili gitmelidir. Süreç commit ile mail arasında ölürse mail kaybolur; mail önce gidip commit başarısız olursa kullanıcı olmayan bir lisans için mail alır. Çözüm: lisans satırı ve "mail gönder" olayı aynı transaction'a yazılır; mail, olayı kuyruktan alan bir tüketici tarafından gönderilir. bir mobil API servisinde aynı ihtiyaç daha küçüktür: hane üyesi eklerken kapasite kontrolü ve insert tek transaction içinde, hane satırı kilitlenerek yapılır.

## Yapı

```mermaid
classDiagram
    class Service {
        usecase()
    }
    class UnitOfWork {
        transaction()
    }
    class Tx {
        conn
        emit_event()
    }
    class OutboxTable {
        event_type
        payload
        idempotency_key
    }
    class Consumer {
        handle()
    }
    Service --> UnitOfWork : sınırı açar
    UnitOfWork --> Tx : verir
    Tx --> OutboxTable : aynı transaction'da yazar
    Consumer --> OutboxTable : sonra okur
```

## Kod örneği

Python: ContextVar'sız, yalnız şekil. `transaction()` temiz çıkışta commit, hata varsa rollback yapar; olay aynı bağlantıyla yazılır.

```python
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Tx:
    conn: Any  # open connection inside the transaction

    async def emit_event(self, *, event_type: str, payload: dict, idempotency_key: str) -> int | None:
        """Row in the outbox table, same transaction. None if the key already exists."""
        return await self.conn.fetchval(
            "INSERT INTO outbox (event_type, payload, idempotency_key) VALUES ($1, $2, $3) "
            "ON CONFLICT (idempotency_key) DO NOTHING RETURNING id",
            event_type, payload, idempotency_key,
        )


class UnitOfWork:
    def __init__(self, pool: Any) -> None:
        self._pool = pool

    @asynccontextmanager
    async def transaction(self):
        async with self._pool.acquire() as conn:
            async with conn.transaction():  # commit on clean exit, rollback on exception
                yield Tx(conn)


async def grant_license(uow: UnitOfWork, order_ref: str) -> None:
    async with uow.transaction() as tx:
        await tx.conn.execute("INSERT INTO licenses (order_ref) VALUES ($1)", order_ref)
        await tx.emit_event(
            event_type="license_ready", payload={"order_ref": order_ref}, idempotency_key=f"lic:{order_ref}"
        )
```

TS: Drizzle transaction'ı; satır kilidi ve kapasite kontrolü tek birim içinde.

```ts
const MAX_PARENTS = 2;

export async function addMember(db: Db, householdId: string, userId: string): Promise<void> {
  await db.transaction(async (tx) => {
    // Satırı kilitle: paralel iki davet sıraya girer.
    const [locked] = await tx
      .select({ id: households.id })
      .from(households)
      .where(eq(households.id, householdId))
      .for("update");
    if (!locked) throw new HttpError(404, "not_found");

    const [row] = await tx
      .select({ n: count() })
      .from(householdMembers)
      .where(eq(householdMembers.householdId, householdId));
    if (row!.n >= MAX_PARENTS) throw new HttpError(409, "household_full");

    await tx.insert(householdMembers).values({ householdId, userId });
    // Hata fırlarsa transaction geri alınır; yarım üyelik kalmaz.
  });
}
```

## Dikkat

- Commit'ten sonra doğrudan `send_mail()` çağırmak dual-write'tır. Süreç ikisinin arasında ölürse mail gitmez; sırayı tersine çevirmek de çözmez.
- Gerçek `UnitOfWork`, iç içe `transaction()` açılmasını engellemek için bir `ContextVar` kullanıyor. Bu, metodoloji §10'un reddettiği ambient/implicit bağımlılık sınıfına giriyor: görev sınırında (`create_task`) görünmez kalır. Bilinçli bir istisna olarak duruyor; yeni kod yazarken yukarıdaki gibi `ContextVar`'sız kur ve iç içe kullanımı çağıranın üstte birleştirmesiyle çöz.
- Kim neyi bilir: Repository tek bir aggregate'i okuyup yazmanın sorgu ayrıntısını bilir ve transaction sınırını bilmez; Service iş kuralını ve hangi işlemlerin bir arada başarılı olması gerektiğini bilir; Unit of Work sınırı çizer ve commit / rollback'i yönetir. Transaction'ı Repository içinde açmak, iki repository çağrısını tek birim yapmayı imkânsız kılar.
- Olay payload'u şemaya karşı doğrulanır; uyuşmazlık uyarı üretir, düşürmez (bu bir geçiş davranışı, kalıcı tasarım değil).
- Command ile fark: Command isteği nesne yapar; Outbox o nesnenin DB commit'iyle birlikte kaydedilmesini garanti eder ([Command](command.md)). Birden fazla bağımsız tüketici için Observer'a bakılır; kalıcılık gerekiyorsa Outbox üstüne kurulur ([Observer](observer.md)).
