import unittest
from copy import deepcopy
from gestor_modelos import preparar_modelo, MODELOS
from motor_interface import avaliar
from unittest.mock import Mock
from types import SimpleNamespace

class FakeAPI:
    def __init__(self):
        self.calls=[]
        self.models=[{'key':key, 'type':'decision' if name=='opendecider' else 'llm', 'quantization':{'name':'Q4_K_M'},'loaded_instances':[]} for name,key in MODELOS.items()]
    def __call__(self,path,data=None):
        self.calls.append((path,data))
        if path=='/models': return {'models':deepcopy(self.models)}
        if path=='/models/unload':
            for m in self.models:
                m['loaded_instances']=[i for i in m['loaded_instances'] if i['id']!=data['instance_id']]
            return {'instance_id':data['instance_id']}
        if path=='/models/load':
            m=next(m for m in self.models if m['key']==data['model'])
            m['loaded_instances']=[{'id':m['key'],'config':{'context_length':data['context_length']}}]
            return {'status':'loaded','instance_id':m['key']}
        raise AssertionError(path)
    def ativos(self): return [i for m in self.models for i in m['loaded_instances']]
    def mutacoes(self): return [p for p,d in self.calls if d is not None]

class TestGestor(unittest.TestCase):
    def test_ciclo_cinco_modelos(self):
        api=FakeAPI()
        for key in MODELOS.values():
            r=preparar_modelo(key,api=api)
            self.assertEqual(r['id_api'],key); self.assertEqual(len(api.ativos()),1)
            self.assertEqual(r['contexto'],4096); self.assertFalse(r['reutilizado'])
        self.assertEqual(api.mutacoes(),['/models/load']+['/models/unload','/models/load']*4)
    def test_reutilizacao(self):
        api=FakeAPI(); key=MODELOS['qwen']; preparar_modelo(key,api=api); api.calls.clear()
        self.assertTrue(preparar_modelo(key,api=api)['reutilizado']); self.assertEqual(api.mutacoes(),[])
    def test_contexto_errado(self):
        api=FakeAPI(); key=MODELOS['qwen']; preparar_modelo(key,api=api); api.ativos()[0]['config']['context_length']=8192; api.calls.clear()
        self.assertEqual(preparar_modelo(key,api=api)['contexto'],4096); self.assertEqual(api.mutacoes(),['/models/unload','/models/load'])
    def test_ausente(self):
        api=FakeAPI(); preparar_modelo(MODELOS['qwen'],api=api); api.models.pop(0); api.calls.clear()
        with self.assertRaisesRegex(RuntimeError,'não identificado'): preparar_modelo(MODELOS['opendecider'],api=api)
        self.assertEqual(api.mutacoes(),[])
    def test_quantizacao_errada(self):
        api=FakeAPI(); api.models[0]['quantization']['name']='Q8_0'
        with self.assertRaisesRegex(RuntimeError,'Q4_K_M'): preparar_modelo(MODELOS['opendecider'],api=api)
        self.assertEqual(api.mutacoes(),[])
    def test_outro_projeto(self):
        api=FakeAPI(); api.models.append({'key':'outro','loaded_instances':[{'id':'outro'}]})
        with self.assertRaisesRegex(RuntimeError,'fora do FactCheck'): preparar_modelo(MODELOS['qwen'],api=api)
        self.assertEqual(api.mutacoes(),[])
    def test_descarga_nao_confirmada(self):
        api=FakeAPI(); preparar_modelo(MODELOS['qwen'],api=api)
        def falha(path,data=None):
            if path=='/models/unload': return {'instance_id':'diferente'}
            return api(path,data)
        api.calls.clear()
        with self.assertRaisesRegex(RuntimeError,'não confirmou a descarga'): preparar_modelo(MODELOS['gemma'],api=falha)
        self.assertNotIn('/models/load',api.mutacoes())
    def test_id_real_diferente(self):
        api=FakeAPI(); api.models[0]['key']='publisher/opendecider-small'; info=preparar_modelo(MODELOS['opendecider'],api=api)
        engine=Mock(); engine.system_one.return_value={'answers':{'verificacao':{'choice':'SUPORTADA','probabilities':{}}}}
        r=avaliar('OpenDecider-small','texto','afirmacao',ids=[info['id_api']],id_modelo=info['id_api'],engine=engine)
        self.assertEqual(r['id_api'],'publisher/opendecider-small'); self.assertEqual(r['classe'],'SUPORTADA')
    def test_inventario_invalido(self):
        with self.assertRaisesRegex(RuntimeError,'incompleto'): preparar_modelo(MODELOS['qwen'],api=lambda *a:{'models':[{'key':'qwen'}]})
    def test_ambiguo(self):
        api=FakeAPI(); api.models.append({'key':'outro/qwen3-4b-2507','quantization':{'name':'Q4_K_M'},'loaded_instances':[]})
        with self.assertRaisesRegex(RuntimeError,'inequivocamente'): preparar_modelo(MODELOS['qwen'],api=api)
        self.assertEqual(api.mutacoes(),[])
if __name__=='__main__': unittest.main(verbosity=2)
