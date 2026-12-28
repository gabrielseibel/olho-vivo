# Olho Vivo: portal das cidades

Página de entrada dos sites do Olho Vivo: lista as cidades que já têm o seu site, com um resumo de cada uma
(quanto a prefeitura gastou ou arrecadou no ano, avisos, contratos) e um formulário para pedir uma cidade nova
por e-mail ou pelo Instagram.

Site: https://gabrielseibel.github.io/olho-vivo/ (em teste, feito com dados públicos; não é canal oficial de prefeitura).

## Como funciona

- `lista-cidades.json`: os repositórios das cidades. Para pôr uma cidade nova, acrescente o nome do repositório.
- `scripts/atualizar.py`: lê de cada site publicado `dados/anos.json` e `dados/<ano>/resumo.json`, grava
  `site/dados/cidades.json` e monta `site/index.html` a partir de `modelo.html`, com os cartões já na página
  (funciona sem JavaScript). Se um site não responder, fica o resumo anterior dele.
- `.github/workflows/pages.yml`: roda o script todo dia às 07:43 (Brasília) e a cada push, e publica `site/`.
- O formulário não envia nada para servidor: abre o e-mail com a mensagem pronta, ou copia a mensagem e abre a
  conversa do Instagram.

## Rodar

```bash
python3 scripts/atualizar.py                    # dos sites publicados
python3 scripts/atualizar.py --pasta /tmp/snap  # de cópias locais: <pasta>/<repo>/dados/...
python3 -m http.server -d site 8000             # http://localhost:8000
python3 tests/e2e.py                            # celular, ponta a ponta (Playwright)
```
