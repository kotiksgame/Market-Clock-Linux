# Биржевые часы

Суточный циферблат UTC: сессии мировых бирж, часы городов и список площадок. Открытые биржи подсвечены ярче. Светло-зелёный сектор появляется только в первые и последние 45 минут каждой основной сессии.

Интерфейс переключается между русским и английским.

English description: [README.md](README.md)

![Биржевые часы на русском](screenshot-ru.png)

Версия 1.2.0.

## Скачать

Последний релиз: [github.com/kotiksgame/Market-Clock-Linux/releases/latest](https://github.com/kotiksgame/Market-Clock-Linux/releases/latest)


- Linux x86_64: `MarketClock-1.2.0-linux-x86_64.AppImage`
- Windows x64: `MarketClock-1.2.0-windows-x64.zip`
- macOS Apple Silicon: `MarketClock-1.2.0-macos-arm64.zip`
- macOS Intel: `MarketClock-1.2.0-macos-x86_64.zip`

Linux: `chmod +x MarketClock-1.2.0-linux-x86_64.AppImage` и запустить файл.

Windows: распаковать архив и открыть `MarketClock.exe`.

macOS: распаковать архив и открыть `MarketClock.app`. Сборка без подписи Apple, поэтому первый запуск — правый клик по программе и «Открыть».

## Запуск из исходников

Нужны Python 3.11+, GTK 3 и PyGObject.

```bash
python3 market_clock.py
python3 market_clock.py --lang ru
python3 market_clock.py --check
```

На Windows дополнительно нужен пакет `tzdata`.

Праздники бирж и редкие сессии выходного дня Мосбиржи не учитываются. Летнее время и обычные выходные учитываются.

Шрифты DejaVu Sans поставляются вместе с программой, лицензия — `fonts/LICENSE`.
