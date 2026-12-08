"""Gera boletim informativo da DF; não publica no Instagram."""
import os
import json
import logging
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from PIL import Image, ImageDraw, ImageFont

logging.basicConfig(level=logging.INFO)
TZ = ZoneInfo("America/Sao_Paulo")
NOW = datetime.now(TZ)
UA = "DF-Boletim/1.0 (https://www.dfsolucoesfinanceiras.com.br)"
OUT = Path("boletins")
OUT.mkdir(exist_ok=True)

def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": UA}), timeout=20) as response:
        return response.read()

def data(url):
    return json.loads(fetch(url))

def safe(fn, fallback):
    try:
        return fn()
    except Exception as exc:
        logging.warning("%s: %s", fn.__name__, type(exc).__name__)
        return fallback

def weather():
    key = os.getenv("OPEN_METEO_API_KEY")
    if key:
        from urllib.parse import urlencode
        q = urlencode({"latitude": -30.03, "longitude": -51.23,
                       "current": "temperature_2m", "timezone": "America/Sao_Paulo",
                       "apikey": key})
        x = data("https://customer-api.open-meteo.com/v1/forecast?" + q)
        return x["current"]["temperature_2m"], "Open-Meteo"
    x = data("https://api.met.no/weatherapi/locationforecast/2.0/compact?lat=-30.03&lon=-51.23")
    return x["properties"]["timeseries"][0]["data"]["instant"]["details"]["air_temperature"], "MET Norway (CC BY 4.0)"

def brl(v):
    return "R$ " + f"{float(v):,.2f}".translate(str.maketrans(",.", ".,"))

def dollar():
    x = data("https://api.frankfurter.dev/v2/rate/usd/brl")
    return brl(x["rate"]), "Referência " + x["date"] + " | Frankfurter"

def bitcoin():
    x = data("https://api.coinbase.com/v2/prices/BTC-BRL/spot")
    return brl(x["data"]["amount"]), "Preço indicativo | Coinbase"

def news():
    url = "https://www.gov.br/fazenda/pt-br/assuntos/noticias/RSS"
    root = ET.fromstring(fetch(url))
    item = root.find(".//item")
    if item is None:
        raise ValueError("RSS sem notícias")
    title = " ".join((item.findtext("title") or "").split())
    link = (item.findtext("link") or "").strip()
    if not title or not link.startswith("https://www.gov.br/"):
        raise ValueError("Notícia incompleta")
    return title, link, item.findtext("pubDate") or ""

def font(size, bold=False):
    file = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/" + file, size)

temp, weather_src = safe(weather, (None, "Fonte indisponível"))
usd, usd_src = safe(dollar, ("Indisponível", "Frankfurter"))
btc, btc_src = safe(bitcoin, ("Indisponível", "Coinbase"))
headline, link, pubdate = safe(news, ("Notícia indisponível nesta edição", "", ""))
img = Image.new("RGB", (1080, 1350), "#101010")
d = ImageDraw.Draw(img)
gold, white, muted = "#D9B765", "#F8F6EF", "#C5C3BC"

def text(x, y, value, size, color=white, bold=False):
    d.text((x, y), value, font=font(size, bold), fill=color)

def wrap(value, size, width, max_lines=4):
    f = font(size, True)
    lines, line = [], ""
    for word in value.split():
        trial = (line + " " + word).strip()
        if d.textlength(trial, font=f) > width and line:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while d.textlength(lines[-1] + "…", font=f) > width:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "…"
    return lines

d.rectangle((28, 28, 1052, 1322), outline=gold, width=3)
text(68, 67, "DF SOLUÇÕES FINANCEIRAS", 38, gold, True)
text(68, 137, "BOLETIM ECONÔMICO", 51, white, True)
text(68, 208, NOW.strftime("%d/%m/%Y  •  %H:%M (Brasília)"), 29, muted)
for y, label, value, source in [
    (282, "PORTO ALEGRE | TEMPERATURA ESTIMADA", "Indisponível" if temp is None else f"{temp:.1f}".replace(".", ",") + " °C", weather_src),
    (490, "DÓLAR / REAL", usd, usd_src),
    (698, "BITCOIN / REAL", btc, btc_src),
]:
    d.rounded_rectangle((62, y, 1018, y+184), radius=22, fill="#1D1D1D", outline="#55472C", width=2)
    text(87, y+18, label, 26, gold, True)
    text(87, y+57, value, 51, white, True)
    text(87, y+133, source, 23, muted)
text(68, 917, "NOTÍCIA | MINISTÉRIO DA FAZENDA", 28, gold, True)
for i, line in enumerate(wrap(headline, 33, 940)):
    text(68, 965+i*43, line, 33, white, True)
text(68, 1172, "Informativo • valores indicativos, sujeitos a alterações.", 24, muted)
text(68, 1227, "www.dfsolucoesfinanceiras.com.br", 32, gold, True)
stamp = NOW.strftime("%Y-%m-%d_%H-%M")
path = OUT / (stamp + ".jpg")
img.save(path, quality=94)
(OUT / (stamp + ".txt")).write_text(
    f"Boletim DF | {NOW:%d/%m/%Y %H:%M}\n"
    f"Clima: {temp if temp is not None else 'indisponível'} | {weather_src}\n"
    f"Dólar: {usd} | {usd_src}\nBitcoin: {btc} | {btc_src}\n"
    f"Notícia: {headline}\nData da notícia: {pubdate}\nFonte: {link}\n"
    "Material para revisão antes de publicar.\n", encoding="utf-8")
print(path)
