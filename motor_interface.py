"""Reutiliza os protocolos da avaliação, incluindo JSON Schema para Llama."""
from time import perf_counter
import math
import executar_factcheck_corrigido_llama as base
import executar_llama_estruturado as llama

ROTULOS = {'OpenDecider-small':'opendecider','Qwen3-4B':'qwen','Gemma 3 4B':'gemma','Mistral 7B':'mistral','Llama 3.1 8B':'llama'}


def avaliar(rotulo, texto, afirmacao, *, ids=None, cliente=None, engine=None, id_modelo=None):
    chave = ROTULOS[rotulo]
    ids = base.listar_modelos() if ids is None else ids
    ident = base.escolher_id_modelo(chave, id_modelo or '', ids)
    item = {'texto_certidao': texto, 'afirmacao': afirmacao}
    inicio = perf_counter()
    versao = base.PROMPT_VERSAO
    if chave == 'opendecider':
        if engine is None:
            from opendecider import load
            engine = load('lmstudio:' + ident)
        classe, bruto, probs = base.avaliar_opendecider(engine, item)
    else:
        if cliente is None:
            from openai import OpenAI
            cliente = OpenAI(base_url=base.BASE + '/v1', api_key='lm-studio', timeout=300, max_retries=0)
        if chave == 'llama':
            versao = llama.VERSAO
            r = cliente.chat.completions.create(model=ident, messages=[
                {'role':'system','content':base.INSTRUCOES + ' ' + llama.FORMATO},
                {'role':'user','content':base.construir_estado(item)}],
                response_format=llama.ESQUEMA, temperature=0, max_tokens=90)
            bruto = r.choices[0].message.content or ''
            classe, probs = llama.interpretar_resposta(bruto), {}
        else:
            classe, bruto, probs = base.avaliar_gerativo(cliente, ident, item)
    valid = {}
    for k in base.CLASSES:
        try:
            v = float(probs[k])
            if math.isfinite(v) and 0 <= v <= 1:
                valid[k] = v
        except (KeyError, TypeError, ValueError):
            pass
    return {'classe':classe, 'resposta_bruta':bruto, 'probabilidades':valid,
            'modelo':rotulo, 'id_api':ident, 'versao_prompt':versao,
            'duracao_ms':round((perf_counter()-inicio)*1000), 'estado':'OK' if classe else 'RESPOSTA_INVALIDA'}
