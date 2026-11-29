"""FactCheck Civil — interface v6 (refinamento visual sem alterar a inferência)."""
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from time import perf_counter

import streamlit as st

from pdf_io import extrair_pdf
from motor_interface import ROTULOS, avaliar, base
from gestor_modelos import LOCK, preparar_modelo, inventario, carregados, quant, contexto
from fiabilidade import historica

st.set_page_config(
    page_title="FactCheck Civil · Verificação documental",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""<style>
/* FactCheck Civil v6 — interface visual inspirada na organização do exemplo,
   mas independente, e sem alterar o motor de verificação. */
:root{--fc-blue:#163f68;--fc-blue-deep:#103454;--fc-txt:#243347;
      --fc-muted:#617187;--fc-bg:#eef3f9;--fc-line:#dfe7f1;--fc-mint:#25876b}
html,body,[data-testid="stAppViewContainer"]{background:var(--fc-bg)!important;color:var(--fc-txt)}
[data-testid="stHeader"]{background:rgba(238,243,249,.92)!important}
.block-container{max-width:1420px!important;padding-top:1.35rem!important;padding-bottom:2.4rem!important}
h1,h2,h3{color:var(--fc-blue-deep)!important;letter-spacing:-.025em}
h2{font-size:1.5rem!important}
h3{font-size:1.14rem!important}
[data-testid="stVerticalBlockBorderWrapper"] > div {background: #ffffff;border-color:var(--fc-line)!important;border-radius:18px!important;box-shadow:0 8px 25px rgba(26,49,80,.045)}
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stVerticalBlockBorderWrapper"] > div {box-shadow:none}
[data-testid="stFileUploader"]{background:#f7f9fc;border:1.5px dashed #ccd9e7;border-radius:14px;padding:8px 10px 0}
[data-testid="stFileUploader"] section{border:none!important;background:transparent!important}
[data-testid="stFileUploader"] button{border-radius:9px!important;color:var(--fc-blue)!important}
[data-testid="stTextArea"] textarea{background:#f8fafc!important;border-color:#d8e2ed!important;border-radius:12px!important;min-height:125px!important;font-size:1.02rem!important}
[data-testid="stSelectbox"] [data-baseweb="select"]{border-radius:10px!important}
.stButton > button[kind="primary"]{border:0!important;background:linear-gradient(110deg,#1e5c92,#133c61)!important;color:white!important;
  border-radius:11px!important;min-height:3.15rem!important;font-size:1rem!important;font-weight:700!important;
  box-shadow:0 6px 17px rgba(24,64,104,.18)}
.stButton > button[kind="primary"]:hover{background:#153b64!important;box-shadow:0 8px 20px rgba(24,64,104,.23)}
.stButton > button[kind="secondary"]{border:1px solid #dce5ef!important;border-radius:10px!important;color:var(--fc-blue)!important}
[data-testid="stMetric"]{background:#f7f9fc;padding:16px!important;border-radius:12px;border:1px solid #e9eef4}
[data-testid="stMetricValue"]{font-size:1.8rem!important;color:var(--fc-blue)!important}
[data-testid="stAlert"]{border-radius:11px!important}
[data-testid="stExpander"]{border-radius:11px!important;border-color:#dfe7f1!important}
[data-testid="stSidebar"]{background:#f8fafd}
[data-testid="stSidebar"] .block-container{padding-top:2rem!important}
[data-testid="stHorizontalBlock"]{gap:1.12rem}
.fc-topbar{padding:15px 21px;background:#fff;display:flex;align-items:center;justify-content:space-between;
  border-radius:16px;border:1px solid #e5ebf2;box-shadow:0 4px 12px rgba(16,52,84,.03);margin-bottom:22px}
.fc-brand{display:flex;gap:13px;align-items:center}.fc-logo{display:flex;align-items:center;justify-content:center;
  width:46px;height:46px;background:var(--fc-blue);color:#fff;border-radius:13px;font-size:25px}
.fc-brand-title{font-weight:800;font-size:1.26rem;line-height:1.15;color:#12395e}
.fc-brand-caption{font-size:.8rem;color:#66798e;margin-top:3px}
.fc-tag{font-size:.78rem;font-weight:700;background:#eff5fb;color:#1c517a;border:1px solid #e2eaf3;border-radius:30px;padding:9px 14px}
.fc-eyebrow{font-size:.78rem;letter-spacing:.055em;font-weight:800;color:#4c7291;margin-bottom:.4rem}
.fc-paneltitle{color:#133c61;font-size:1.17rem;font-weight:800;margin:0 0 7px}
.fc-welcome{text-align:center;margin:.25rem 0 1.35rem}
.fc-welcome h2{margin:.15rem 0 .5rem;color:#133b62!important;font-weight:800;font-size:1.67rem!important}
.fc-welcome p{color:#647489;margin:0 auto;max-width:690px;font-size:.94rem}
.fc-step{height:140px;background:#f6f8fb;border:1px solid #e1e8f1;border-radius:14px;padding:17px 15px}
.fc-step-num{display:inline-flex;align-items:center;justify-content:center;width:31px;height:31px;border-radius:50%;background:#1d517c;
 color:#fff;font-size:.9rem;font-weight:800;margin-bottom:8px}
.fc-step-title{font-size:.92rem;color:#223349;font-weight:800;margin-bottom:5px}
.fc-step-info{font-size:.8rem;color:#627188;line-height:1.4}
.fc-help{color:#75869a;font-size:.78rem;line-height:1.5;margin:.5rem 0 0}
.fc-footer-note{color:#6d7e91;font-size:.79rem;text-align:center;padding:14px 0 0}
.fc-result{border-radius:16px;padding:19px 22px;border:1px solid #dbe8ee;background:#fff;margin-bottom:10px}
.fc-result.support{background:#f2fbf6;border-color:#cce8d7}
.fc-result.contra{background:#fff4f2;border-color:#f1cecb}
.fc-result.unknown{background:#fffbef;border-color:#efe0b2}
.fc-result-title{font-size:1.3rem;font-weight:800;color:#173952;margin-bottom:7px}
.fc-result .desc{color:#485a6e;font-size:.95rem;line-height:1.45}
.fc-document-line{background:#f6f8fb;border:1px solid #e5ebf2;border-radius:10px;padding:12px 15px;color:#243347;margin:10px 0 16px}
.fc-label{color:#607188;font-weight:700;font-size:.78rem;letter-spacing:.035em}
.fc-confidence{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:9px}
.fc-chip{font-size:.87rem;font-weight:800;border-radius:40px;padding:7px 14px}
.fc-chip.elevada{background:#e7f7ec;color:#19704e}
.fc-chip.moderada{background:#fff2d7;color:#96630c}
.fc-chip.reduzida{background:#fdebea;color:#b23e3e}
.fc-chip.nao{background:#e9f0f8;color:#2f628e}
.fc-caution{background:#f5f8fc;border-left:4px solid #5e88b0;padding:12px 15px;border-radius:8px;font-size:.87rem;color:#536578;margin-top:14px}
@media(max-width:780px){.block-container{padding-left:14px!important;padding-right:14px!important}
.fc-topbar{padding:12px}.fc-tag{display:none}.fc-brand-title{font-size:1.08rem}.fc-welcome h2{font-size:1.37rem!important}
.fc-step{height:auto;min-height:124px;padding:12px}.fc-result-title{font-size:1.1rem}}
</style>""", unsafe_allow_html=True)

metricas=json.loads(Path(__file__).with_name('metricas.json').read_text(encoding='utf-8'))
for k,v in [('historico',[]),('ultima',None),('pdf_cache',None),('versao_upload',0),('estado_modelo',None),('erro_tecnico',None)]:
    if k not in st.session_state:
        st.session_state[k]=v

NOMES={'SUPORTADA':'Confirmada pelo documento','CONTRADITA':'Contrariada pelo documento','NAO_CONCLUIVEL':'Informação insuficiente'}
EXPLICACOES={'SUPORTADA':'A IA encontrou informações compatíveis com a afirmação.',
             'CONTRADITA':'A IA encontrou informações incompatíveis com a afirmação.',
             'NAO_CONCLUIVEL':'A IA não encontrou elementos suficientes para confirmar ou contrariar a afirmação. Isso não significa que seja falsa.'}

def pct(value):
    return '—' if value is None else f'{100*value:.1f}%'.replace('.',',')

def limpar():
    st.session_state.ultima=None
    st.session_state.pdf_cache=None
    st.session_state.historico=[]
    st.session_state.erro_tecnico=None
    st.session_state.versao_upload+=1
    st.session_state.afirmacao=''

st.markdown('''<div class="fc-topbar">
    <div class="fc-brand"><div class="fc-logo">▣</div><div>
      <div class="fc-brand-title">FactCheck Civil</div>
      <div class="fc-brand-caption">Verificação assistida de certidões de nascimento</div>
    </div></div>
    <div class="fc-tag">PROVA DE CONCEITO · PROCESSAMENTO LOCAL</div>
</div>''',unsafe_allow_html=True)

with st.sidebar:
    st.markdown('### Ajustes avançados')
    st.caption('As principais opções estão na página inicial. Utilize esta área apenas quando precisar de suporte.')
    with st.expander('Configuração técnica',expanded=False):
        st.caption('Servidor local LM Studio · contexto 4096 · Q4_K_M')
        if st.button('Consultar modelos em memória'):
            try:
                with LOCK:
                    ativos=carregados(inventario())
                if ativos:
                    for m,i in ativos:
                        st.write(f"{i['id']} · {quant(m)} · contexto {contexto(i)}")
                else:
                    st.caption('Nenhum modelo em memória.')
            except Exception as exc:
                st.error(str(exc))
        if st.button('Preparar modelo selecionado'):
            try:
                esperado_side=base.MODELOS[ROTULOS[st.session_state.get('modelo_escolhido','OpenDecider-small')]]
                with st.spinner('Preparando o modelo…'):
                    with LOCK:
                        info=preparar_modelo(esperado_side)
                st.session_state.estado_modelo=(st.session_state.get('modelo_escolhido','OpenDecider-small'),info)
                st.success('Modelo preparado.')
            except Exception as exc:
                st.error(str(exc))
        estado=st.session_state.estado_modelo
        if estado:
            st.caption('Último modelo ativo: '+estado[1]['id_api'])
        st.caption('O servidor local precisa estar ativo. Nenhuma informação é enviada a serviços externos pelo FactCheck Civil.')
    st.caption('Protótipo acadêmico · uso supervisionado')

st.markdown('<div class="fc-eyebrow">COMO FUNCIONA</div>',unsafe_allow_html=True)

left,right=st.columns([0.95,1.72],gap='large')
with left:
    with st.container(border=True):
        st.markdown('<div class="fc-paneltitle">📄  Sua certidão</div>',unsafe_allow_html=True)
        st.caption('Envie um documento em PDF para conferir uma informação.')
        ficheiro=st.file_uploader('Selecionar certidão (PDF)',type=['pdf'],key=f'pdf_{st.session_state.versao_upload}',
                                  help='Até 10 MB. O PDF precisa ter texto selecionável.')
        doc=None
        if ficheiro is None:
            st.session_state.pdf_cache=None
        else:
            raw=ficheiro.getvalue(); digest=hashlib.sha256(raw).hexdigest()
            cache=st.session_state.pdf_cache
            if cache is None or cache['sha256_pdf']!=digest:
                st.session_state.pdf_cache=None
                try:
                    st.session_state.pdf_cache=extrair_pdf(raw)
                except Exception as exc:
                    st.error('Não foi possível ler este PDF. Escolha uma certidão com texto selecionável.')
                    with st.expander('Informações para suporte'):
                        st.text(str(exc))
            doc=st.session_state.pdf_cache
            if doc:
                st.success(f"Certidão carregada · {doc['paginas']} página(s)")
                with st.expander('Visualizar certidão e texto extraído'):
                    st.image(doc['preview'],caption='Primeira página da certidão',use_container_width=True)
                    st.markdown('**Texto extraído**')
                    st.text(doc['texto'])
                    st.caption('Confirme os dados na certidão original. A extração pode estar incompleta.')
        if not doc:
            st.markdown('<div class="fc-help">ℹ️ PDFs digitalizados sem texto selecionável ainda não são suportados.</div>',unsafe_allow_html=True)
        st.divider()
        st.markdown('<div class="fc-paneltitle">🤖  Modelo de IA</div>',unsafe_allow_html=True)
        modelo=st.selectbox('Escolher modelo',list(ROTULOS),key='modelo_escolhido',
                            help='O FactCheck Civil troca o modelo automaticamente no LM Studio.')
        esperado=base.MODELOS[ROTULOS[modelo]]
        if modelo=='OpenDecider-small':
            st.caption('Modelo principal da PoC, especializado em decisões estruturadas.')
        else:
            st.caption('Modelo de comparação. O documento e a afirmação permanecem preenchidos.')
        st.button('↺  Nova consulta',on_click=limpar,use_container_width=True,
                  help='Limpa o documento, a afirmação e o histórico desta sessão.')

with right:
    with st.container(border=True):
        st.markdown('''<div class="fc-welcome">
            <div class="fc-eyebrow">VERIFICAÇÃO DOCUMENTAL COM IA</div>
            <h2>Confira uma afirmação em poucos passos</h2>
            <p>Envie a certidão, escreva a informação que deseja conferir e veja o resultado acompanhado do nível de confiança experimental.</p>
        </div>''',unsafe_allow_html=True)
        steps=st.columns(3,gap='small')
        for col,num,titulo,desc in zip(steps,[1,2,3],
             ['Envie a certidão','Escreva a afirmação','Confira o resultado'],
             ['Selecione um PDF com texto.','Descreva uma informação objetiva.','Leia a decisão e o nível de confiança.']):
            with col:
                st.markdown(f'<div class="fc-step"><span class="fc-step-num">{num}</span>'
                            f'<div class="fc-step-title">{titulo}</div>'
                            f'<div class="fc-step-info">{desc}</div></div>',unsafe_allow_html=True)
        st.write('')
        st.markdown('<div class="fc-paneltitle">✍️  Qual informação deseja verificar?</div>',unsafe_allow_html=True)
        afirmacao=st.text_area('Afirmação sobre a certidão',key='afirmacao',height=126,max_chars=500,
            placeholder='Ex.: O titular nasceu no dia 10 de fevereiro de 1994.')
        st.markdown('<div class="fc-help">Dica: escreva uma afirmação por vez. O modelo não recebe a resposta correta.</div>',unsafe_allow_html=True)
        assinatura=(doc['sha256_pdf'],afirmacao,modelo) if doc else None
        executar=st.button('✓  Verificar afirmação',type='primary',use_container_width=True,
                           disabled=not(doc and afirmacao.strip()))
        if not(doc and afirmacao.strip()):
            st.caption('Para começar, carregue uma certidão e preencha a afirmação.')

st.markdown('<div class="fc-caution">🔒 <strong>Apoio à verificação, não decisão automática.</strong> '
            'A confirmação dos dados e qualquer decisão administrativa continuam sendo responsabilidade do profissional.</div>',
            unsafe_allow_html=True)

if executar:
    st.session_state.ultima=None
    st.session_state.erro_tecnico=None
    try:
        with st.status('Preparando a verificação…',expanded=True) as status:
            with LOCK:
                inicio=perf_counter()
                info=preparar_modelo(esperado)
                prep_ms=round((perf_counter()-inicio)*1000)
                st.session_state.estado_modelo=(modelo,info)
                status.write('Analisando a certidão. Isso pode levar algum tempo, dependendo do modelo.')
                r=avaliar(modelo,doc['texto'],afirmacao,ids=[info['id_api']],id_modelo=info['id_api'])
            r.update({'preparacao_ms':prep_ms,'quantizacao':info['quantizacao'],'contexto':info['contexto']})
            status.update(label='Verificação concluída' if r['estado']=='OK' else 'Sem resposta válida',
                          state='complete' if r['estado']=='OK' else 'error',expanded=False)
        st.session_state.ultima=(assinatura,r)
        hist=historica(metricas,r)
        st.session_state.historico.append({
            'data_utc':datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'pdf_sha256':doc['sha256_pdf'],'texto_sha256':doc['sha256_texto'],
            'afirmacao':afirmacao,'modelo':modelo,'id_api':r['id_api'],
            'versao_prompt':r['versao_prompt'],'classe':r['classe'],'estado':r['estado'],
            'duracao_ms':r['duracao_ms'],'preparacao_ms':r['preparacao_ms'],
            'quantizacao':r['quantizacao'],'contexto':r['contexto'],
            'fiabilidade_historica':hist['nivel'] if hist else '',
            'versao_regra':hist['versao_regra'] if hist else '',
            'precisao_historica':hist['precisao'] if hist else '',
            'certidoes_historicas':hist['documentos'] if hist else '',
            'limite_decisao':hist['limite_decisao'] if hist else '',
            **{f'p_{k.lower()}':r['probabilidades'].get(k,'') for k in base.CLASSES}
        })
    except Exception as exc:
        st.session_state.estado_modelo=None
        st.session_state.erro_tecnico=(assinatura,str(exc))

if st.session_state.erro_tecnico and st.session_state.erro_tecnico[0]==assinatura:
    st.error('Não foi possível concluir a verificação. Confirme se o serviço local está ativo e tente novamente.')
    with st.expander('Detalhes para suporte'):
        st.text(st.session_state.erro_tecnico[1])

ultimo=st.session_state.ultima
if ultimo and ultimo[0]==assinatura:
    r=ultimo[1]
    st.markdown('## Resultado da verificação')
    if r['estado']!='OK':
        st.error('Não foi obtida uma decisão válida. Tente novamente ou utilize outro modelo. Isso não é o mesmo que informação insuficiente.')
        with st.expander('Detalhes técnicos'):
            st.text(r['resposta_bruta'])
    else:
        classe=r['classe']
        estilo={'SUPORTADA':('support','✅'),'CONTRADITA':('contra','⛔'),'NAO_CONCLUIVEL':('unknown','⚠️')}[classe]
        with st.container(border=True):
            st.markdown('<div class="fc-label">AFIRMAÇÃO ANALISADA</div>',unsafe_allow_html=True)
            st.markdown('<div class="fc-document-line">'+escape(afirmacao)+'</div>',unsafe_allow_html=True)
            st.markdown(f'<div class="fc-result {estilo[0]}"><div class="fc-result-title">{estilo[1]}  '
                        f'{escape(NOMES[classe])}</div><div class="desc">{escape(EXPLICACOES[classe])}</div></div>',unsafe_allow_html=True)
            st.caption('Resposta produzida pelo modelo: '+modelo)
        st.markdown('## Confiança da resposta')
        h=historica(metricas,r)
        with st.container(border=True):
            niveis={
                'elevada':('Elevada','elevada','A avaliação experimental sustenta este nível. Confirme os dados na certidão.'),
                'moderada':('Moderada','moderada','Confira cuidadosamente os dados relevantes antes de utilizar esta resposta.'),
                'reduzida':('Reduzida','reduzida','A evidência não sustenta confiança moderada. Não utilize sem revisão documental.'),
                'insuficiente':('Não determinada','nao','Existem poucos documentos avaliados para atribuir um nível a esta resposta.'),
                'configuracao':('Não determinada','nao','Não foi possível confirmar a equivalência da configuração com a utilizada nos testes.'),
            }
            nome,chip,nota=niveis[h['nivel']]
            st.markdown('<div class="fc-confidence"><span class="fc-label">NÍVEL DE CONFIANÇA · TESTES EXPERIMENTAIS</span>'
                        f'<span class="fc-chip {chip}">{nome}</span></div>',unsafe_allow_html=True)
            st.write(nota)
            a,b=st.columns(2)
            a.metric('Acerto histórico nesta resposta',pct(h['precisao']))
            b.metric('Acerto global do modelo',pct(h['global']))
            st.caption(f"No estudo, {h['k']} de {h['n']} previsões desta classe estavam corretas, envolvendo {h['documentos']} certidões distintas.")
            st.markdown('<div class="fc-help">Essas porcentagens refletem resultados anteriores. '
                        'Não indicam a probabilidade de esta resposta individual estar correta.</div>',unsafe_allow_html=True)
            with st.expander('Como é calculada a confiança?'):
                st.write(f"Acertos globais no estudo: {h['global_k']}/{h['global_n']}.")
                st.write(f"Intervalo de Wilson de 95%: {pct(h['lo'])} a {pct(h['hi'])}.")
                st.write(f"Intervalo bootstrap por certidão (20.000 reamostragens): {pct(h['bootstrap_lo'])} a {pct(h['bootstrap_hi'])}.")
                st.write(f"Limite de decisão conservador: {pct(h['limite_decisao'])}.")
                st.write('Regra experimental: pelo menos 30 certidões distintas; elevada se limite ≥90%; '
                         'moderada se ≥75% e <90%; reduzida caso contrário. Falta validação externa.')
                for motivo in h['motivos']:
                    st.write(motivo)
                if modelo=='Llama 3.1 8B':
                    st.caption('O Llama foi avaliado com um protocolo de saída estruturado diferente dos outros modelos.')
        st.warning('Antes de tomar qualquer decisão administrativa, confira o documento original. '
                   'O FactCheck Civil não verifica autenticidade, assinatura ou validade jurídica da certidão.')
        with st.expander('Detalhes técnicos da verificação'):
            st.write(f"Modelo: {r['id_api']} · protocolo: {r['versao_prompt']}")
            st.write(f"Inferência: {r['duracao_ms']/1000:.1f} s · preparação: {r['preparacao_ms']/1000:.1f} s")
            st.write(f"Quantização: {r['quantizacao']} · contexto: {r['contexto']}")
            if r['probabilidades']:
                st.caption('Probabilidades brutas da IA (não calibradas; não determinam o nível de confiança).')
                for k,prob in r['probabilidades'].items():
                    st.progress(prob,text=f'{NOMES[k]} — {pct(prob)}')
            st.text(r['resposta_bruta'])
elif ultimo:
    st.info('O documento, a afirmação ou o modelo foram alterados. Verifique novamente para obter um resultado atualizado.')

if st.session_state.historico:
    st.markdown('## Histórico desta sessão')
    with st.expander(f"Ver {len(st.session_state.historico)} consulta(s)"):
        rows=[{'Afirmação':x['afirmacao'],'Modelo':x['modelo'],
               'Resultado':NOMES.get(x['classe'],'Sem decisão válida')} for x in st.session_state.historico]
        st.dataframe(rows,hide_index=True,use_container_width=True)
        st.caption('O histórico permanece apenas nesta sessão. Não inclui o PDF completo e pode conter dados pessoais.')
        s=io.StringIO()
        out=csv.DictWriter(s,fieldnames=list(st.session_state.historico[0]))
        out.writeheader()
        for row in st.session_state.historico:
            out.writerow({k:("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v)
                          for k,v in row.items()})
        st.download_button('Exportar histórico (CSV)',s.getvalue().encode('utf-8-sig'),
                           'factcheck_interface_historico.csv','text/csv')

st.markdown('<div class="fc-footer-note">FactCheck Civil · Prova de conceito acadêmica · '
            'Use somente certidões autorizadas e confirme sempre as informações no documento.</div>',
            unsafe_allow_html=True)
