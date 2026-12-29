# Market Clock

24-hour UTC dial of world exchange sessions, city clocks, and a live list of who is open. Open exchanges are brighter. A light-green sector appears only during the first and last 45 minutes of each main session.

The interface switches between English and Russian.

Русское описание: [README.ru.md](README.ru.md)

![Market Clock in English](screenshot-en.png)

Version 1.2.0.

## Download

Latest release: [github.com/kotiksgame/Market-Clock-Linux/releases/latest](https://github.com/kotiksgame/Market-Clock-Linux/releases/latest)


- Linux x86_64: `MarketClock-1.2.0-linux-x86_64.AppImage`
- Windows x64: `MarketClock-1.2.0-windows-x64.zip`
- macOS Apple Silicon: `MarketClock-1.2.0-macos-arm64.zip`
- macOS Intel: `MarketClock-1.2.0-macos-x86_64.zip`

Linux: `chmod +x MarketClock-1.2.0-linux-x86_64.AppImage` and run the file.

Windows: unpack the archive and open `MarketClock.exe`.

macOS: unpack the archive and open `MarketClock.app`. The build is not signed by Apple, so the first launch is right-click the app and choose Open.

## Run from source

Python 3.11+, GTK 3, and PyGObject.

```bash
python3 market_clock.py
python3 market_clock.py --lang en
python3 market_clock.py --check
```

On Windows also install `tzdata`.

Exchange holidays and rare Moscow Exchange weekend sessions are not included. Daylight saving and ordinary weekends are included.

DejaVu Sans fonts ship with the program. The font license is `fonts/LICENSE`.
