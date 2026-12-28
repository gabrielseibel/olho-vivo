#!/usr/bin/env python3
"""Monta o portal: site/dados/cidades.json com um resumo de cada site do Olho Vivo (lista em lista-cidades.json)
e site/index.html a partir de modelo.html, com os cartões das cidades já escritos na página.

Lê de cada site publicado os arquivos que ele mesmo usa: dados/anos.json e dados/<ano>/resumo.json.

Uso:
    python3 scripts/atualizar.py                    # busca nos sites publicados (GitHub Pages)
    python3 scripts/atualizar.py --pasta /tmp/snap  # lê de <pasta>/<repo>/dados/... (testes)

Se um site não responder, fica o resumo anterior dele.
"""
import argparse, html, json, sys, time, unicodedata, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

LISTA = Path('lista-cidades.json')
SAIDA = Path('site/dados/cidades.json')
MODELO = Path('modelo.html')
PAGINA = Path('site/index.html')
CONTATO = {'email': 'gabriel.seibel@hotmail.com', 'insta': 'gabrielseibel'}
UFS = {
    'AC': 'Acre', 'AL': 'Alagoas', 'AP': 'Amapá', 'AM': 'Amazonas', 'BA': 'Bahia', 'CE': 'Ceará', 'DF': 'Distrito Federal',
    'ES': 'Espírito Santo', 'GO': 'Goiás', 'MA': 'Maranhão', 'MT': 'Mato Grosso', 'MS': 'Mato Grosso do Sul', 'MG': 'Minas Gerais',
    'PA': 'Pará', 'PB': 'Paraíba', 'PR': 'Paraná', 'PE': 'Pernambuco', 'PI': 'Piauí', 'RJ': 'Rio de Janeiro',
    'RN': 'Rio Grande do Norte', 'RS': 'Rio Grande do Sul', 'RO': 'Rondônia', 'RR': 'Roraima', 'SC': 'Santa Catarina',
    'SP': 'São Paulo', 'SE': 'Sergipe', 'TO': 'Tocantins',
}
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
SETA = '<svg class="seta" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>'


def milhar(n):
    return f'{int(round(n)):,}'.replace(',', '.')


def brl_curto(v):
    for lim, nome in ((1e9, 'bi'), (1e6, 'mi')):
        if v >= lim:
            x = v / lim
            casas = 2 if x < 10 else 1
            return f'R$ {x:.{casas}f} {nome}'.replace('.', ',')
    return f'R$ {milhar(v / 1e3)} mil' if v >= 1e3 else f'R$ {milhar(v)}'


def dia_mes(iso):
    return f'{iso[8:10]}/{iso[5:7]}' if iso and len(iso) >= 10 else ''


def barras(por_mes, ate):
    ult = int(ate[5:7]) if ate else 12
    mx = max(por_mes[:ult] or [0]) or 1
    partes = []
    for i in range(12):
        x = i * 20
        v = por_mes[i] if i < len(por_mes) else 0
        if i >= ult or v <= 0:
            partes.append(f'<rect x="{x}" y="37" width="16" height="3" rx="1.5" fill="#E2E8F0"/>')
        else:
            h = max(3, round(40 * v / mx, 1))
            partes.append(f'<rect x="{x}" y="{40 - h}" width="16" height="{h}" rx="2" fill="#0E3B57"/>')
    return f'<svg class="barras" viewBox="0 0 236 40" preserveAspectRatio="none" aria-hidden="true">{"".join(partes)}</svg>'


def cartao(c):
    e = html.escape
    nome = f"{c['nome']}/{c['uf']}"
    rodape = [f"{milhar(c['populacao'])} habitantes"] if c.get('populacao') else []
    if c.get('atualizadoEm'):
        rodape.append(f"Atualizado em {dia_mes(c['atualizadoEm'])}")
    if c['gastos']:
        g = c['gastos']
        situ = ('completo', 'Gastos, salários e avisos' if c['salarios'] else 'Gastos e avisos')
        valor, rotulo = brl_curto(g['total']), f"gastos em {c['ano']}, até {dia_mes(g['ate'])}"
        meio = barras(g['porMes'], g['ate'])
        extras = []
        if c.get('avisos'):
            extras.append(f"{milhar(c['avisos'])} {'aviso' if c['avisos'] == 1 else 'avisos'} para conferir")
        if c.get('empresas'):
            extras.append(f"{milhar(c['empresas'])} empresas e pessoas pagas")
        extra = '. '.join(extras) + '.' if extras else ''
        resumo = f"{e(nome)}: {valor} {rotulo}"
    else:
        situ = ('parcial', 'Contas e contratos; gastos em breve')
        r = c.get('receitas') or {}
        valor = brl_curto(r['total']) if r.get('total') else ''
        rotulo = f"arrecadados em {c['ano']}" + (f", até {MESES[r['ate'] - 1]}" if r.get('ate') else '') if valor else ''
        meio = ''
        ct = c.get('contratos')
        extra = f"{milhar(ct['qtd'])} contratos assinados em {c['ano']}." if ct else ''
        resumo = f"{e(nome)}: {valor} {rotulo}" if valor else e(nome)
    return (
        f'<li data-cidade="{e(c["nome"])}" data-uf="{e(c["uf"])}">'
        f'<a class="cidade" href="{e(c["url"])}" aria-label="{resumo}. Abrir o site">'
        f'<span class="cab"><h3>{e(c["nome"])}</h3><span class="uf">{e(c["uf"])}</span>{SETA}</span>'
        f'<span class="situacao {situ[0]}">{situ[1]}</span>'
        + (f'<span class="valor">{valor}</span><span class="valor-rotulo">{rotulo}</span>' if valor else '')
        + meio
        + (f'<span class="extra">{extra}</span>' if extra else '')
        + f'<span class="rodape-cidade">{"".join(f"<span>{x}</span>" for x in rodape)}</span>'
        '</a></li>'
    )


def montar_pagina(cidades, gerado):
    por_uf = {}
    for c in cidades:
        por_uf.setdefault(c['uf'], []).append(c)
    blocos = []
    for uf in sorted(por_uf, key=lambda u: UFS.get(u, u)):
        lista = sorted(por_uf[uf], key=lambda c: unicodedata.normalize('NFD', c['nome']))
        n = len(lista)
        blocos.append(
            f'<section class="estado" aria-label="{UFS.get(uf, uf)}"><h2><b>{UFS.get(uf, uf)}</b>, {n} {"cidade" if n == 1 else "cidades"}</h2>'
            f'<ul class="grade">{"".join(cartao(c) for c in lista)}</ul></section>'
        )
    ufs = ''.join(f'<option value="{u}">{u}</option>' for u in sorted(UFS))
    quando = f"{gerado[8:10]}/{gerado[5:7]}/{gerado[:4]} às {gerado[11:16]}"
    t = MODELO.read_text()
    t = t.replace('<!--cidades-->', '\n'.join(blocos)).replace('<!--ufs-->', ufs).replace('<!--gerado-->', quando)
    t = t.replace('<!--email-->', CONTATO['email']).replace('<!--insta-->', CONTATO['insta'])
    PAGINA.write_text(t)



def ler(fonte, caminho):
    if fonte.startswith('http'):
        for t in range(3):
            try:
                req = urllib.request.Request(f'{fonte}/{caminho}', headers={'User-Agent': 'olho-vivo-portal'})
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read())
            except Exception as e:  # noqa: BLE001
                erro = e
                time.sleep(3 * (t + 1))
        raise RuntimeError(f'{caminho}: {erro}')
    return json.loads((Path(fonte) / caminho).read_text())


def resumir(repo, fonte, base):
    anos = ler(fonte, f'{repo}/dados/anos.json')
    ano = anos['padrao']
    info = next((a for a in anos['anos'] if a['ano'] == ano), {})
    r = ler(fonte, f'{repo}/dados/{ano}/resumo.json')
    m, s = r['municipio'], r['resumo']
    receitas = r.get('receitas') or {}
    contratos = r.get('contratosPncp') or {}
    pessoal = r.get('pessoalResumo') or {}
    emendas = r.get('emendas') or {}
    meses_rec = [x if isinstance(x, int) else x.get('mes') for x in receitas.get('meses') or []]
    return {
        'repo': repo,
        'url': f'{base}/{repo}/',
        'nome': m['nome'],
        'uf': m['uf'],
        'ibge': m.get('ibge'),
        'populacao': m.get('populacao') or s.get('populacao'),
        'ano': ano,
        'atualizadoEm': info.get('geradoEm') or s.get('atualizadoEm'),
        'gastos': {
            'qtd': s['qtd'], 'total': round(s['total'], 2), 'ate': s.get('ultimoGasto'),
            'porMes': [round(x['atual'], 2) for x in s.get('porMes') or []],
        } if s.get('qtd') else None,
        'avisos': len(r.get('alertas') or []) if s.get('qtd') else None,
        'empresas': r.get('totalFornecedores') if s.get('qtd') else None,
        'salarios': {'pessoas': pessoal.get('n'), 'total': pessoal.get('total'), 'referencia': pessoal.get('referencia')} if pessoal.get('n') else None,
        'receitas': {'total': round(receitas['total'], 2), 'ate': max(meses_rec) if meses_rec else None} if receitas.get('total') else None,
        'contratos': {'qtd': contratos['qtd'], 'total': round(contratos['total'], 2)} if contratos.get('qtd') else None,
        'emendas': round(emendas['total'], 2) if emendas.get('total') else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pasta', help='lê os arquivos de uma pasta em vez dos sites publicados')
    a = ap.parse_args()
    lista = json.loads(LISTA.read_text())
    base = lista['base'].rstrip('/')
    fonte = a.pasta or base
    antigos = {}
    if SAIDA.exists():
        antigos = {c['repo']: c for c in json.loads(SAIDA.read_text()).get('cidades', [])}
    cidades = []
    for repo in lista['sites']:
        try:
            c = resumir(repo, fonte, base)
            print(f"✔ {c['nome']}/{c['uf']}: {c['gastos']['qtd'] if c['gastos'] else 0} gastos, atualizado {c['atualizadoEm']}")
        except Exception as e:  # noqa: BLE001
            c = antigos.get(repo)
            print(f'✖ {repo}: {e}' + ('; fica o resumo anterior' if c else '; fica de fora'), file=sys.stderr)
        if c:
            cidades.append(c)
    cidades.sort(key=lambda c: (c['uf'], c['nome']))
    agora = datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(timespec='minutes')
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps({'geradoEm': agora, 'cidades': cidades}, ensure_ascii=False, separators=(',', ':')))
    montar_pagina(cidades, agora)
    print(f'✔ {SAIDA}: {len(cidades)} cidades, {SAIDA.stat().st_size / 1024:.1f} KB; {PAGINA}: {PAGINA.stat().st_size / 1024:.1f} KB')


if __name__ == '__main__':
    main()
