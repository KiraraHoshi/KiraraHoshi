#!/usr/bin/env python3
"""Gera assets/stats.svg com o calendário 3D, as linguagens e os horários de commit.

Uso:
  GITHUB_TOKEN=... python scripts/stats.py KiraraHoshi   (dados reais)
  python scripts/stats.py --demo                          (dados de exemplo)

Só usa a biblioteca padrão do Python.
"""
import json, os, random, sys, urllib.request
from datetime import datetime, timedelta, timezone

FUSO = timezone(timedelta(hours=-3))  # São Paulo

# Paleta da foto de perfil
BG, CARD, INK, SLATE, GRAY = "#0F1220", "#161A2B", "#2D3243", "#5A6369", "#969C8F"
PAPER, Y, Y_SOFT = "#FAFBFE", "#E9EF4A", "#F0F6C0"
# níveis do calendário: (topo, lado esquerdo, lado direito)
NIVEIS = [
    ("#2D3243", "#22263A", "#1B1F30"),
    ("#5A6369", "#474F55", "#3B4247"),
    ("#969C8F", "#7A8075", "#666B62"),
    ("#C9CE7A", "#A6AA62", "#8C9052"),
    ("#E9EF4A", "#C2C73A", "#A3A830"),
]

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


def nivel(c, maximo):
    if c == 0:
        return 0
    q = c / max(maximo, 1)
    return 1 if q < 0.25 else 2 if q < 0.5 else 3 if q < 0.75 else 4


def calendario(semanas, ox, oy):
    s = 7.4  # meia largura do losango
    maximo = max(max(w) for w in semanas) or 1
    cel = []
    for w, sem in enumerate(semanas):
        for d, c in enumerate(sem):
            cel.append((w + d, w, d, c))
    out = []
    for _, w, d, c in sorted(cel):
        x = ox + (w - d) * s
        y = oy + (w + d) * s / 2
        h = 2 + (c / maximo) * 44
        topo, esq, dir_ = NIVEIS[nivel(c, maximo)]
        out.append(
            f'<path d="M{x:.1f} {y-h:.1f}l{s:.1f} {s/2:.1f}l{-s:.1f} {s/2:.1f}l{-s:.1f} {-s/2:.1f}z" fill="{topo}"/>'
            f'<path d="M{x-s:.1f} {y-h:.1f}l{s:.1f} {s/2:.1f}v{h:.1f}l{-s:.1f} {-s/2:.1f}z" fill="{esq}"/>'
            f'<path d="M{x+s:.1f} {y-h:.1f}l{-s:.1f} {s/2:.1f}v{h:.1f}l{s:.1f} {-s/2:.1f}z" fill="{dir_}"/>'
        )
    return "".join(out)


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;")


def gerar(semanas, dias, total, langs, horas):
    W, H = 1200, 380
    seq = sequencia(dias)
    tot_l = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:4]
    cores_l = [Y, Y_SOFT, GRAY, SLATE]

    p = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs><pattern id="d" width="9" height="9" patternUnits="userSpaceOnUse"><circle cx="4.5" cy="4.5" r="1.2" fill="{Y}"/></pattern>
<style>
.t{{font:700 22px Georgia,serif;fill:{PAPER}}}
.r{{font:600 12px ui-monospace,Consolas,monospace;fill:{GRAY};letter-spacing:1px}}
.n{{font:700 30px Georgia,serif;fill:{PAPER}}}
.s{{font:400 13px 'Segoe UI',Helvetica,Arial,sans-serif;fill:#C3C8B4}}
.m{{font:500 11px ui-monospace,Consolas,monospace;fill:{GRAY}}}
.brilho{{animation:b 4s ease-in-out infinite}}@keyframes b{{0%,100%{{opacity:.05}}50%{{opacity:.16}}}}
.sobe{{animation:sobe 1.2s ease-out both;transform-box:fill-box;transform-origin:bottom}}
@keyframes sobe{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
</style></defs>
<rect width="{W}" height="{H}" rx="14" fill="{CARD}"/>
<rect x="1040" y="0" width="160" height="{H}" fill="url(#d)" class="brilho"/>
<rect x="4" y="4" width="{W-8}" height="{H-8}" rx="11" fill="none" stroke="{Y}" stroke-width="1.2" opacity=".55"/>
<rect width="{W}" height="{H}" rx="14" fill="none" stroke="{INK}" stroke-width="2"/>
<text x="34" y="52" class="t" style="fill:{Y}" opacity=".7">Rota de commits</text>
<text x="32" y="50" class="t">Rota de commits</text>
<text x="32" y="74" class="r">ÚLTIMOS 12 MESES</text>''']

    p.append(f'<g transform="translate(0,0)">{calendario(semanas, 82, 120)}</g>')

    # números
    p.append(f'''<text x="32" y="322" class="n">{total}</text><text x="32" y="344" class="s">contribuições</text>
<text x="190" y="322" class="n" style="fill:{Y}">{seq}</text><text x="190" y="344" class="s">dias seguidos</text>''')

    # linguagens
    lx, ly = 600, 60
    p.append(f'<text x="{lx}" y="{ly}" class="r">LINGUAGENS</text>')
    x = lx
    for i, (nome, v) in enumerate(top):
        w = 520 * v / sum(t[1] for t in top)
        p.append(f'<rect x="{x:.1f}" y="{ly+14}" width="{max(w-3,2):.1f}" height="12" rx="3" fill="{cores_l[i]}"/>')
        x += w
    for i, (nome, v) in enumerate(top):
        cx = lx + i * 130
        p.append(f'<circle cx="{cx+5}" cy="{ly+48}" r="5" fill="{cores_l[i]}"/>'
                 f'<text x="{cx+16}" y="{ly+52}" class="s">{esc(nome)} {100*v/tot_l:.0f}%</text>')

    # horários
    hx, hy, hh = 600, 170, 140
    p.append(f'<text x="{hx}" y="{hy}" class="r">HORÁRIO DOS COMMITS</text>')
    mh = max(horas) or 1
    pico = horas.index(mh)
    for i, v in enumerate(horas):
        alt = 4 + (v / mh) * (hh - 30)
        bx = hx + i * 21.6
        cor = Y if i == pico else SLATE if v else INK
        p.append(f'<rect x="{bx:.1f}" y="{hy+hh-alt:.1f}" width="15" height="{alt:.1f}" rx="3" fill="{cor}"/>')
        if i % 3 == 0:
            p.append(f'<text x="{bx+7.5:.1f}" y="{hy+hh+18}" class="m" text-anchor="middle">{i:02d}h</text>')
    p.append(f'<text x="{hx+520}" y="{hy}" class="m" text-anchor="end" style="fill:{Y}">pico às {pico:02d}h</text>')
    p.append("</svg>")
    return "".join(p)


if __name__ == "__main__":
    if "--demo" in sys.argv:
        dados = demo()
    else:
        login = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_REPOSITORY_OWNER")
        dados = buscar(login, os.environ["GITHUB_TOKEN"])
    os.makedirs("assets", exist_ok=True)
    with open("assets/stats.svg", "w", encoding="utf-8") as f:
        f.write(gerar(*dados))
    print("assets/stats.svg gerado")
