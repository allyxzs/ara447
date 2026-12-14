"""Gráfico SVG determinístico dos achados da demonstração.

Gerado só a partir de ``demonstracao()``: rodar ``bin/ara447 grafico``
tem de reproduzir ``assets/grafico.svg`` byte a byte (a CI confere).
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from ponteiro import REGRAS, demonstracao

CORES = {"alta": "#a63a2e", "media": "#c07f2a", "baixa": "#5d7a52"}


def gerar_svg() -> str:
    relatorio = demonstracao()
    por_tipo = relatorio["por_tipo"]
    # maior primeiro; desempate alfabético, para ser determinístico
    itens = sorted(por_tipo.items(), key=lambda kv: (-kv[1], kv[0]))
    largura, margem = 820, 300
    altura = 92 + len(itens) * 26 + 44
    maximo = max(por_tipo.values())
    area = largura - margem - 70

    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" '
        f'height="{altura}" viewBox="0 0 {largura} {altura}" '
        f'font-family="Georgia, \'Times New Roman\', serif">',
        f'<rect width="{largura}" height="{altura}" fill="#f4ead2"/>',
        f'<rect x="6" y="6" width="{largura - 12}" height="{altura - 12}" '
        f'fill="none" stroke="#8a6d2f" stroke-width="2"/>',
        f'<rect x="12" y="12" width="{largura - 24}" height="{altura - 24}" '
        f'fill="none" stroke="#c9ab63" stroke-width="1"/>',
        '<text x="410" y="42" text-anchor="middle" font-size="21" '
        'fill="#3a2c14" letter-spacing="2">ARA 447 PONTEIRO</text>',
        '<text x="410" y="66" text-anchor="middle" font-size="13" '
        'fill="#6b5527">achados da demonstração por tipo — '
        f'{relatorio["total"]} achados em {relatorio["arquivos_analisados"]} '
        f'arquivos, risco {relatorio["risco"]}/100</text>',
    ]
    y = 92
    for tipo, quantidade in itens:
        severidade = REGRAS[tipo][0]
        barra = max(8, round(area * quantidade / maximo))
        partes.append(
            f'<text x="{margem - 12}" y="{y + 14}" text-anchor="end" '
            f'font-size="13" fill="#3a2c14">{escape(tipo)}</text>')
        partes.append(
            f'<rect x="{margem}" y="{y}" width="{barra}" height="17" '
            f'rx="3" fill="{CORES[severidade]}"/>')
        partes.append(
            f'<text x="{margem + barra + 8}" y="{y + 14}" font-size="13" '
            f'fill="#3a2c14">{quantidade}</text>')
        y += 26
    partes.append(
        f'<text x="410" y="{altura - 20}" text-anchor="middle" '
        'font-size="12" fill="#6b5527">vermelho = alta · ocre = média · '
        'verde = baixa — heurística de leitura, sem compilar nada</text>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"
