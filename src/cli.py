"""Linha de comando do ARA 447 Ponteiro."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from grafico import gerar_svg
from ponteiro import auditar_pasta, demonstracao
from web import PORTA_PADRAO, servir

AJUDA = """ARA 447 Ponteiro — cada ponteiro, sob a lupa.
Auditor heurístico local de código nativo (C, C++, Rust):
ponteiros sem checagem, unsafe, FFI sem fronteira segura e casts
perigosos. Só lê texto: nunca compila nem executa o código auditado.

Uso:
  bin/ara447 demo              demonstração embutida (fontes falsas)
  bin/ara447 scan <pasta>      audita uma pasta (ou um arquivo)
  bin/ara447 scan <pasta> --json   relatório em JSON
  bin/ara447 serve [porta]     interface web em 127.0.0.1 (padrão 4470)
  bin/ara447 grafico [saida]   grava o SVG da demonstração
  bin/ara447 help              esta ajuda

Tudo roda nesta máquina: sem contas, sem telemetria, sem rede externa.
Heurística de leitura — falsos positivos e negativos acontecem.
"""

SELO = {"alta": "ALTA ", "media": "MEDIA", "baixa": "BAIXA"}


def _imprimir(relatorio, titulo):
    sev = relatorio["por_severidade"]
    print(titulo)
    print(f"arquivos analisados: {relatorio['arquivos_analisados']} "
          f"({relatorio['linhas_analisadas']} linhas)")
    print(f"achados: {relatorio['total']} "
          f"(alta {sev['alta']}, média {sev['media']}, baixa {sev['baixa']})")
    print(f"risco: {relatorio['risco']}/100 — {relatorio['veredito']}")
    if relatorio["achados"]:
        print()
        for a in relatorio["achados"]:
            onde = f"{a['arquivo']}:{a['linha']}"
            print(f"[{SELO[a['severidade']]}] {onde:<28} "
                  f"{a['tipo']:<30} {a['explicacao']}")
    print()
    print("Heurística de leitura: confira cada achado sob a lupa antes "
          "de mexer no código.")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    comando = args[0] if args else "help"

    if comando in ("help", "--help", "-h"):
        print(AJUDA, end="")
        return 0

    if comando == "demo":
        if len(args) > 1:
            print("uso: bin/ara447 demo", file=sys.stderr)
            return 2
        _imprimir(demonstracao(),
                  "== ARA 447 Ponteiro — demonstração com fontes falsas ==")
        return 0

    if comando == "scan":
        resto = args[1:]
        quer_json = "--json" in resto
        resto = [a for a in resto if a != "--json"]
        if len(resto) != 1:
            print("uso: bin/ara447 scan <pasta> [--json]", file=sys.stderr)
            return 2
        try:
            relatorio = auditar_pasta(resto[0])
        except ValueError as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 2
        if quer_json:
            print(json.dumps(relatorio, ensure_ascii=False, indent=2))
        else:
            _imprimir(relatorio, f"== ARA 447 Ponteiro — {resto[0]} ==")
        return 0

    if comando == "serve":
        porta = PORTA_PADRAO
        if len(args) > 2:
            print("uso: bin/ara447 serve [porta]", file=sys.stderr)
            return 2
        if len(args) == 2:
            try:
                porta = int(args[1])
            except ValueError:
                print("erro: porta deve ser um número", file=sys.stderr)
                return 2
            if not 1 <= porta <= 65535:
                print("erro: porta fora do intervalo 1–65535", file=sys.stderr)
                return 2
        servir(porta)
        return 0

    if comando == "grafico":
        if len(args) > 2:
            print("uso: bin/ara447 grafico [saida.svg]", file=sys.stderr)
            return 2
        destino = Path(args[1]) if len(args) == 2 else \
            Path(__file__).resolve().parent.parent / "assets" / "grafico.svg"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(gerar_svg(), encoding="utf-8")
        print(f"gráfico gravado em {destino}")
        return 0

    print(f"comando desconhecido: {comando}\n", file=sys.stderr)
    print(AJUDA, end="", file=sys.stderr)
    return 2
