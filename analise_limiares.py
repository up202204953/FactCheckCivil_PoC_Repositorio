import pandas as pd,numpy as np,json,math,sys
from pathlib import Path
# Optional offline reproduction: python analise_limiares.py PATH_TO_SOURCE_FILES PATH_TO_OUTPUT
P=Path(sys.argv[1]); destino=Path(sys.argv[2]); destino.mkdir(parents=True,exist_ok=True)
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out));from fiabilidade import intervalo_wilson
h=pd.read_excel(P/'FactCheckCivil_Referencia_Humana_Final_Corrigida.xlsx',header=3).rename(columns={'ID':'id_afirmacao','Documento':'documento_h','Afirmação':'afirmacao_h','Classe humana':'referencia'})
d=pd.read_csv(P/'FactCheckCivil_Resultados_1200_Consolidados.csv').merge(h[['id_afirmacao','documento_h','afirmacao_h','referencia']],on='id_afirmacao',validate='many_to_one')
assert len(d)==1200 and len(h)==240 and h.id_afirmacao.is_unique and d[['modelo','id_afirmacao']].duplicated().sum()==0 and (d.documento_id==d.documento_h).all() and (d.afirmacao==d.afirmacao_h).all() and (d.estado_execucao=='OK').all();d['ok']=d.classe_predita==d.referencia
m=json.loads((out/'metricas.json').read_text()); keys=[(model,c) for model in m for c in m[model]['classes']];docs=sorted(d.documento_id.unique());
def stats(data,seed):
    ds=sorted(data.documento_id.unique()); N=len(ds); n=np.zeros((N,len(keys)),dtype=np.int64); k=n.copy(); ix={x:i for i,x in enumerate(ds)}
    for j,(model,c) in enumerate(keys):
        g=data[(data.modelo==model)&(data.classe_predita==c)].groupby('documento_id').ok.agg(['size','sum'])
        for doc,r in g.iterrows(): n[ix[doc],j]=r['size'];k[ix[doc],j]=r['sum']
    w=np.random.default_rng(seed).multinomial(N,[1/N]*N,size=20000).astype(float); a=w@k;b=w@n; ratios=np.divide(a,b,out=np.full_like(a,np.nan),where=b>0)
    ret={}
    for j,key in enumerate(keys):
        nn=int(n[:,j].sum());kk=int(k[:,j].sum()); g=int((n[:,j]>0).sum()); wl,wh=intervalo_wilson(kk,nn) if nn else (None,None); bl,bh=map(float,np.nanquantile(ratios[:,j],[.025,.975])) if nn else (None,None)
        ret[key]={'corretas':kk,'n':nn,'documentos':g,'wilson_lo':wl,'wilson_hi':wh,'bootstrap_lo':bl,'bootstrap_hi':bh,'limite_decisao':min(wl,bl) if nn else None}
    return ret
def level(r,hi=.90,mid=.75,minimum=30):
    if r['documentos']<minimum:return 'insuficiente'
    return 'elevada' if r['limite_decisao']>=hi else 'moderada' if r['limite_decisao']>=mid else 'reduzida'
s=stats(d,20261120); rows=[]
for (model,c),r in s.items():
    old=m[model]['classes'][c]; assert old['corretas']==r['corretas'] and old['n']==r['n'];old.update(r);rows.append({'modelo':model,'classe':c,**r,'precisao':r['corretas']/r['n'],'nivel':level(r)})
print(pd.DataFrame(rows)[['modelo','classe','corretas','n','documentos','wilson_lo','bootstrap_lo','limite_decisao','nivel']].to_string(index=False));
(destino/'metricas_recalculadas.json').write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n');pd.DataFrame(rows).to_csv(destino/'FactCheckCivil_Limiares_Confianca.csv',index=False,encoding='utf-8-sig')
# Sensibilidade descritiva nas mesmas 1200 previsões; não otimizar cortes.
scenarios=[]
for hi,mid,minimum in [(0.85,.70,30),(.90,.75,30),(.95,.80,30),(.90,.75,20),(.90,.75,40)]:
    for lev in ['elevada','moderada','reduzida','insuficiente']:
        rr=[r for r in s.values() if level(r,hi,mid,minimum)==lev]; nn=sum(r['n'] for r in rr);kk=sum(r['corretas'] for r in rr);scenarios.append(dict(elevada=hi,moderada=mid,min_documentos=minimum,nivel=lev,grupos=len(rr),n=nn,corretas=kk,precisao=kk/nn if nn else None))
pd.DataFrame(scenarios).to_csv(destino/'FactCheckCivil_Sensibilidade_Limiares.csv',index=False,encoding='utf-8-sig');print(pd.DataFrame(scenarios).to_string(index=False))
# Validação interna: divisão em 5 partes por certidão; parâmetros fixos, estimativas só no desenvolvimento.
folds=np.array_split(np.random.default_rng(20261120).permutation(docs),5); evals=[]
for i,fold in enumerate(folds):
    test=d[d.documento_id.isin(fold)];train=d[~d.documento_id.isin(fold)]; ss=stats(train,20261121+i)
    for key,g in test.groupby(['modelo','classe_predita']):
        evals.append(dict(fold=i+1,modelo=key[0],classe=key[1],nivel=level(ss[key]),n=len(g),corretas=int(g.ok.sum())))
e=pd.DataFrame(evals); e.to_csv(destino/'FactCheckCivil_Validacao_Interna_Limiares.csv',index=False,encoding='utf-8-sig'); print('CV',e.groupby('nivel')[['n','corretas']].sum().to_string());print('CV by model',e.groupby(['modelo','nivel'])[['n','corretas']].sum().to_string())
