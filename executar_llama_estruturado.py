#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FactCheck Civil - Llama 3.1 8B com JSON Schema no LM Studio.

Esta é uma execução EXPERIMENTAL SEPARADA, com saída estruturada.
Não sobrescreve nem completa o CSV da avaliação original (factcheck-v1.0).
Não recebe categorias, rótulos humanos nem decisões anteriores.

Colocar junto de executar_factcheck_corrigido_llama.py na pasta
FactCheckCivil_Execucao_240, que deve conter dados/ e resultados/.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:
    import executar_factcheck_corrigido_llama as base
except ImportError:
    raise SystemExit(
        "ERRO: coloca executar_llama_estruturado.py na MESMA pasta de "
        "executar_factcheck_corrigido_llama.py (sem mudar o nome do ficheiro existente)."
    )

# Preserva as regras de decisão; muda somente o formato de resposta.
FORMATO = (
    "Devolve uma única classificação para a afirmação. "
    "Respeita o esquema JSON indicado na API: objeto com campo 'classe', "
    "cujo valor é SUPORTADA, CONTRADITA ou NAO_CONCLUIVEL. "
    "Não geres chamadas de funções nem explicações."
)
VERSAO = "factcheck-v1.1-jsonschema"
MODELO_ID = "meta-llama-3.1-8b-instruct"
ESQUEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "factcheck_classificacao",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "classe": {"type": "string", "enum": list(base.CLASSES)},
            },
            "required": ["classe"],
            "additionalProperties": False,
        },
    },
}


def saida(modo: str) -> Path:
    pasta = base.SAIDA / ("piloto_estruturado" if modo == "piloto" else "avaliacao_estruturada")
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta / "resultados_llama.csv"


def interpretar_resposta(bruto: str) -> str:
    """Só aceita JSON com exatamente um campo classe e uma etiqueta conhecida."""
    try:
        objeto = json.loads(bruto)
    except (json.JSONDecodeError, TypeError):
        return ""
    if not isinstance(objeto, dict) or set(objeto) != {"classe"}:
        return ""
    classe = objeto["classe"]
    return classe if isinstance(classe, str) and classe in base.CLASSES else ""


def executar(args) -> int:
    itens = base.ler_entradas(args.modo)
    disponiveis = base.listar_modelos()
    modelo_id = args.id_modelo or MODELO_ID
    if modelo_id not in disponiveis:
        raise RuntimeError(
            f"O Llama com ID '{modelo_id}' não aparece no servidor. "
            f"IDs disponíveis: {disponiveis}. Confirma READY no LM Studio."
        )
    caminho = saida(args.modo)
    registos = base.ler_resultados(caminho)
    for r in registos.values():
        if r["versao_prompt"] != VERSAO or r["modelo_id_api_confirmado"] != modelo_id:
            raise RuntimeError("O CSV já existe, mas pertence a uma configuração diferente. Não o mistures.")
        try:
            cfg_ant = json.loads(r["configuracao_modelo"])
        except (ValueError, TypeError):
            raise RuntimeError("Metadados de configuração inválidos no CSV existente")
        if (cfg_ant.get("quantizacao_registada") != args.quantizacao or
                cfg_ant.get("contexto_registado") != args.contexto):
            raise RuntimeError("O CSV anterior usou outros valores de quantização/contexto")

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("Instala a biblioteca openai no .venv do projeto") from exc
    cliente = OpenAI(base_url=base.BASE + "/v1", api_key="lm-studio", timeout=args.timeout, max_retries=0)
    instrucoes_completas = base.INSTRUCOES + " " + FORMATO
    configuracao = {
        "backend": "openai-chat-completions-lmstudio-jsonschema",
        "prompt_versao": VERSAO,
        "sha256_instrucoes": base.sha(instrucoes_completas),
        "temperatura": 0,
        "max_tokens": 90,
        "formato_resposta": "json_schema:classe(enum)",
        "quantizacao_registada": args.quantizacao,
        "contexto_registado": args.contexto,
        "nota": "Formato estruturado: nova condição experimental, não mesclar com factcheck-v1.0."
    }
    print(f"\nLlama com saída estruturada | {args.modo.upper()} | {modelo_id}")
    print("Separado dos resultados originais. Não são enviadas respostas de referência.")
    print(f"Casos: {len(itens)} | CSV: {caminho}", flush=True)
    novos = 0
    for n, item in enumerate(itens, 1):
        ident = item["id_afirmacao"]
        texto_hash = base.sha(item["texto_certidao"])
        entrada_hash = base.sha(base.construir_estado(item))
        antigo = registos.get(ident)
        if antigo and antigo["sha256_entrada"] != entrada_hash:
            raise RuntimeError(f"Dados de {ident} mudaram desde a execução anterior")
        if antigo and antigo["estado_execucao"] == "OK":
            continue
        if args.limite and novos >= args.limite:
            break
        print(f"[{n:03d}/{len(itens)}] {ident} ({item['documento_id']}) ...", end=" ", flush=True)
        inicio = time.perf_counter()
        bruto = ""
        classe = ""
        erro = ""
        try:
            resposta = cliente.chat.completions.create(
                model=modelo_id,
                messages=[
                    {"role": "system", "content": instrucoes_completas},
                    {"role": "user", "content": base.construir_estado(item)},
                ],
                response_format=ESQUEMA,
                temperature=0,
                max_tokens=90,
            )
            bruto = resposta.choices[0].message.content or ""
            classe = interpretar_resposta(bruto)
            status = "OK" if classe else "RESPOSTA_INVALIDA"
        except Exception as exc:
            status = "ERRO"
            erro = f"{type(exc).__name__}: {exc}"[:1500]
        duracao = round((time.perf_counter() - inicio) * 1000, 1)
        r = dict.fromkeys(base.COLUNAS, "")
        r.update({
            "id_afirmacao": ident,
            "documento_id": item["documento_id"],
            "modelo": "llama",
            "modelo_id_api_confirmado": modelo_id,
            "classe_predita": classe,
            "resposta_bruta": bruto,
            "duracao_ms": duracao,
            "estado_execucao": status,
            "erro": erro,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "configuracao_modelo": json.dumps(configuracao, ensure_ascii=False, sort_keys=True),
            "sha256_texto_certidao": texto_hash,
            "sha256_entrada": entrada_hash,
            "versao_prompt": VERSAO,
        })
        registos[ident] = r
        base.guardar_atomico(caminho, registos)
        novos += 1
        print(f"{status} ({classe or 'sem classe'}), {duracao:.0f} ms", flush=True)
        if status != "OK":
            print("Resposta bruta:", bruto[:350] if bruto else "(vazia)")
            if erro:
                print("Detalhes do erro:", erro)
            print("Paragem de segurança; verifica a falha antes de continuar.")
            return 2
    counts = Counter(r["estado_execucao"] for r in registos.values())
    print(f"\nNovos pedidos: {novos}. Estado acumulado: {dict(counts)}")
    print("Resultados em:", caminho)
    if args.modo == "avaliacao":
        print("Atenção: não calcular acurácia sem classificação humana independente.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Teste do Llama com saída estruturada, sem alterar resultados antigos.")
    parser.add_argument("--modo", choices=("piloto", "avaliacao"), required=True)
    parser.add_argument("--quantizacao", default="Q4_K_M")
    parser.add_argument("--contexto", default="4096")
    parser.add_argument("--id-modelo", default="")
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--limite", type=int, default=0, help="Máximo de novos pedidos; 0 significa sem limite")
    args = parser.parse_args()
    if args.limite < 0:
        parser.error("--limite deve ser >= 0")
    try:
        return executar(args)
    except (RuntimeError, OSError, ValueError) as exc:
        print("ERRO:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
