"""Recalcula accuracy, macro-F1 e matrizes no CSV anonimizado (stdlib)."""
import csv
from collections import defaultdict
from pathlib import Path
CLASSES=['SUPORTADA','CONTRADITA','NAO_CONCLUIVEL']
BASE=Path(__file__).resolve().parent.parent
ARQUIVO=BASE/'dados'/'avaliacao_anonimizada_1200.csv'
with ARQUIVO.open(encoding='utf-8',newline='') as f:
    dados=list(csv.DictReader(f))
grupos=defaultdict(list)
for r in dados:
    assert r['estado']=='OK'
    grupos[r['modelo']].append(r)
assert len(dados)==1200 and len(grupos)==5
for mod,linhas in sorted(grupos.items()):
    assert len(linhas)==240
    matriz={(a,b):0 for a in CLASSES for b in CLASSES}
    for r in linhas: matriz[r['classe_referencia'],r['classe_predita']]+=1
    acertos=sum(matriz[c,c] for c in CLASSES)
    f1=[]
    for c in CLASSES:
        tp=matriz[c,c]
        pred=sum(matriz[real,c] for real in CLASSES)
        real=sum(matriz[c,p] for p in CLASSES)
        f1.append(2*tp/(pred+real) if pred+real else 0.0)
    print(f'\n{mod}: {acertos}/240 | accuracy {100*acertos/240:.2f}% | macro-F1 {sum(f1)/3:.4f}')
    print('linhas=referencia; colunas=previsao  S  C  NC')
    for a in CLASSES: print(a.rjust(15),*[str(matriz[a,b]).rjust(3) for b in CLASSES])
