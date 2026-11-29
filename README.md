# FactCheck Civil — Prova de Conceito (versão final, 2026)

PoC acadêmica de apoio à verificação de afirmações em certidões de nascimento sintéticas. Recebe PDF com texto extraível e afirmação livre; classifica como `SUPORTADA`, `CONTRADITA` ou `NAO_CONCLUIVEL` e apresenta o nível experimental de confiança baseado no desempenho histórico por modelo e classe prevista. **Não verifica autenticidade jurídica e não substitui revisão humana.**

## Implementação e componentes

- **Interface:** `app.py`, Streamlit, histórico de sessão, exportação CSV e mensagens de erro.
- **PDF:** `pdf_io.py`, extração com PyMuPDF (sem OCR).
- **Inferência:** `motor_interface.py`, `executar_factcheck_corrigido_llama.py`, `executar_llama_estruturado.py`.
- **Gestão dos modelos:** `gestor_modelos.py`, LM Studio API nativa `GET /api/v1/models`, `POST /api/v1/models/load|unload`, com bloqueio entre sessões.
- **Confiança histórica:** `fiabilidade.py`, `metricas.json` e arquivos na pasta `analise/`.
- **Testes:** `testes_*.py` (28 testes automatizados com dependências simuladas).
- **Reprodução estatística:** `dados/avaliacao_anonimizada_1200.csv` e `scripts/verificar_metricas.py`.

## Requisitos

- Windows com **Python 3.10+** (PoC originalmente executada com Python 3.13), PowerShell e recursos suficientes para modelos 4B–8B Q4_K_M (a disponibilidade depende do hardware).
- **LM Studio 0.4.0+**, com servidor ligado a `http://localhost:1234`.
- Modelos GGUF descarregados **pelo próprio utilizador** no LM Studio, em quantização `Q4_K_M` e contexto `4096`:
  - `opendecider-small` (OpenDecider-small 4B)
  - `qwen/qwen3-4b-2507` (Qwen3-4B)
  - `llama-3.1-8b-instruct` (Llama 3.1 8B)
  - `gemma-3-4b-it` (Gemma 3 4B)
  - `mistral-7b-instruct-v0.3` (Mistral 7B)
- Pacotes Python conforme `requirements.txt`. A versão exata de todas as bibliotecas/modelos utilizada em 2026 não foi integralmente preservada; compatibilidade com novas versões **não é garantida**. Recomenda-se registrar `python -m pip freeze` ao instalar.

## Instalação e execução — Windows PowerShell

```powershell
cd "$HOME\FactCheckCivil_PoC_Repositorio"
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Antes de iniciar a aplicação, abra **LM Studio > Developer/Local Server**, ative o servidor na porta `1234` e confirme que os cinco modelos GGUF estão disponíveis. Os pesos não acompanham este repositório, por tamanho e licenças próprias. Depois:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Acesse `http://localhost:8501`. A aplicação faz a troca automática de modelos compatíveis, quando o inventário do LM Studio permite confirmar seus identificadores, contexto e quantização. A execução é local e os modelos não precisam estar todos carregados ao mesmo tempo.

**Teste demonstrativo:** use `dados/exemplo_ficticio.pdf` e as afirmações em `dados/afirmacoes_exemplo.csv`. Os rótulos esperados são didáticos; o modelo pode errar.

## Testes e reprodução de métricas

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe scriptserificar_metricas.py
```

Na revisão final, foram executados 28 testes automatizados, todos aprovados. Estes testes usam simulações do serviço de modelos e **não equivalem** a uma nova avaliação integrada com inferência real no computador de terceiros.

O arquivo anônimo disponibiliza as 1.200 decisões avaliadas (240 afirmações x 5 modelos). O script reproduz as matrizes de confusão, accuracy e macro-F1. Os documentos completos e seus nomes/identificadores não são publicados; portanto, **reexecutar integralmente os experimentos de inferência exige acesso autorizado ao corpus sintético original**. O script `analise_limiares.py` requer os dois arquivos de entrada indicados em seu cabeçalho e as dependências em `requirements-analise.txt`; foi preservado como material metodológico, mas os arquivos de entrada íntegros não integram este repositório público.

## Limites de confiança

Precisão observada por classe prevista: `k/n`; limite de Wilson bilateral 95% e bootstrap por documento (20.000 replicações). Adota-se o menor limite inferior. Exigem-se pelo menos 30 documentos distintos e correspondência com a configuração experimental (`Q4_K_M`, contexto `4096`, ID e versão do prompt). Níveis exploratórios: elevada >=90%; moderada >=75%; reduzida <75%; não determinada com dados/configuração insuficientes.

Os percentuais não são probabilidades calibradas da correção de uma resposta individual, e os limites não oferecem garantia de cobertura formal para a regra combinada.

## Privacidade, segurança e uso público

- Uso de demonstração com documentos **sintéticos**; não submeta documentos reais nem informações pessoais sem avaliação de risco, base legal e controles adequados.
- A interface não possui autenticação, autorização, política formal de retenção nem testes de carga/segurança. **Não publicar diretamente na internet para uso com registros reais.**
- Acesso por Cloudflare Quick Tunnel ou Tailscale Funnel foi explorado apenas como demonstração temporária, **não faz parte da arquitetura permanente nem garante disponibilidade**.
- Dados da sessão e CSV exportados podem conter informações sensíveis quando alimentados por usuários.
- Não há OCR para PDFs escaneados; não verifica autenticidade, validade legal ou assinatura digital.

## Conteúdo do repositório

`app.py`, módulos Python, `metricas.json`, `analise/`, `dados/` (sintéticos/anônimos), `scripts/`, testes, `.streamlit/config.toml`, requisitos e documentação. Informações complementares no relatório final entregue no Moodle.

## Referências técnicas

- [LM Studio REST API](https://lmstudio.ai/docs/developer/rest)
- [OpenDecider](https://github.com/manjunathshiva/opendecider)
- [Streamlit](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader)

**Autoria acadêmica:** João Carlos Correia de Vasconcelos Campos Cunha · UFSC · 2026.
