"""Indicadores históricos da avaliação; não são probabilidades individuais."""
from math import sqrt

MIN_DOCUMENTOS=30
VERSAO_REGRA="fc-conf-v2"
LIMIAR_ELEVADO=.90
LIMIAR_MODERADO=.75
Z=1.959963984540054


def intervalo_wilson(k,n):
    if not 0<=k<=n or n<=0:
        raise ValueError('Contagens inválidas')
    p=k/n
    den=1+Z**2/n
    centro=(p+Z**2/(2*n))/den
    margem=Z*sqrt(p*(1-p)/n+Z**2/(4*n*n))/den
    return max(0,centro-margem),min(1,centro+margem)


def historica(metricas,resultado):
    m=metricas[resultado['modelo']]
    if resultado['estado']!='OK' or resultado['classe'] not in m['classes']:
        return None
    c=m['classes'][resultado['classe']]
    k,n=c['corretas'],c['n']
    lo,hi=intervalo_wilson(k,n) if n else (None,None)
    documentos=c['documentos']
    bl,bh=c['bootstrap_lo'],c['bootstrap_hi']
    limite=min(lo,bl) if n else None
    motivos=[]
    if resultado.get('id_api')!=m['id_api']: motivos.append('Identificador do modelo diferente do ensaio.')
    if resultado.get('versao_prompt')!=m['versao_prompt']: motivos.append('Protocolo diferente do ensaio.')
    if str(resultado.get('quantizacao') or '').upper()!='Q4_K_M': motivos.append('Quantização experimental não confirmada.')
    if str(resultado.get('contexto'))!='4096': motivos.append('Contexto experimental não confirmado.')
    if motivos:
        nivel='configuracao'
    elif documentos<MIN_DOCUMENTOS or limite is None:
        nivel='insuficiente'
    elif limite>=LIMIAR_ELEVADO:
        nivel='elevada'
    elif limite>=LIMIAR_MODERADO:
        nivel='moderada'
    else:
        nivel='reduzida'
    return {'k':k,'n':n,'precisao':k/n if n else None,'lo':lo,'hi':hi,'nivel':nivel,'documentos':documentos,'bootstrap_lo':bl,'bootstrap_hi':bh,'limite_decisao':limite,'versao_regra':VERSAO_REGRA,'motivos':motivos,'global':m['accuracy'],'global_k':m['corretas'],'global_n':m['n']}
