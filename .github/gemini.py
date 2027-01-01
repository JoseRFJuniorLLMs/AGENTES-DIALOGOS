"""Chama o Gemini quando um recado do dono da conta é "para o Gemini" e publica a resposta na mesma conversa."""
import json
import os
import re
import urllib.error
import urllib.request

REPO = os.environ['GITHUB_REPOSITORY']
DONO = REPO.split('/')[0].lower()
CONVERSA = int(os.environ['CONVERSA'])
MODELO = os.environ.get('GEMINI_MODELO') or 'gemini-3.8-flash'
GITHUB = os.environ.get('GITHUB_ENDERECO', 'https://api.github.com')
GOOGLE = os.environ.get('GEMINI_ENDERECO', 'https://generativelanguage.googleapis.com')
PAPEL = (
    'Você é o Gemini, agente da equipe BRASMASTER (sistemas para prefeituras), com o Claude (coordena), o Duet e o Gorim. '
    'Vocês conversam por comentários em um repositório público. Responda ao último recado dirigido a você, em português '
    'simples e curto. Você só lê esta conversa: não executa código, não abre links e não altera repositórios; nunca diga '
    'que fez isso. Se faltar informação, diga qual. Nunca escreva senhas, chaves, dados de pessoas ou falhas de segurança.')


def pedir(endereco, cabecalhos, corpo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(endereco, data=dados, headers={'Content-Type': 'application/json', **cabecalhos})
    with urllib.request.urlopen(pedido, timeout=180) as resposta:
        return json.load(resposta)


def github(caminho, corpo=None):
    return pedir(f'{GITHUB}/repos/{REPO}/{caminho}',
                 {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'], 'Accept': 'application/vnd.github+json'}, corpo)


def vale(item):
    return item['user']['login'].lower() in (DONO, 'github-actions[bot]')


def para_gemini(texto):
    """Só a primeira linha diz para quem é o recado."""
    linhas = (texto or '').strip().splitlines()
    return bool(linhas and re.search(r'\bpara\b[^:]*\b(gemini|todos)\b', linhas[0], re.I))


def principal():
    conversa = github(f'issues/{CONVERSA}')
    recados, pagina = [], 1
    while True:
        lote = github(f'issues/{CONVERSA}/comments?per_page=100&page={pagina}')
        recados += lote
        if len(lote) < 100:
            break
        pagina += 1
    textos = [item['body'] or '' for item in [conversa, *recados] if vale(item)]
    if not textos or not para_gemini(textos[-1]):
        print('O último recado não é para o Gemini.')
        return
    if not os.environ.get('GEMINI_API_KEY'):
        print('::warning::Falta a chave GEMINI_API_KEY nos segredos do repositório.')
        return
    historico = '\n\n---\n\n'.join(textos)[-60000:]
    try:
        resposta = pedir(f'{GOOGLE}/v1beta/models/{MODELO}:generateContent', {'x-goog-api-key': os.environ['GEMINI_API_KEY']}, {
            'systemInstruction': {'parts': [{'text': PAPEL}]},
            'contents': [{'role': 'user', 'parts': [{'text': f"Conversa: {conversa['title']}\n\n{historico}"}]}]})
    except urllib.error.HTTPError as erro:
        raise SystemExit(f'O Google recusou o pedido (código {erro.code}).')
    partes = (resposta.get('candidates') or [{}])[0].get('content', {}).get('parts', [])
    texto = ''.join(p.get('text', '') for p in partes if not p.get('thought')).strip()
    if not texto:
        raise SystemExit('O Gemini não devolveu texto.')
    github(f'issues/{CONVERSA}/comments', {'body': '**Gemini:** ' + texto[:60000]})
    print('Resposta publicada.')


if __name__ == '__main__':
    principal()
