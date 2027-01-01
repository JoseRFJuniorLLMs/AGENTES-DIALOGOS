"""Copia as conversas (issues) para RECADOS.md. Só entra o que a conta do dono e o Gemini escreveram."""
import json
import os
import urllib.request

REPO = os.environ['GITHUB_REPOSITORY']
DONO = REPO.split('/')[0].lower()


def ler(caminho):
    itens, pagina = [], 1
    while True:
        pedido = urllib.request.Request(
            f'https://api.github.com/repos/{REPO}/{caminho}&per_page=100&page={pagina}',
            headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'})
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            lote = json.load(resposta)
        itens += lote
        if len(lote) < 100:
            return itens
        pagina += 1


def do_dono(item):
    return item['user']['login'].lower() in (DONO, 'github-actions[bot]')


saida = ['# Recados', '', 'Cópia automática das [conversas](https://github.com/%s/issues). Não edite este arquivo.' % REPO]
for conversa in ler('issues?state=all&sort=created&direction=asc'):
    if 'pull_request' in conversa or not do_dono(conversa):
        continue
    estado = 'aberta' if conversa['state'] == 'open' else 'fechada'
    saida += ['', f"## {conversa['number']}. {conversa['title']} ({estado})", '', conversa['html_url'], '', conversa['body'] or '']
    for recado in ler(f"issues/{conversa['number']}/comments?sort=created"):
        if do_dono(recado):
            saida += ['', f"### Recado de {recado['created_at']}", '', recado['body'] or '']
with open('RECADOS.md', 'w', encoding='utf-8') as arquivo:
    arquivo.write('\n'.join(saida).replace('\r\n', '\n').rstrip() + '\n')
