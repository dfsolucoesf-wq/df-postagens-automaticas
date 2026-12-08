import os
import html
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import requests
import feedparser
from PIL import Image, ImageDraw, ImageFont

TZ = ZoneInfo("America/Sao_Paulo")
NOW = datetime.now(TZ)
UA = "DF-Boletim/1.0 (https://www.dfsolucoesfinanceiras.com.br)"
GOLD, WHITE, GRAY = "#D4AF37", "#FFFFFF", "#CCCCCC"
OUT = Path("imagens")
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA})

def get(url, params=None, raw=False):
    r = SESSION.get(url, params=params, timeout=25)
    r.raise_for_status()
    return r.content if raw else r.json()

def reais(value):
    return "R$ " + f"{float(value):,.2f}".translate(str.maketrans(",.", ".,"))

def clima():
    # Open-Meteo commercial endpoint when licensed key is configured.
    key = os.getenv("OPEN_METEO_API_KEY")
    if key:
        try:
            d = get("https://customer-api.open-meteo.com/v1/forecast", {
                "latitude": -30.0346, "longitude": -51.2177,
                "current": "temperature_2m", "timezone": "America/Sao_Paulo",
                "apikey": key
            })["current"]
            return f"{d['temperature_2m']:.0f} °C", "Estimativa | Open-Meteo (CC BY 4.0)"
        except Exception:
            print("Open-Meteo indisponível; usando fonte alternativa.")
    # Free alternative licensed for commercial use, with attribution.
    d = get("https://api.met.no/weatherapi/locationforecast/2.0/compact",
            {"lat": -30.0346, "lon": -51.2177})
    t = d["properties"]["timeseries"][0]
    hour = datetime.fromisoformat(t["time"].replace("Z", "+00:00")).astimezone(TZ)
    temp = t["data"]["instant"]["details"]["air_temperature"]
    return f"{temp:.0f} °C", f"Previsão {hour:%H:%M} | MET Norway (CC BY 4.0)"

def dolar():
    d = get("https://api.frankfurter.dev/v2/rate/usd/brl")
    date = datetime.strptime(d["date"], "%Y-%m-%d")
    return reais(d["rate"]), f"Referência {date:%d/%m/%Y} | Frankfurter"

def bitcoin():
    d = get("https://api.mercadobitcoin.net/api/v4/tickers",
            {"symbols": "BTC-BRL"})[0]
    return reais(d["last"]), "Último preço consultado | Mercado Bitcoin"

def noticia():
    feed = feedparser.parse(get(
        "https://agenciabrasil.ebc.com.br/rss/economia/feed.xml", raw=True))
    item = feed.entries[0]
    title = " ".join(html.unescape(item.title).split())
    date = item.get("published_parsed")
    source = "Agência Brasil" + (f" | {date.tm_mday:02d}/{date.tm_mon:02d}/{date.tm_year}" if date else "")
    print("Notícia:", item.get("link", ""))
    return title, source

def safe(func, source):
    try:
        return func()
    except Exception as e:
        # Do not log URLs or secrets.
        print(f"{source}: {type(e).__name__}")
        return "Indisponível", source + " | Falha na consulta"

def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/" + name, size)

def center(draw, y, text, size, color=WHITE, bold=False):
    draw.text((540, y), text, font=font(size, bold), fill=color, anchor="mt")

def wrap(draw, text, f, width, max_lines):
    lines, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if draw.textlength(candidate, font=f) <= width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while draw.textlength(lines[-1] + "…", font=f) > width:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "…"
    return lines

def card(draw, y, label, data):
    value, subtitle = data
    draw.rounded_rectangle((60, y, 1020, y+180), radius=24,
                           fill="#202020", outline=GOLD, width=2)
    draw.text((90,y+18), label, font=font(29,True), fill=GOLD)
    draw.text((90,y+57), value, font=font(49,True), fill=WHITE)
    draw.text((90,y+130), subtitle, font=font(22), fill=GRAY)

def main():
    weather = safe(clima, "Clima")
    usd = safe(dolar, "Frankfurter")
    btc = safe(bitcoin, "Mercado Bitcoin")
    headline, source = safe(noticia, "Agência Brasil")
    if all(x[0] == "Indisponível" for x in (weather,usd,btc)) and headline == "Indisponível":
        raise RuntimeError("Todas as fontes falharam; imagem anterior preservada.")
    image = Image.new("RGB", (1080,1350), "#101010")
    draw = ImageDraw.Draw(image)
    draw.rectangle((15,15,1065,1335), outline=GOLD, width=3)
    center(draw, 45, "DF", 83, GOLD, True)
    center(draw, 142, "SOLUÇÕES FINANCEIRAS", 32, GOLD, True)
    center(draw, 202, "BOLETIM INFORMATIVO", 39, WHITE, True)
    center(draw, 258, NOW.strftime("%d/%m/%Y | %H:%M") + " - Brasília", 25, GRAY)
    card(draw, 310, "CLIMA | PORTO ALEGRE", weather)
    card(draw, 510, "DÓLAR | USD", usd)
    card(draw, 710, "BITCOIN | BTC", btc)
    draw.rounded_rectangle((60,910,1020,1195), radius=24,
                           fill="#202020", outline=GOLD, width=2)
    draw.text((90,932), "DESTAQUE DA ECONOMIA", font=font(29,True), fill=GOLD)
    f = font(33,True)
    for i, line in enumerate(wrap(draw, headline, f, 890, 4)):
        draw.text((90,985+i*40), line, font=f, fill=WHITE)
    draw.text((90,1160), source, font=font(20), fill=GRAY)
    center(draw, 1220, "Sua parceira em todas as horas", 29, GOLD, True)
    center(draw, 1270, "www.dfsolucoesfinanceiras.com.br", 26)
    OUT.mkdir(exist_ok=True)
    image.save(OUT / "boletim-atual.png")
    print("Imagem gerada: imagens/boletim-atual.png")

if __name__ == "__main__":
    main()
