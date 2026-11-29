import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import pymupdf
from pdf_io import extrair_pdf
from motor_interface import avaliar, ROTULOS, base, llama

class Testes(unittest.TestCase):
    def pdf(self, text):
        with pymupdf.open() as doc:
            page=doc.new_page()
            if text: page.insert_text((40,40),text)
            return doc.tobytes()
    def test_texto(self):
        text='Certidao de nascimento: Ana Silva nasceu em Recife, Pernambuco.'
        r=extrair_pdf(self.pdf(text)); self.assertEqual(r['texto'],text+'\n'); self.assertEqual(r['paginas'],1); self.assertTrue(r['preview'].startswith(b'\x89PNG'))
    def test_sem_texto(self):
        with self.assertRaisesRegex(ValueError,'OCR'): extrair_pdf(self.pdf(''))
    def test_invalido(self):
        with self.assertRaises(ValueError): extrair_pdf(b'not a pdf')
    def test_modelos(self):
        for rotulo,chave in ROTULOS.items():
            ident=base.MODELOS[chave]
            with self.subTest(modelo=rotulo):
                cliente=Mock(); engine=Mock()
                raw='{"classe":"CONTRADITA"}' if chave=='llama' else 'CONTRADITA'
                cliente.chat.completions.create.return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=raw))])
                engine.system_one.return_value={'answers':{'verificacao':{'choice':'CONTRADITA','probabilities':{'SUPORTADA':0.1,'CONTRADITA':0.8,'NAO_CONCLUIVEL':0.1}}}}
                r=avaliar(rotulo,'Texto original.','Afirmação.',ids=[ident],cliente=cliente,engine=engine)
                self.assertEqual(r['classe'],'CONTRADITA'); self.assertEqual(r['estado'],'OK'); self.assertEqual(r['id_api'],ident)
                if chave=='opendecider':
                    self.assertEqual(r['probabilidades']['CONTRADITA'],0.8); engine.system_one.assert_called_once()
                    self.assertEqual(engine.system_one.call_args.args[0],base.construir_estado({'texto_certidao':'Texto original.','afirmacao':'Afirmação.'}))
                else:
                    self.assertFalse(r['probabilidades']); cliente.chat.completions.create.assert_called_once()
                    params=cliente.chat.completions.create.call_args.kwargs
                    self.assertEqual(params['model'],ident); self.assertEqual(params['temperature'],0); self.assertEqual(params['max_tokens'],90)
                    self.assertEqual(params['messages'][1]['content'],base.construir_estado({'texto_certidao':'Texto original.','afirmacao':'Afirmação.'}))
                    if chave=='llama': self.assertEqual(params['response_format'],llama.ESQUEMA)
                    else: self.assertNotIn('response_format',params)
    def test_resposta_invalida(self):
        cliente=Mock(); cliente.chat.completions.create.return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"name":"verificar_afirmacao","parameters":{}}'))])
        r=avaliar('Llama 3.1 8B','Texto','Afirmação',ids=[base.MODELOS['llama']],cliente=cliente)
        self.assertEqual(r['estado'],'RESPOSTA_INVALIDA'); self.assertEqual(r['classe'],'')
    def test_id_errado(self):
        with self.assertRaises(RuntimeError): avaliar('Qwen3-4B','Texto','Afirmação',ids=[base.MODELOS['llama']])
if __name__=='__main__': unittest.main(verbosity=2)
