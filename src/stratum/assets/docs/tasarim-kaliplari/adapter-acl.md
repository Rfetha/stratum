# Adapter / Anti-Corruption Layer

**Grup:** doğruluk · **Kaynak:** GoF (Adapter) + Evans (Anti-Corruption Layer) + Cockburn (Hexagonal)

## Niyet

Bir dış sistemin arayüzünü, kendi sözleşmene çevir. Dışarının tipi, hata kodu ya da JSON şekli domain koduna ve route'lara sızmasın; dış taraf değişince yalnız çeviri katmanı değişsin. GoF Adapter tek bir arayüzü çevirir; DDD'nin ACL'i aynı fikri model düzeyinde söyler: dışarının kavramları içeri alınmaz, kendi dilimize çevrilir.

## Tetik

- SDK tipi, SDK hata kodu ya da üçüncü tarafın JSON alanı domain veya route koduna sızıyor.
- İş koduna `import firebase_admin`, `import shopify` gibi bir dış paket giriyor.
- Aynı iş için ikinci bir sağlayıcı geliyor ve her çağrı yeri değişecek.

## Use case

Bir dijital oyun mağazası lisans anahtarlarını Shopify webhook'larıyla üretiyor; yarın başka bir satış kanalı eklenecek. Webhook gövdesinin şekli kanala göre değişir, ama lisans akışı yalnız "sipariş oldu, gönderildi, iade edildi" olaylarını bilmeli. Her kanal, imzayı doğrulayan ve gövdeyi nötr bir `OrderEvent`'e çeviren küçük bir adapter olur; lisans kodu kanalın adını bile bilmez. API katmanında aynı iş: Firebase'in hata kodları, API'nin kendi iki hata sınıfına çevrilir.

## Yapı

```mermaid
classDiagram
    class Client
    class Port {
        <<Protocol>>
        verify()
        parse()
    }
    class Adapter {
        verify()
        parse()
    }
    class ForeignSystem {
        specificRequest()
    }
    Client --> Port : yalnız bunu görür
    Adapter ..|> Port
    Adapter --> ForeignSystem : çevirir
```

## Kod örneği

Python: port bir `Protocol`, adapter kalıtmadan uyar, çıktı nötr frozen dataclass.

```python
import json
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OrderEvent:
    order_ref: str
    kind: str  # "paid" | "shipped" | "refunded"


class SalesChannel(Protocol):
    store: str

    def parse(self, raw_body: bytes, *, topic: str) -> OrderEvent | None:
        """Neutral event, or None for a topic this channel ignores."""
        ...


_TOPIC_KINDS = {"orders/paid": "paid", "orders/fulfilled": "shipped"}


class ShopAdapter:
    store = "shop"

    def parse(self, raw_body: bytes, *, topic: str) -> OrderEvent | None:
        kind = _TOPIC_KINDS.get(topic)
        if kind is None:
            return None
        body = json.loads(raw_body)
        return OrderEvent(order_ref=str(body["id"]), kind=kind)
```

TS: SDK hatasını kendi hata tiplerine çeviren fonksiyon; tüketici yalnız bu tipleri bilir.

```ts
export type VerifyToken = (token: string) => Promise<{ uid: string }>;

export class InvalidTokenError extends Error {} // → 401
export class AuthUnavailableError extends Error {} // → 503

const INFRA_CODES = new Set(["auth/internal-error", "app/network-error"]);

// SDK'nın hata şeklini bilen tek yer burası.
export function mapSdkError(err: unknown): Error {
  const code = (err as { code?: unknown } | null)?.code;
  if (typeof code === "string" && INFRA_CODES.has(code)) {
    return new AuthUnavailableError("auth_unavailable", { cause: err });
  }
  if (typeof code === "string" && code.startsWith("auth/")) {
    return new InvalidTokenError("invalid_token", { cause: err });
  }
  return err instanceof Error ? err : new Error(String(err));
}
```

## Dikkat

- Adapter yalnız çevirir; iş kuralı taşımaz. Kural çeviri katmanına girerse sağlayıcı değişince kural da taşınır.
- Adapter arayüzü değiştirir; Decorator aynı bırakır, Facade sadeleştirir ([Decorator](decorator.md), [Facade](facade.md)). Karıştırma belirtisi: "adapter" dediğin sınıfa yeni davranış ekliyorsan, o Decorator'dır.
- Port'u kendi ihtiyacına göre dar tut; sağlayıcının tüm yeteneğini yansıtma. Dar port, ikinci sağlayıcıyı ucuza ekletir.
- Hexagonal bakışla (Cockburn) iki yön var. Driving (birincil) taraf uygulamayı çağırır: HTTP route'u, CLI, kuyruk tüketicisi. Driven (ikincil) taraf uygulamanın çağırdığı şeydir: veritabanı, LLM, e-posta. Port'lar uygulamanın sahip olduğu sözleşmedir; adapter'lar dışarıda kalır ve yönü içe doğrudur. Yukarıdaki iki örnek driven taraftadır.
- Bozuk girdi çökme değil ret olmalı: adapter, imzası geçersiz ya da gövdesi okunamayan teslimatı `False` / `None` ile döndürür, exception ile 500'e düşürmez (üçüncü taraf 500'ü günlerce yeniden dener).
