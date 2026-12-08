import html
import json
import os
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
    # MET Norway: previsão de temperatura com atribuição.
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
    return title, source, item.get("link", "")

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

def gerar_story(weather, usd, btc, headline, source):
    # Um Story por horário, com formatos e assuntos variados.
    h = NOW.hour
    if h == 12:
        return
    educational = [
        ("SEGURO PRESTAMISTA", "Confira se o seu contrato de crédito inclui seguro prestamista e quais são as condições de cobertura."),
        ("CAPITAL DE GIRO", "Antes de contratar crédito para a empresa, compare o custo efetivo total e o prazo de pagamento."),
        ("ORGANIZAÇÃO FINANCEIRA", "Separe as despesas pessoais das despesas da empresa. Isso facilita o controle do caixa."),
        ("ATENÇÃO AOS CONTRATOS", "Guarde o contrato, os comprovantes e a proposta de seguro. Eles ajudam na conferência das condições contratadas."),
        ("SEGURO E CRÉDITO", "Verifique se o seguro foi contratado de forma consciente e se as coberturas atendem à sua necessidade."),
        ("FLUXO DE CAIXA", "Registre entradas, saídas e compromissos futuros para planejar o capital de giro."),
        ("CANCELAMENTO DE SEGURO", "Consulte as condições contratuais e a seguradora sobre cancelamento e eventual restituição de prêmio."),
        ("PROTEJA SEUS DADOS", "Nunca envie senhas bancárias ou códigos de autenticação para terceiros."),
        ("CRÉDITO EMPRESARIAL", "Compare as propostas de financiamento pelo custo total, e não somente pelo valor da parcela."),
        ("DOCUMENTOS DA EMPRESA", "Mantenha contratos e comprovantes organizados para facilitar a revisão de despesas."),
        ("CONSUMIDOR INFORMADO", "Peça esclarecimentos por canais oficiais e guarde o protocolo de atendimento."),
        ("PLANEJAMENTO", "Reserve parte do caixa para despesas imprevistas e acompanhe os vencimentos."),
        ("ANÁLISE DE SEGURO", "Uma análise individual do contrato pode esclarecer a existência de seguro e as condições de eventual devolução."),
        ("VENCIMENTOS", "Anote as datas de pagamento e revise os compromissos antes de assumir novas parcelas."),
        ("DECISÕES FINANCEIRAS", "Leia as condições e tire dúvidas antes de assinar uma proposta de crédito."),
        ("DESPESAS RECORRENTES", "Revise periodicamente tarifas, serviços e seguros contratados pela empresa."),
        ("SEGURANÇA DIGITAL", "Confirme o endereço e o canal oficial da instituição antes de compartilhar documentos."),
        ("RESERVA DA EMPRESA", "Planeje uma reserva compatível com as despesas e a realidade do seu negócio."),
        ("DIREITOS E CONTRATOS", "A possibilidade de restituição depende das condições do contrato e da análise de cada caso."),
        ("TRANSPARÊNCIA", "Solicite informações claras sobre preços, prazos e coberturas antes de contratar um serviço."),
    ]
    slots = [8,10,11,13,14,15,17,18,20,21]
    if h == 7:
        title, body, attribution = "CLIMA EM PORTO ALEGRE", weather[0], weather[1]
    elif h == 9:
        title, body, attribution = "DÓLAR EM REAIS", usd[0], usd[1]
    elif h in (16,22):
        title, body, attribution = "BITCOIN EM REAIS", btc[0], btc[1]
    elif h == 19:
        title, body, attribution = "DESTAQUE DA ECONOMIA", headline, source
    elif h in slots:
        title, body = educational[(slots.index(h) + NOW.date().toordinal()*7) % len(educational)]
        attribution = "Conteúdo educativo • DF Soluções Financeiras"
    else:
        return
    ready = body != "Indisponível" and "Falha na consulta" not in attribution
    im = Image.new("RGB", (1080,1920), "#101010")
    d = ImageDraw.Draw(im)
    d.rectangle((36,180,1044,1740), outline=GOLD, width=4)
    center(d, 260, "DF", 112, GOLD, True)
    center(d, 392, "SOLUÇÕES FINANCEIRAS", 38, GOLD, True)
    center(d, 470, NOW.strftime("%d/%m/%Y | %H:%M") + " - Brasília", 28, GRAY)
    d.rounded_rectangle((85,580,995,1390), radius=36, fill="#202020", outline=GOLD, width=3)
    for i, line in enumerate(wrap(d,title,font(44,True),820,2)):
        center(d, 660+i*58, line, 44, GOLD, True)
    fs = 78 if len(body) < 24 else 46
    lines = wrap(d,body,font(fs,True),800,7)
    start = 960 - len(lines)*(fs+12)//2
    for i,line in enumerate(lines):
        center(d,start+i*(fs+12),line,fs,WHITE,True)
    for i,line in enumerate(wrap(d,attribution,font(25),820,3)):
        center(d,1240+i*34,line,25,GRAY)
    center(d,1490,"Sua parceira em todas as horas",32,GOLD,True)
    center(d,1560,"www.dfsolucoesfinanceiras.com.br",28,WHITE)
    OUT.mkdir(exist_ok=True)
    im.save(OUT / "story-atual.jpg",quality=94,optimize=True)
    (OUT / "story.json").write_text(json.dumps({
        "edicao":NOW.strftime("%Y-%m-%d %H"),"gerado_em":NOW.isoformat(),
        "titulo":title,"texto":body,"fonte":attribution,"pronto":ready
    },ensure_ascii=False),encoding="utf-8")

def gerar_reflexao():
    """Gera uma arte diária independente das APIs financeiras."""
    OUT.mkdir(exist_ok=True)
    phrases = [
        "Quando escolhemos cuidar uns dos outros, damos um novo sentido à vida.",
        "A bondade que oferecemos hoje pode transformar o amanhã de alguém.",
        "A paz começa quando escolhemos ouvir com respeito.",
        "A verdadeira grandeza está em estender a mão a quem precisa.",
        "Que a esperança nos inspire a fazer o bem todos os dias.",
        "O respeito às diferenças torna o mundo mais humano.",
        "Pequenos gestos de solidariedade podem iluminar grandes caminhos.",
        "Valorize a vida e faça da gentileza uma escolha diária.",
        "A fraternidade floresce quando ninguém precisa caminhar sozinho.",
        "Que nossas palavras tragam acolhimento e nossas atitudes tragam paz.",
        "Mesmo em dias difíceis, podemos ser uma presença de esperança.",
        "Ajudar o próximo é reconhecer o valor de cada vida.",
        "Cultive a gratidão, compartilhe a esperança e escolha a paz.",
        "Um gesto de carinho pode ser o melhor presente do dia.",
        "Que o bem que fazemos seja maior do que nossas diferenças.",
        "Cuidar de alguém também é uma forma de construir um futuro melhor.",
        "A empatia transforma encontros em oportunidades de fazer o bem.",
        "Uma comunidade se fortalece quando cada pessoa importa.",
        "A vida ganha sentido quando compartilhamos o que temos de melhor.",
        "Seja uma voz de respeito e uma presença de serenidade.",
        "A esperança se renova em cada gesto de generosidade.",
        "O mundo precisa de mais mãos estendidas e menos julgamentos.",
        "A paz se constrói com paciência, respeito e compreensão.",
        "Que ninguém deixe de acreditar no valor de sua própria vida.",
        "O amor ao próximo começa nas pequenas escolhas de cada dia.",
        "A solidariedade faz nascer possibilidades onde havia dificuldades.",
        "Celebre a vida e acolha quem precisa de companhia.",
        "A verdadeira riqueza também está na bondade que compartilhamos.",
        "Escutar com atenção é uma maneira de oferecer cuidado.",
        "Que a gentileza seja o caminho e a fraternidade seja o destino.",
        "Quando caminhamos juntos, a esperança encontra novos caminhos.",
    ]
    start = datetime(2026, 12, 8, tzinfo=TZ).date()
    phrase = phrases[(NOW.date() - start).days % len(phrases)]
    caption = (f"Reflexão DF | {NOW:%d/%m/%Y}\\n\\n{phrase}\\n\\n"
               "Que possamos cultivar a bondade, a fraternidade e a paz. "
               "#Solidariedade #Fraternidade #Paz #AmorAoPróximo").replace("\\n", "\n")
    im = Image.new("RGB", (1080,1350), "#F5EFE3")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((45,45,1035,1305), radius=35, outline="#B58C52", width=4)
    center(d, 150, "REFLEXÃO DO DIA", 38, "#94764B", True)
    center(d, 220, NOW.strftime("%d/%m/%Y"), 27, "#94764B")
    lines = wrap(d, phrase, font(57,True), 830, 7)
    y = 660 - len(lines)*72//2
    for i, line in enumerate(lines):
        center(d, y+i*72, line, 57, "#354A39", True)
    d.line((250,1080,830,1080), fill="#D6C39D", width=3)
    center(d, 1135, "DF SOLUÇÕES FINANCEIRAS", 33, "#94764B", True)
    im.save(OUT / "reflexao-atual.jpg", quality=94, optimize=True)
    (OUT / "reflexao.json").write_text(json.dumps({
        "edicao": NOW.date().isoformat(), "legenda": caption, "pronto": True
    }, ensure_ascii=False), encoding="utf-8")


def main():
    gerar_reflexao()
    weather = safe(clima, "Clima")
    usd = safe(dolar, "Frankfurter")
    btc = safe(bitcoin, "Mercado Bitcoin")
    try:
        headline, source, link = noticia()
    except Exception as e:
        print(f"Agência Brasil: {type(e).__name__}")
        headline, source, link = "Indisponível", "Agência Brasil | Falha na consulta", ""
    gerar_story(weather, usd, btc, headline, source)
    if NOW.hour not in (8,12,18,22) and os.getenv("GITHUB_EVENT_NAME") == "schedule":
        return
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
    image.save(OUT / "boletim-atual.jpg", quality=95, optimize=True)
    (OUT / "legenda.txt").write_text(
        f"Boletim DF | {NOW:%d/%m/%Y %H:%M} (Brasília)\n\n"
        f"Porto Alegre: {weather[0]} ({weather[1]})\n"
        f"Dólar: {usd[0]} ({usd[1]})\n"
        f"Bitcoin: {btc[0]} ({btc[1]})\n"
        f"Notícia: {headline}\n{source}\n{link}\n\n"
        "Cotações indicativas, sujeitas a alterações.\n"
        "DF Soluções Financeiras | Sua parceira em todas as horas.\n"
        "www.dfsolucoesfinanceiras.com.br\n", encoding="utf-8")
    print("Imagem e legenda geradas em imagens/")

if __name__ == "__main__":
    main()
