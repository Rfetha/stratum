# Template Method

**Grup:** davranışsal · **Kaynak:** GoF

## Niyet

Algoritmanın iskeleti (adım sırası) üst katmanda sabitlenir; bazı adımlar alt sınıflara ya da enjekte edilen parçalara bırakılır. Hollywood ilkesi: "bizi çağırma, biz seni çağırırız".

## Tetik

- Aynı adım sırası iki dosyada kopyalanmış, yalnız birkaç adım farklı.
- Sıra bozulursa hata çıkıyor (önce doğrula, sonra çağır, sonra logla) ve bunu her yeni tür ayrı ayrı doğru kurmak zorunda.

## Use case

Bir LLM servisinde farklı LLM sağlayıcılarına yapılan her çağrı aynı sırayı izler: isteği sağlayıcı biçimine çevir, çağır (yeniden denemeyle), kullanımı normalleştir, maliyeti yaz, yanıtı ayrıştır. Sağlayıcıya özgü olan yalnız çeviri, çağrı ve ayrıştırmadır; sıra tek yerde durur.

## Yapı

```mermaid
classDiagram
    class BaseAdapter {
        call(req) Response
        _to_wire(req)*
        _invoke(wire)*
        _parse(raw)*
    }
    class GeminiAdapter
    class OpenAIAdapter
    GeminiAdapter --|> BaseAdapter
    OpenAIAdapter --|> BaseAdapter
```

## Kod örneği

İskelet `call`'da; alt sınıf yalnız soyut adımları doldurur ve `call`'ı ezmez.

```python
from abc import ABC, abstractmethod
from typing import Any


class BaseAdapter(ABC):
    async def call(self, req: str) -> str:  # template: subclasses must not override
        wire = self._to_wire(req)
        raw = await self._invoke(wire)
        return self._parse(raw)

    @abstractmethod
    def _to_wire(self, req: str) -> Any: ...

    @abstractmethod
    async def _invoke(self, wire: Any) -> Any: ...

    @abstractmethod
    def _parse(self, raw: Any) -> str: ...
```

## Dikkat

- Önce dil özelliği yeter mi (Norvig): adımları parametre olarak (fonksiyon) geçmek çoğu zaman alt sınıftan basittir ve çalışma anında değiştirilebilir; `execute_tool` bu yüzden fonksiyon.
- Strategy / State / Template Method ayrımı ve karar ağacı README'deki [tabloda](README.md): Template Method kalıtımla derleme zamanında sabitlenir, adımlar enjekte edilebiliyorsa [Strategy](strategy.md) tercih edilir.
- Kalıtım kullanıyorsan Liskov: alt sınıf iskeleti (`call`) ezmemeli; hook'lar boş varsayılan taşıyabilir ama zorunlu adımlar soyut kalmalı.
- Hook sayısı büyüyorsa (yalnız bir tür için yarım düzine ezilen yöntem) iskelet çok şey bilir; adımları bileşene ayır.
