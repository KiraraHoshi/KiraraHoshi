#!/usr/bin/env python3
"""Gera as estatísticas do perfil no visual "Gravura", nos temas claro e escuro.

Saída: assets/stats.svg (tema claro) e assets/stats-escuro.svg (tema escuro).

Uso:
  GITHUB_TOKEN=... python scripts/stats.py KiraraHoshi   (dados reais)
  python scripts/stats.py --demo                          (dados de exemplo)

Só usa a biblioteca padrão do Python. As fontes (licença OFL) ficam em
scripts/fontes/ e vão embutidas no SVG, para aparecerem iguais em qualquer lugar.
"""
import base64, json, math, os, random, sys, urllib.request
from datetime import datetime, timedelta, timezone

FUSO = timezone(timedelta(hours=-3))  # São Paulo
PASTA = os.path.dirname(os.path.abspath(__file__))

# Paletas: papel, tinta, grafite (texto secundário), retícula (dias vazios), amarelo
TEMAS = {
    "claro": dict(papel="#DAD8D0", tinta="#1C1E26", grafite="#55585F", reti="#A3A39C",
                  amar="#E9EF4A", grao=".09", grao_cor=".11 .12 .15"),
    "escuro": dict(papel="#17181E", tinta="#D9D7CE", grafite="#9A9CA0", reti="#43454C",
                   amar="#E9EF4A", grao=".07", grao_cor=".85 .84 .80"),
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    id
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date } }
      }
    }
    repositories(first: 50, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        languages(first: 10) { edges { size node { name } } }
        defaultBranchRef { target { ... on Commit {
          history(first: 100) { nodes { authoredDate author { user { login } } } }
        } } }
      }
    }
  }
}
"""


def buscar(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        dados = json.load(r)
    if "errors" in dados:
        sys.exit(f"Erro da API: {dados['errors']}")
    u = dados["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    semanas = [[d["contributionCount"] for d in w["contributionDays"]] for w in cal["weeks"]]
    dias = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    langs, horas = {}, [0] * 24
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
        ref = repo.get("defaultBranchRef")
        if not ref:
            continue
        for c in ref["target"]["history"]["nodes"]:
            autor = (c.get("author") or {}).get("user") or {}
            if autor.get("login", "").lower() != login.lower():
                continue
            t = datetime.fromisoformat(c["authoredDate"].replace("Z", "+00:00")).astimezone(FUSO)
            horas[t.hour] += 1
    return semanas, dias, cal["totalContributions"], langs, horas


def demo():
    random.seed(7)
    semanas, dias = [], []
    inicio = datetime(2025, 12, 7)
    for w in range(53):
        sem = []
        for d in range(7):
            fase = 0.3 if w < 30 else 1.0
            v = 0 if random.random() < 0.35 / fase else int(random.expovariate(0.25) * fase)
            sem.append(v)
            dias.append(((inicio + timedelta(days=w * 7 + d)).date().isoformat(), v))
        semanas.append(sem)
    langs = {"JavaScript": 61000, "HTML": 42000, "CSS": 18000, "Python": 9000}
    horas = [3, 2, 1, 0, 0, 0, 0, 1, 2, 4, 6, 8, 9, 7, 8, 10, 12, 14, 16, 18, 21, 17, 11, 6]
    return semanas, dias, 703, langs, horas


def sequencia(dias):
    hoje = datetime.now(FUSO).date().isoformat()
    vals = [c for d, c in dias if d <= hoje]
    if vals and vals[-1] == 0:
        vals = vals[:-1]  # hoje ainda pode ter commit
    n = 0
    for c in reversed(vals):
        if c == 0:
            break
        n += 1
    return n


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fonte(arquivo):
    with open(os.path.join(PASTA, "fontes", arquivo), "rb") as f:
        return base64.b64encode(f.read()).decode()


def filtros(t):
    return ('<filter id="aspero" x="-5%" y="-5%" width="110%" height="110%">'
            '<feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="4"/>'
            '<feDisplacementMap in="SourceGraphic" scale="1.6"/></filter>'
            '<filter id="grao"><feTurbulence type="fractalNoise" baseFrequency=".75" numOctaves="3" seed="9"/>'
            f'<feColorMatrix values="0 0 0 0 {t["grao_cor"].split()[0]}  0 0 0 0 {t["grao_cor"].split()[1]}  '
            f'0 0 0 0 {t["grao_cor"].split()[2]}  0 0 0 {t["grao"]} 0"/></filter>')


def gerar(semanas, dias, total, langs, horas, tema="claro"):
    t = TEMAS[tema]
    W, H = 1200, 380
    seq = sequencia(dias)
    maximo = max((max(w) for w in semanas if w), default=0) or 1

    # Calendário em retícula: um ponto por dia, área proporcional aos commits.
    # Os pontos são "carimbados" semana a semana ao abrir (uma vez só).
    cel = []
    ox, oy, passo = 40, 112, 10.4
    for w, sem in enumerate(semanas):
        atraso = f"{w * 0.025:.3f}s"
        for d, c in enumerate(sem):
            cx, cy = ox + w * passo, oy + d * passo
            if c == 0:
                cel.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="1.2" fill="{t["reti"]}"/>')
            else:
                r = 1.4 + 3.6 * math.sqrt(c / maximo)
                cor = t["amar"] if c == maximo else t["tinta"]
                cel.append(f'<circle class="carimbo" style="animation-delay:{atraso}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.2f}" fill="{cor}"/>')

    # Linguagens: tracejado como fio de gravura
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:4]
    tot = sum(langs.values()) or 1
    ling = []
    for i, (n, v) in enumerate(top):
        y = 260 + i * 26
        pct = 100 * v / tot
        fim = 140 + 3.2 * pct
        ling.append(f'<text x="40" y="{y}" class="sans" font-size="14" fill="{t["tinta"]}">{esc(n)}</text>'
                    f'<line x1="140" y1="{y - 5}" x2="{fim:.0f}" y2="{y - 5}" stroke="{t["tinta"]}" stroke-width="7" stroke-dasharray="1.5 2.5"/>'
                    f'<text x="{fim + 8:.0f}" y="{y}" class="sans" font-size="13" fill="{t["grafite"]}">{pct:.0f}%</text>')

    # Horários: colunas de pontos empilhados, que sobem ao abrir
    pico = horas.index(max(horas))
    mh = max(horas) or 1
    hx, base = 640, 300
    hr = []
    for i, v in enumerate(horas):
        n = round(12 * v / mh)
        x = hx + i * 22
        if n == 0:
            hr.append(f'<circle cx="{x}" cy="{base}" r="1.2" fill="{t["reti"]}"/>')
        for k in range(n):
            cor = t["amar"] if i == pico else t["tinta"]
            atraso = f"{0.6 + i * 0.03 + k * 0.04:.2f}s"
            hr.append(f'<circle class="carimbo" style="animation-delay:{atraso}" cx="{x}" cy="{base - k * 11}" r="4" fill="{cor}"/>')
        if i % 6 == 0:
            hr.append(f'<text x="{x}" y="{base + 26}" class="sans" font-size="12" fill="{t["grafite"]}" text-anchor="middle">{i:02d}h</text>')

    pico_txt = f"mais commits às {pico:02d}h" if max(horas) else "sem commits ainda"
    dias_txt = "1 dia seguido" if seq == 1 else f"{seq} dias seguidos"
    resumo = f"{total} contribuições no último ano, {dias_txt}"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs><style>
@font-face{{font-family:'Fell';src:url(data:font/woff;base64,{fonte("imfell.woff")}) format('woff')}}
@font-face{{font-family:'Sans';src:url(data:font/woff;base64,{fonte("worksans.woff")}) format('woff')}}
.fell{{font-family:Fell,Georgia,serif}}.sans{{font-family:Sans,'Segoe UI',Helvetica,Arial,sans-serif}}
.carimbo{{animation:carimbo .45s cubic-bezier(.3,1.6,.5,1) both;transform-box:fill-box;transform-origin:center}}
@keyframes carimbo{{from{{transform:scale(0);opacity:0}}to{{transform:scale(1);opacity:1}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>{filtros(t)}</defs>
<rect width="{W}" height="{H}" rx="14" fill="{t["papel"]}"/>
<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="9" fill="none" stroke="{t["tinta"]}" stroke-width="1.6" filter="url(#aspero)"/>
<text x="40" y="62" class="fell" font-size="30" fill="{t["tinta"]}">Commits do ano</text>
<text x="40" y="86" class="sans" font-size="14" fill="{t["grafite"]}">{esc(resumo)}</text>
{"".join(cel)}
<text x="40" y="226" class="fell" font-size="22" fill="{t["tinta"]}">Linguagens</text>
{"".join(ling)}
<text x="{hx - 4}" y="152" class="fell" font-size="22" fill="{t["tinta"]}">Horário dos commits</text>
<text x="{hx + 23 * 22 + 4}" y="152" class="sans" font-size="13" fill="{t["grafite"]}" text-anchor="end">{pico_txt}</text>
{"".join(hr)}
<rect width="{W}" height="{H}" rx="14" filter="url(#grao)"/>
</svg>'''


if __name__ == "__main__":
    if "--demo" in sys.argv:
        dados = demo()
    else:
        login = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_REPOSITORY_OWNER")
        dados = buscar(login, os.environ["GITHUB_TOKEN"])
    os.makedirs("assets", exist_ok=True)
    for tema, nome in (("claro", "stats.svg"), ("escuro", "stats-escuro.svg")):
        with open(os.path.join("assets", nome), "w", encoding="utf-8", newline="\n") as f:
            f.write(gerar(*dados, tema=tema))
        print(f"assets/{nome} gerado")
