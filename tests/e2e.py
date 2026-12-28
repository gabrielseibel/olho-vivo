"""Teste do portal no celular: busca, cidade que falta, pedido por e-mail e pelo Instagram.

Uso: python3 tests/e2e.py   (serve site/ em http://localhost:8766)
"""
import http.server, threading, functools, sys
from playwright.sync_api import sync_playwright, expect

srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8766), functools.partial(http.server.SimpleHTTPRequestHandler, directory='site'))
threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = falhas = 0


def checa(nome, f):
    global ok, falhas
    try:
        f(); ok += 1
    except Exception as e:  # noqa: BLE001
        falhas += 1; print(f'FALHA {nome}: {str(e).splitlines()[0]}')


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, permissions=['clipboard-read', 'clipboard-write'])
    ctx.add_init_script("window.open = (u) => { window.__aberto = u; return null; };")
    pg = ctx.new_page()
    erros = []
    pg.on('pageerror', lambda e: erros.append(str(e)))
    pg.goto('http://127.0.0.1:8766/', wait_until='networkidle')
    cards = pg.locator('[data-cidade]')
    n = cards.count()
    checa('tem cidades', lambda: n >= 9 or (_ for _ in ()).throw(AssertionError(n)))
    checa('cada cidade abre o seu site', lambda: [expect(c.locator('a')).to_have_attribute('href', __import__('re').compile(r'^https://gabrielseibel\.github\.io/olho-vivo-[a-z-]+/$')) for c in cards.all()])
    checa('sem rolagem lateral', lambda: pg.evaluate('document.documentElement.scrollWidth <= innerWidth') or (_ for _ in ()).throw(AssertionError('rola de lado')))
    pg.fill('#q', 'xanxere')
    checa('busca sem acento acha Xanxerê', lambda: expect(pg.locator('[data-cidade]:visible')).to_have_count(1))
    checa('busca esconde o estado vazio', lambda: expect(pg.locator('.estado:visible')).to_have_count(1))
    pg.fill('#q', 'sc')
    checa('busca pela UF', lambda: expect(pg.locator('[data-cidade]:visible')).to_have_count(pg.locator('[data-uf="SC"]').count()))
    pg.fill('#q', 'Curitiba')
    checa('cidade que falta', lambda: expect(pg.locator('#nada')).to_be_visible())
    checa('texto da cidade que falta', lambda: expect(pg.locator('#nada-texto')).to_have_text('Curitiba ainda não tem o seu Olho Vivo.'))
    pg.click('#nada-pedir')
    checa('pedido já vem com a cidade', lambda: expect(pg.locator('#cidade')).to_have_value('Curitiba'))
    pg.click('button[data-via=email]')
    checa('pede o estado', lambda: expect(pg.locator('#erro')).to_be_visible())
    pg.select_option('#uf', 'PR')
    pg.fill('#nome', 'Maria')
    pg.fill('#portal', 'https://transparencia.curitiba.pr.gov.br')
    pg.click('button[data-via=instagram]')
    checa('Instagram: abre a conversa', lambda: pg.wait_for_function("window.__aberto === 'https://ig.me/m/gabrielseibel'", timeout=3000))
    checa('Instagram: mensagem pronta para colar', lambda: expect(pg.locator('#copiado-msg')).to_have_value(__import__('re').compile(r'Olá! Quero o Olho Vivo de Curitiba/PR\.[\s\S]*Portal da transparência: https://transparencia\.curitiba\.pr\.gov\.br[\s\S]*Maria')))
    checa('Instagram: copiou', lambda: expect(pg.locator('#copiado-texto')).to_contain_text('copiada'))
    checa('contato direto', lambda: expect(pg.locator('.direto a[href="mailto:gabriel.seibel@hotmail.com"]')).to_have_count(1))
    checa('sem erro de JavaScript', lambda: (not erros) or (_ for _ in ()).throw(AssertionError(erros)))
    # sem JavaScript: a lista continua lá
    ctx2 = b.new_context(viewport={'width': 390, 'height': 844}, java_script_enabled=False)
    pg2 = ctx2.new_page(); pg2.goto('http://127.0.0.1:8766/')
    checa('sem JavaScript mostra as cidades', lambda: expect(pg2.locator('[data-cidade]')).to_have_count(n))
    b.close()
srv.shutdown()
print(f'{ok} verificações ok, {falhas} falha(s)')
sys.exit(1 if falhas else 0)
