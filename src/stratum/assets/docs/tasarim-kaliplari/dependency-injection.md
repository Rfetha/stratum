# Dependency Injection

**Grup:** doğruluk · **Kaynak:** Fowler (*Inversion of Control Containers and the Dependency Injection pattern*), Cosmic Python (composition root)

## Niyet

Bir nesne bağımlılıklarını kendisi yaratmaz ya da global'den çekmez; dışarıdan alır. Bağımlılıkların ömrü tek bir yerde (composition root ya da uygulama lifespan'i) sahiplenilir. "Tek örnek olsun" ihtiyacını Singleton yerine bu karşılar: örnek tektir, ama bir modül değişkeni olarak değil, açıkça geçirilen bir değer olarak.

## Tetik

- "Tek örnek olsun" isteği, modül seviyesi `_x = X()`, fonksiyon içinde `global`.
- Testte global bir değeri değiştirmek için setter ya da monkeypatch gerekiyor.
- Bir sınıf kurucusunda doğrudan `Client()` yaratıyor ve test sahtesi koyulamıyor.

## Use case

sohbet servisi sohbet servisi bir medya deposuna yazıyor; üretimde S3, testte bellek içi bir depo kullanılmalı. Depo modül seviyesinde yaratılırsa her test sırası öncekinin durumunu taşır. Depo uygulama açılırken bir kez yaratılıp istek başına `Depends` ile verilirse, test yalnız bu bağımlılığı değiştirir. bir mobil API servisinde aynı fikir daha uç noktada: bütün bağımlılıklar (`db`, saat, log, Firebase doğrulayıcı) tek bir nesnede toplanır, uygulama bu nesneyi alarak kurulur, test eksik olanı hata veren bir Proxy ile doldurur.

## Yapı

```mermaid
classDiagram
    class CompositionRoot {
        createDeps()
    }
    class Deps {
        db
        clock
        log
    }
    class App {
        createApp(deps)
    }
    class Route {
        uses deps
    }
    class TestDeps {
        overrides
    }
    CompositionRoot --> Deps : yaratır, ömrünü sahiplenir
    App --> Deps : alır
    App --> Route : geçirir
    TestDeps ..> Deps : aynı şekil, sahte değerler
```

## Kod örneği

Python: FastAPI'de bağımlılık, uygulama state'inden okunan bir `Depends` fonksiyonu olur; yaratım lifespan'dedir.

```python
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request


class MediaStore:
    async def put(self, key: str, data: bytes) -> None: ...


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.media_store = MediaStore()  # created once, owned here
    yield
    # teardown of anything created above goes here


def get_media_store(request: Request) -> MediaStore:
    store = request.app.state.media_store
    if store is None:
        raise HTTPException(status_code=503, detail="media_store_not_configured")
    return store


app = FastAPI(lifespan=lifespan)


@app.post("/media")
async def upload(store: MediaStore = Depends(get_media_store)) -> dict:
    await store.put("k", b"data")
    return {"ok": True}
```

TS: composition root bir `AppDeps` nesnesi üretir; uygulama onu parametre olarak alır, test üzerine yazar.

```ts
export interface AppDeps {
  db: Db;
  clock: { now(): Date };
  log: Logger;
}

export function createDeps(env: Env): { deps: AppDeps; close: () => Promise<void> } {
  const { db, close } = createDb(env.DATABASE_URL);
  return { deps: { db, clock: { now: () => new Date() }, log: consoleLogger }, close };
}

export function createApp(deps: AppDeps): Hono {
  const app = new Hono();
  app.route("/", householdRoutes(deps)); // route'lar deps'i kurucuyla alır, import etmez
  return app;
}

// Test: yalnız verilen sahte değerler çalışır; verilmeyen `db`'ye dokunmak patlar.
export function testDeps(overrides: Partial<AppDeps> = {}): AppDeps {
  const missing = new Proxy({}, { get() { throw new Error("db not provided in this test"); } }) as Db;
  return { db: missing, clock: { now: () => new Date(0) }, log: silentLogger, ...overrides };
}
```

## Dikkat

- Singleton'ın neden reddedildiği [Singleton](singleton.md) dosyasında; burada yalnız işaret var. Kısaca: global durum test sırasını yük taşıyıcı yapar.
- Composition root tek yerdir. Bağımlılıklar oraya kadar parametre olarak taşınır; ortada `ContextVar` ya da thread-local ile gizli taşıma yapılmaz (§10).
- Resource lifecycle (AsyncContextManager): bir kaynak ömrü boyunca açık kalıyorsa (kuyruk tüketicileri, havuz) kurulum ve LIFO kapanış tek bir `async with` içinde sahiplenilir. Lifespan sahipliği: ilgili modül (`AsyncExitStack` ile kaynakları açar, ters sırayla kapatır) ve alt kaynak olarak ilgili modül (tüketicileri başlatır, `yield`, kapanışta çalışanları boşaltır). Kaynağı lifespan dışında yaratan kod, kapanışı unutulmuş kod demektir.
- Her şeyi enjekte etme: saf fonksiyon ya da sabit için bağımlılık geçirmeye gerek yok. Enjeksiyon, test sahtesi koymak ya da ömrü yönetmek için var.
- Bağımlılık listesi uzuyorsa (dörtten fazla parametre) bu, sınıfın çok iş yaptığının işaretidir; `AppDeps` gibi bir nesneye toplamak semptomu gizler, sınıfı bölmeyi düşün.
