import unittest,json
from pathlib import Path
from fiabilidade import historica,intervalo_wilson,MIN_DOCUMENTOS
M=json.loads(Path(__file__).with_name('metricas.json').read_text())
class TestFiabilidade(unittest.TestCase):
    def r(self,m='OpenDecider-small',c='CONTRADITA',**kw):
        return dict({'modelo':m,'classe':c,'estado':'OK','id_api':M[m]['id_api'],'versao_prompt':M[m]['versao_prompt'],'quantizacao':'Q4_K_M','contexto':4096},**kw)
    def test_somas(self):
        for m in M.values():
            self.assertEqual(sum(c['n'] for c in m['classes'].values()),m['n'])
            self.assertEqual(sum(c['corretas'] for c in m['classes'].values()),m['corretas'])
    def test_moderada(self):
        h=historica(M,self.r()); self.assertEqual(h['nivel'],'moderada'); self.assertEqual((h['k'],h['n']),(69,74))
    def test_elevada(self): self.assertEqual(historica(M,self.r('Qwen3-4B','NAO_CONCLUIVEL'))['nivel'],'elevada')
    def test_reduzida(self): self.assertEqual(historica(M,self.r('Mistral 7B','SUPORTADA'))['nivel'],'reduzida')
    def test_insuficiente(self): self.assertEqual(historica(M,self.r('Mistral 7B'))['nivel'],'insuficiente')
    def test_config(self): self.assertEqual(historica(M,self.r(contexto=None))['nivel'],'configuracao')
    def test_invalida(self): self.assertIsNone(historica(M,self.r(estado='RESPOSTA_INVALIDA',classe='')))
    def test_bootstrap(self):
        h=historica(M,self.r("Gemma 3 4B","NAO_CONCLUIVEL")); self.assertEqual(h["limite_decisao"],min(h["lo"],h["bootstrap_lo"]))
    def test_documentos(self):
        h=historica(M,self.r()); self.assertEqual(h["documentos"],69); self.assertGreaterEqual(h["documentos"],MIN_DOCUMENTOS)
    def test_min_distintos(self):
        import copy
        m=copy.deepcopy(M); m["OpenDecider-small"]["classes"]["CONTRADITA"]["documentos"]=29
        self.assertEqual(historica(m,self.r())["nivel"],"insuficiente")
    def test_niveis_todos(self):
        expected=[["moderada"]*3,["moderada","moderada","elevada"],["reduzida","insuficiente","reduzida"],["reduzida","insuficiente","reduzida"],["reduzida"]*3]
        for (model,meta),levels in zip(M.items(),expected):
            self.assertEqual([historica(M,self.r(model,c))["nivel"] for c in meta["classes"]],levels)
    def test_wilson(self): self.assertLess(intervalo_wilson(5,5)[0],.90)
if __name__=='__main__': unittest.main()
