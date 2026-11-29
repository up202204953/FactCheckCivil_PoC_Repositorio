"""Gestão local de pesos através da API nativa v1 do LM Studio (>=0.4.0).
Não descarrega ficheiros da internet nem apaga modelos do disco.
"""
import json
import threading
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from executar_factcheck_corrigido_llama import BASE, MODELOS

CONTEXTO = 4096
QUANTIZACAO = 'Q4_K_M'
# Partilhado entre sessões Streamlit no mesmo processo; inclui a inferência.
LOCK = threading.RLock()


def pedido(caminho, dados=None):
    req = Request(BASE + '/api/v1' + caminho,
                  data=None if dados is None else json.dumps(dados).encode('utf-8'),
                  headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
                  method='GET' if dados is None else 'POST')
    try:
        with urlopen(req, timeout=15 if dados is None else 300) as resp:
            return json.load(resp)
    except HTTPError as exc:
        if exc.code in (404, 405):
            raise RuntimeError('API nativa v1 indisponível neste endereço. Confirma LM Studio 0.4.0 ou superior e o servidor na porta 1234.') from exc
        if exc.code in (401, 403):
            raise RuntimeError('O servidor exige autenticação. Esta versão utiliza a mesma API local sem token do protótipo anterior.') from exc
        detail = exc.read(1000).decode('utf-8', errors='replace')
        raise RuntimeError(f'LM Studio: HTTP {exc.code} em {caminho}. {detail}') from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f'Sem resposta do LM Studio em {caminho}. Confirma o servidor local e volta a consultar o estado antes de repetir. {exc}') from exc


def inventario(api=None):
    api = api or pedido
    payload = api('/models')
    modelos = payload.get('models') if isinstance(payload, dict) else None
    if not isinstance(modelos, list):
        raise RuntimeError('Formato inesperado do inventário do LM Studio.')
    for m in modelos:
        if (not isinstance(m, dict) or not isinstance(m.get('key'), str)
                or not isinstance(m.get('loaded_instances'), list)
                or any(not isinstance(i, dict) or not isinstance(i.get('id'), str)
                       for i in m['loaded_instances'])):
            raise RuntimeError('Inventário incompleto; não é seguro trocar modelos.')
    return modelos


def nome_base(key):
    return key.lower().split('@', 1)[0].rsplit('/', 1)[-1].removesuffix('-gguf')


def corresponde(m, esperado):
    # Igualdade exata do identificador ou último segmento, nunca substring vaga.
    candidatos = {nome_base(esperado)}
    if esperado == MODELOS['llama']:
        candidatos.add('llama-3.1-8b-instruct')
    if esperado == MODELOS['qwen']:
        candidatos.add('qwen3-4b-instruct-2507')
    return (nome_base(m['key']) in candidatos or
            any(i['id'] == esperado or (esperado == MODELOS['opendecider'] and
                    i['id'].startswith(esperado + ':')) for i in m['loaded_instances']))


def quant(m):
    q = m.get('quantization')
    return q.get('name') if isinstance(q, dict) else q if isinstance(q, str) else None


def carregados(modelos):
    return [(m, i) for m in modelos for i in m['loaded_instances']]


def escolher(modelos, esperado):
    matches = [m for m in modelos if corresponde(m, esperado) and m.get('type') != 'embedding']
    certos = [m for m in matches if (quant(m) or '').upper() == QUANTIZACAO]
    if len(certos) == 1:
        return certos[0]
    if not certos and len(matches) == 1 and not quant(matches[0]):
        return matches[0]  # aviso explícito na interface
    if not matches:
        raise RuntimeError(f'Modelo {esperado} não identificado no inventário local. IDs disponíveis: ' + ', '.join(m['key'] for m in modelos))
    raise RuntimeError(f'Não é possível selecionar inequivocamente {esperado} em Q4_K_M. Variantes encontradas: ' + ', '.join(f'{m["key"]} ({quant(m) or "desconhecida"})' for m in matches))


def contexto(i):
    cfg = i.get('config')
    return cfg.get('context_length') if isinstance(cfg, dict) else None


def preparar_modelo(esperado, *, api=None, avisar=lambda texto: None):
    """Seleciona apenas o alvo, preservando a mesma instância se já estiver correta.
    O chamador deve manter LOCK até à conclusão da inferência.
    """
    api = api or pedido
    with LOCK:
        modelos = inventario(api)
        alvo = escolher(modelos, esperado)
        ativos = carregados(modelos)
        # Evita interferir com modelos de outros projetos ou embeddings.
        outros = [(m, i) for m, i in ativos if not any(corresponde(m, x) for x in MODELOS.values())]
        if outros:
            raise RuntimeError('Há modelos fora do FactCheck Civil em memória. Por segurança não serão descarregados automaticamente: ' + ', '.join(i['id'] for _, i in outros))
        reutilizar = [(m, i) for m, i in ativos if m['key'] == alvo['key'] and contexto(i) == CONTEXTO]
        manter = reutilizar[0][1]['id'] if reutilizar else None
        for m, i in ativos:
            if i['id'] != manter:
                avisar('A libertar memória: ' + i['id'])
                resp = api('/models/unload', {'instance_id': i['id']})
                if not isinstance(resp, dict) or resp.get('instance_id') != i['id']:
                    raise RuntimeError('O servidor não confirmou a descarga; consulta o estado antes de repetir.')
        atuais = carregados(inventario(api))
        if [i['id'] for _, i in atuais] != ([manter] if manter else []):
            raise RuntimeError('Ainda existem instâncias inesperadas em memória; carregamento cancelado.')
        if manter:
            ident = manter
        else:
            avisar('A carregar ' + alvo['key'] + ' (contexto 4096)…')
            resp = api('/models/load', {'model': alvo['key'], 'context_length': CONTEXTO, 'echo_load_config': True})
            if not isinstance(resp, dict) or resp.get('status') != 'loaded' or not isinstance(resp.get('instance_id'), str):
                raise RuntimeError('O servidor não confirmou o carregamento do modelo.')
            ident = resp['instance_id']
        atuais = carregados(inventario(api))
        if len(atuais) != 1 or atuais[0][0]['key'] != alvo['key'] or atuais[0][1]['id'] != ident:
            raise RuntimeError('O inventário final não confirma uma única instância do modelo escolhido. Verificação cancelada.')
        m, i = atuais[0]
        q, ctx = quant(m), contexto(i)
        if q and q.upper() != QUANTIZACAO:
            raise RuntimeError(f'Quantização {q} diferente da experimental; verificação cancelada.')
        if ctx is not None and ctx != CONTEXTO:
            raise RuntimeError(f'Contexto {ctx} diferente de 4096; verificação cancelada.')
        avisar('Modelo pronto: ' + ident)
        return {'id_api': ident, 'key': m['key'], 'quantizacao': q, 'contexto': ctx, 'reutilizado': bool(manter)}
