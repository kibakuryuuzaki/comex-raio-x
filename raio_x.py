"""comex-raio-x: raio-X de mercado de um país para quem exporta do Brasil.

Uso:  python raio_x.py DE [ZM US ...] --ncm 09012100,09011110,... [--extra 210111] [--saida arquivo.md]

  --ncm    NCMs de 8 dígitos do seu produto (obrigatório). O HS6 sai dos 6 primeiros dígitos.
  --extra  HS6 de um ramo maior, só para comparar o tamanho (opcional).

Fontes (todas públicas):
  - UN Comtrade  : importação do país por HS6 e origem (chave COMTRADE_KEY → API completa; sem chave → preview)
  - Comex Stat   : exportação do Brasil para o país por NCM de 8 dígitos (sem chave)
  - Eurostat     : importação do país da UE por NC8, origem Brasil/China/Vietnã/mundo, ano mais recente (sem chave)
  - WITS/TRAINS  : tarifa NMF (geral) do país por HS6 (sem chave). Preferência para o Brasil: não vem por esta API.
  - US Census    : importação dos EUA por HS6 e origem, acumulado do ano (chave CENSUS_KEY)
Chaves (opcionais): COMTRADE_KEY e CENSUS_KEY, lidas do ambiente ou de um arquivo .env
na pasta atual. Nunca grave chave neste arquivo.
"""
import json, os, sys, time, urllib.request, urllib.parse, datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
UE = {'AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IE','IT','LV','LT','LU','MT','NL','PL','PT','RO','SK','SI','ES','SE'}
UA = 'Mozilla/5.0 (comex-raio-x)'


def segredos():
    env = {}
    p = os.environ.get('RAIO_X_ENV', '.env')
    try:
        for linha in open(p, encoding='utf-8'):
            if '=' in linha and not linha.lstrip().startswith('#'):
                k, v = linha.split('=', 1)
                if k.strip() in ('COMTRADE_KEY', 'CENSUS_KEY'):
                    env[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    for k in ('COMTRADE_KEY', 'CENSUS_KEY'):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def get(url, headers=None, post=None, tentativas=4):
    h = {'User-Agent': UA}
    h.update(headers or {})
    data = None
    if post is not None:
        data = json.dumps(post).encode()
        h['Content-Type'] = 'application/json'
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=60) as r:
                txt = r.read().decode('utf-8', 'replace')
            if not txt.lstrip().startswith(('{', '[')):
                return None
            return json.loads(txt.split('}Not Found')[0] + '}' if '}Not Found' in txt else txt)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                return None
            time.sleep(3 * (i + 1))
        except Exception:
            time.sleep(3 * (i + 1))
    return None


_PARCEIROS = None
def parceiros():
    global _PARCEIROS
    if _PARCEIROS is None:
        d = get('https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json') or {'results': []}
        _PARCEIROS = d['results']
    return _PARCEIROS


def iso2_info(iso2):
    c = [r for r in parceiros() if r.get('PartnerCodeIsoAlpha2') == iso2 and not r.get('isGroup')]
    c.sort(key=lambda r: ('(...' in r['PartnerDesc'], -int((r.get('entryEffectiveDate') or '1900')[:4])))
    return c[0] if c else None


def iso2_de(code):
    for r in parceiros():
        if r['PartnerCode'] == code:
            return 'TW (Taiwan)' if code == 490 else (r.get('PartnerCodeIsoAlpha2') or r['PartnerDesc'])
    return str(code)


def mi(v):
    return f'{v/1e6:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


# ---------- UN Comtrade ----------
_NOMES_HS = None
def nome_hs(hs6):
    """Descrição oficial (em inglês) do HS6, da tabela de referência do Comtrade."""
    global _NOMES_HS
    if _NOMES_HS is None:
        d = get('https://comtradeapi.un.org/files/v1/app/reference/HS.json') or {'results': []}
        _NOMES_HS = {r['id']: r['text'].split(' - ', 1)[-1] for r in d['results']}
    return _NOMES_HS.get(hs6, '')


def comtrade(m49, hs6s, chave, fluxo='M', ano_fixo=None):
    base = 'https://comtradeapi.un.org/data/v1/get/C/A/HS' if chave else 'https://comtradeapi.un.org/public/v1/preview/C/A/HS'
    hdr = {'Ocp-Apim-Subscription-Key': chave} if chave else {}
    ano_atual = datetime.date.today().year
    anos = [ano_fixo] if ano_fixo else range(ano_atual - 1, ano_atual - 5, -1)
    for ano in anos:
        res = {}
        for hs in hs6s:
            d = get(f'{base}?reporterCode={m49}&period={ano}&cmdCode={hs}&flowCode={fluxo}', hdr)
            rows = [r for r in (d or {}).get('data', []) if r.get('customsCode') == 'C00' and r.get('motCode') == 0 and r.get('partner2Code') == 0]
            if rows:
                tot = next((r['primaryValue'] for r in rows if r['partnerCode'] == 0), None)
                parts = sorted([(r['primaryValue'], r['partnerCode']) for r in rows if r['partnerCode'] != 0], reverse=True)
                if tot is None:
                    tot = sum(v for v, _ in parts)
                res[hs] = {'total': tot, 'parts': parts}
            time.sleep(0.2 if chave else 1.1)
        if res:
            return ano, res, ('API completa' if chave else 'preview sem chave')
    return None, {}, None


# ---------- Comex Stat ----------
def comexstat(iso3, ncms):
    mapa = json.load(open(os.path.join(AQUI, 'paises_comexstat.json'), encoding='utf-8'))
    p = mapa.get(iso3)
    if not p:
        return None
    hoje = datetime.date.today()
    out = {}
    for ano in (hoje.year - 1, hoje.year):
        ate = '12' if ano < hoje.year else f'{max(hoje.month - 1, 1):02d}'
        d = get('https://api-comexstat.mdic.gov.br/general?language=pt', post={
            'flow': 'export', 'monthDetail': False, 'period': {'from': f'{ano}-01', 'to': f'{ano}-{ate}'},
            'filters': [{'filter': 'country', 'values': [p['comex']]}, {'filter': 'ncm', 'values': ncms}],
            'details': ['ncm'], 'metrics': ['metricFOB', 'metricKG']})
        out[f'{ano}' + ('' if ate == '12' else f' (jan–{ate})')] = {r['coNcm']: float(r['metricFOB']) for r in (d or {}).get('data', {}).get('list', [])}
    return out


# ---------- Eurostat Comext ----------
def eurostat(iso2, ncms):
    hoje = datetime.date.today()
    q = [('freq', 'A'), ('reporter', 'EL' if iso2 == 'GR' else iso2), ('flow', '1'), ('indicators', 'VALUE_IN_EUROS')]
    q += [('partner', x) for x in ('BR', 'CN', 'VN', 'IN', 'TR', 'WORLD', 'EXT_EU27_2020')]
    q += [('product', n) for n in ncms]
    q += [('time', str(a)) for a in (hoje.year - 2, hoje.year - 1)]
    d = get('https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409?' + urllib.parse.urlencode(q))
    if not d or not d.get('value'):
        return None
    dim = d['id']; size = d['size']; idx = {k: d['dimension'][k]['category']['index'] for k in dim}
    inv = {k: {v: c for c, v in idx[k].items()} for k in dim}
    out = {}
    for pos, val in d['value'].items():
        pos = int(pos); coords = {}
        for k, s in zip(reversed(dim), reversed(size)):
            coords[k] = inv[k][pos % s]; pos //= s
        out.setdefault(coords['time'], {}).setdefault(coords['product'], {})[coords['partner']] = val
    return out


# ---------- WITS / TRAINS ----------
def wits(m49, hs6, parceiro='000'):
    """Tarifa do país para um parceiro (000 = NMF geral; 076 = Brasil; 156 = China). Devolve (ano, taxa, tipo)."""
    ano = datetime.date.today().year
    for a in range(ano - 1, ano - 10, -1):
        d = get(f'https://wits.worldbank.org/API/V1/SDMX/V21/datasource/TRN/reporter/{m49}/partner/{parceiro}/product/{hs6}/year/{a}/datatype/reported?format=JSON')
        try:
            obs = list(d['dataSets'][0]['series'].values())[0]['observations']['0'][0]
            at = {x['id']: [v['id'] for v in x['values']] for x in d['structure']['attributes']['observation']}
            return a, obs, (at.get('TARIFFTYPE') or ['?'])[0]
        except Exception:
            continue
    return None, None, None


def pc(v, tot, casas=1):
    return (f"{100 * v / tot:.{casas}f}".replace(".", ",") + "%") if tot else "—"


def pct(t):
    return (f"{float(t):.1f}".replace(".", ",") + "%") if t is not None else "sem dado"


# ---------- US Census ----------
def census(hs6s, chave):
    hoje = datetime.date.today(); out = {}
    for back in range(1, 6):
        m = (hoje.month - back - 1) % 12 + 1; y = hoje.year + ((hoje.month - back - 1) // 12)
        ok = False
        for hs in hs6s:
            d = get('https://api.census.gov/data/timeseries/intltrade/imports/hs?' + urllib.parse.urlencode({
                'get': 'CTY_CODE,CTY_NAME,GEN_VAL_YR', 'COMM_LVL': 'HS6', 'I_COMMODITY': hs, 'time': f'{y}-{m:02d}', 'key': chave}))
            if isinstance(d, list) and len(d) > 1:
                ok = True
                rows = [dict(zip(d[0], r)) for r in d[1:]]
                tot = next((float(r['GEN_VAL_YR']) for r in rows if r['CTY_NAME'] == 'TOTAL FOR ALL COUNTRIES'), 0)
                paises = sorted([(float(r['GEN_VAL_YR']), r['CTY_NAME'].title()) for r in rows
                                 if r['CTY_CODE'].isdigit() and not r['CTY_CODE'].startswith('0') and len(r['CTY_CODE']) == 4 and r['CTY_CODE'][0] != '0'], reverse=True)
                out[hs] = {'total': tot, 'top': paises[:5], 'br': next((v for v, n in paises if n == 'Brazil'), 0)}
        if ok:
            return f'{y} (jan–{m:02d})', out
    return None, {}


def raio_x(iso2, ncms, chaves, extra=None):
    info = iso2_info(iso2)
    if not info:
        return f'## {iso2}\nPaís não encontrado na tabela do Comtrade.\n'
    m49, iso3, nome = info['PartnerCode'], info['PartnerCodeIsoAlpha3'], info['PartnerDesc']
    hs6s = sorted({n[:6] for n in ncms})
    L = [f'## {nome} ({iso2})', '']

    hs_ct = hs6s + ([extra] if extra and extra not in hs6s else [])
    ano, ct, modo = comtrade(m49, hs_ct, chaves.get('COMTRADE_KEY'))
    L.append(f'### 1. Tamanho do mercado — importação (UN Comtrade, {ano or "sem dado"}{", " + modo if modo else ""})')
    if ct:
        cut = sum(ct[h]['total'] for h in hs6s if h in ct)
        L += [f'**Seus produtos (soma dos HS6 consultados): US$ {mi(cut)} mi.**' + (f' Ramo {extra} ({nome_hs(extra)}): US$ {mi(ct.get(extra, {}).get("total", 0))} mi.' if extra else ''), '',
              '#### 1a. Mix de produtos — o que mais se importa', '| HS6 | Produto | US$ mi | % do total |', '|---|---|---|---|']
        for h in sorted(hs6s, key=lambda h: -ct.get(h, {}).get('total', 0)):
            v = ct.get(h, {}).get('total', 0)
            L.append(f'| {h} | {nome_hs(h)} | {mi(v)} | {pc(v, cut)} |')
        soma = {}
        for h in hs6s:
            for v, p in ct.get(h, {}).get('parts', []):
                soma[p] = soma.get(p, 0) + v
        rank = sorted(soma.items(), key=lambda x: -x[1])
        L += ['', '#### 1b. Países concorrentes — de onde vem o que o país importa', '| # | Origem | US$ mi | % da importação |', '|---|---|---|---|']
        for i, (p, v) in enumerate(rank[:10], 1):
            L.append(f'| {i} | {"**BR (Brasil)**" if p == 76 else iso2_de(p)} | {mi(v)} | {pc(v, cut)} |')
        posbr = next((i + 1 for i, (p, v) in enumerate(rank) if p == 76), None)
        if posbr and posbr > 10:
            L.append(f'| {posbr} | **BR (Brasil)** | {mi(soma[76])} | {pc(soma[76], cut)} |')
        elif not posbr:
            L.append('| — | **BR (Brasil)** | 0 | 0% |')
        L += ['', '#### 1c. Concorrentes por produto (top 5 origens, % do produto)', '| HS6 | Produto | Total US$ mi | Brasil (posição) | Top 5 origens |', '|---|---|---|---|---|']
        for hs in hs_ct:
            if hs not in ct:
                L.append(f'| {hs} | {nome_hs(hs)} | sem dado | — | — |')
                continue
            t = ct[hs]; parts = t['parts']
            br = sum(v for v, p in parts if p == 76)
            pos = next((i + 1 for i, (v, p) in enumerate(parts) if p == 76), None)
            top = ' · '.join(f'{iso2_de(p)} {pc(v, t["total"], 0)}' for v, p in parts[:5]) if t['total'] else '—'
            L.append(f'| {hs} | {nome_hs(hs)} | {mi(t["total"])} | {mi(br)} ({str(pos) + "º" if pos else "não aparece"}) | {top} |')
        anox, cx_, _ = comtrade(m49, hs6s, chaves.get('COMTRADE_KEY'), 'X', ano)
        if cx_ and cut:
            exp = sum(cx_[h]['total'] for h in hs6s if h in cx_)
            leit = 'forte indústria local ou reexportação' if exp > 0.5 * cut else ('alguma indústria local' if exp > 0.1 * cut else 'pouca produção local — depende de importação')
            L += ['', f'#### 1d. Indústria local (exportação do próprio país, {anox})', f'Exporta US$ {mi(exp)} mi desses produtos = {pc(exp, cut, 0)} do que importa → **{leit}**.']
    else:
        L.append('O país não reporta ao Comtrade (usar dado espelho ou Trade Map).')
    L.append('')

    if iso2 in UE:
        eu = eurostat(iso2, ncms)
        L.append('### Importação por NC8 (Eurostat Comext, € mi)')
        if eu:
            for a in sorted(eu, reverse=True)[:1]:
                L += [f'Ano {a}.', '', '| NC8 | Mundo | Extra-UE | China | Vietnã | Índia | Turquia | Brasil |', '|---|---|---|---|---|---|---|---|']
                for n in ncms:
                    v = eu[a].get(n, {})
                    L.append('| ' + n + ' | ' + ' | '.join(mi(v.get(k, 0)) for k in ('WORLD', 'EXT_EU27_2020', 'CN', 'VN', 'IN', 'TR', 'BR')) + ' |')
        else:
            L.append('sem dado')
        L.append('')

    if iso2 == 'US':
        if chaves.get('CENSUS_KEY'):
            per, cs = census(hs6s, chaves['CENSUS_KEY'])
            L.append(f'### Importação dos EUA no ano (US Census, {per or "sem dado"})')
            if cs:
                L += ['| HS6 | Total US$ mi | Brasil US$ mi | Top 5 origens |', '|---|---|---|---|']
                for hs, v in cs.items():
                    L.append(f'| {hs} | {mi(v["total"])} | {mi(v["br"])} | ' + ' · '.join(f'{n} {mi(x)}' for x, n in v['top']) + ' |')
        else:
            L.append('### US Census\nSem a chave CENSUS_KEY — pulado.')
        L.append('')

    cx = comexstat(iso3, ncms)
    L.append('### Exportação do Brasil para o país (Comex Stat, US$ FOB mi)')
    if cx:
        anos = list(cx)
        L += ['| NCM | ' + ' | '.join(anos) + ' |', '|---|' + '---|' * len(anos)]
        for n in ncms:
            L.append(f'| {n} | ' + ' | '.join(mi(cx[a].get(n, 0)) for a in anos) + ' |')
    else:
        L.append('país não achado no Comex Stat')
    L.append('')

    rep = 918 if iso2 in UE else m49
    L += ['### Tarifa de importação (WITS/TRAINS' + (', tarifa comum da UE' if iso2 in UE else '') + ')',
          '| HS6 | Geral (NMF) | Brasil | China |', '|---|---|---|---|']
    for hs in hs6s:
        an, tn, _ = wits(rep, hs)
        cel = []
        for parc in ('076', '156'):
            a2, t2, tp = wits(rep, hs, parc)
            cel.append(f'{pct(t2)} ({"acordo" if tp == "PREF" else tp}, {a2})' if t2 is not None else 'sem acordo registrado → paga a geral')
        L.append(f'| {hs} | {pct(tn)} ({an or "—"}) | {cel[0]} | {cel[1]} |')
    L += ['', 'A tarifa por parceiro vem com atraso no WITS (último ano com dado, entre parênteses). Confirmar a vigente no SECOM, no Access2Markets (UE) ou na aduana do país.', '']
    return '\n'.join(L)


def main():
    args = sys.argv[1:]
    ncms, saida, paises, extra = [], None, [], None
    i = 0
    while i < len(args):
        if args[i] == '--ncm':
            ncms = [x.strip() for x in args[i + 1].split(',') if x.strip()]; i += 2
        elif args[i] == '--extra':
            extra = args[i + 1].strip()[:6]; i += 2
        elif args[i] == '--saida':
            saida = args[i + 1]; i += 2
        else:
            paises.append(args[i].upper()); i += 1
    if not paises or not ncms:
        print(__doc__); return
    chaves = segredos()
    cab = [f'# Raio-X de mercado — {", ".join(paises)} ({datetime.date.today():%d/%m/%Y})', '',
           f'NCMs: {", ".join(ncms)} · Comtrade: {"chave" if chaves.get("COMTRADE_KEY") else "preview sem chave"} · Census: {"chave" if chaves.get("CENSUS_KEY") else "sem chave"}', '']
    corpo = '\n'.join(cab + [raio_x(p, ncms, chaves, extra) for p in paises])
    if saida:
        open(saida, 'w', encoding='utf-8', newline='\n').write(corpo)
        print('gravado em', saida)
    else:
        sys.stdout.buffer.write(corpo.encode('utf-8'))


if __name__ == '__main__':
    main()
