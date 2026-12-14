"""Gera assets/print.png e assets/demo.gif (820x460) com PIL.

Mesma cena da interface: relógio de bolso aberto sobre a bancada de
madeira, tampa gravada, engrenagens visíveis, ponteiros como agulhas
e a ficha de serviço com uma lupa sobre cada achado.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
LARGURA, ALTURA = 820, 460

FONTES = {
    "serif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "serif-bold": "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "sans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "sans-bold": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "mono": "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
}


def fonte(nome, tamanho):
    try:
        return ImageFont.truetype(FONTES[nome], tamanho)
    except OSError:
        return ImageFont.load_default()


ACHADOS = [
    ("alta", "ffi-sem-fronteira", "src/fronteira.rs:3"),
    ("alta", "unsafe-sem-justificativa", "src/fronteira.rs:9"),
    ("alta", "transmute", "src/fronteira.rs:18"),
    ("alta", "funcao-perigosa", "src/motor.c:6"),
    ("alta", "uso-apos-free", "src/motor.c:23"),
    ("media", "deref-sem-checagem", "src/motor.c:11"),
    ("alta", "reinterpret-cast", "src/ponte.cpp:4"),
]
CORES = {"alta": (166, 58, 46), "media": (176, 111, 30), "baixa": (93, 122, 82)}
ROMANOS = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII",
           "IX", "X", "XI"]


def bancada(d):
    for x in range(0, LARGURA, 118):
        tom = 92 if (x // 118) % 2 == 0 else 84
        d.rectangle([x, 0, x + 118, ALTURA], fill=(tom, int(tom * 0.66), 38))
        d.line([x, 0, x, ALTURA], fill=(58, 38, 20), width=3)
    for y in range(14, ALTURA, 26):
        d.line([0, y, LARGURA, y], fill=(74, 50, 28), width=1)


def engrenagem(d, cx, cy, raio, dentes, giro, cor):
    pontos = []
    for i in range(dentes * 2):
        ang = math.radians(giro + i * 180 / dentes)
        r = raio if i % 2 == 0 else raio * 0.82
        pontos.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pontos, fill=cor, outline=(94, 74, 30), width=2)
    ri = raio * 0.64
    d.ellipse([cx - ri, cy - ri, cx + ri, cy + ri],
              fill=(233, 220, 186), outline=(94, 74, 30), width=2)
    for i in range(4):
        ang = math.radians(giro + i * 45)
        d.line([cx - ri * math.cos(ang), cy - ri * math.sin(ang),
                cx + ri * math.cos(ang), cy + ri * math.sin(ang)],
               fill=(94, 74, 30), width=3)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5],
              fill=(138, 109, 47), outline=(74, 58, 28), width=2)


def tampa(d, cx, cy, raio, abertura):
    # abertura 0..1 achata a tampa, como se estivesse abrindo na dobradiça
    rx = max(14, raio * (0.18 + 0.82 * abertura))
    d.ellipse([cx - rx, cy - raio, cx + rx, cy + raio],
              fill=(201, 164, 78), outline=(94, 74, 30), width=3)
    d.ellipse([cx - rx * 0.88, cy - raio * 0.88, cx + rx * 0.88, cy + raio * 0.88],
              outline=(138, 109, 47), width=2)
    d.ellipse([cx - rx * 0.62, cy - raio * 0.62, cx + rx * 0.62, cy + raio * 0.62],
              outline=(138, 109, 47), width=2)
    if abertura > 0.55:
        texto = "ARA 447 · PONTEIRO"
        f = fonte("serif", 11)
        d.text((cx, cy - raio * 0.70), texto, font=f, fill=(94, 74, 30),
               anchor="mm")
        d.text((cx, cy + 4), "P", font=fonte("serif", 64),
               fill=(94, 74, 30), anchor="mm")
        d.text((cx, cy + raio * 0.68), "ALLYXZS · MMXXVI",
               font=fonte("serif", 10), fill=(94, 74, 30), anchor="mm")


def relogio(d, cx, cy, raio, risco, giro):
    # argola e coroa
    d.ellipse([cx - 17, cy - raio - 52, cx + 17, cy - raio - 18],
              outline=(180, 142, 62), width=7)
    d.rounded_rectangle([cx - 15, cy - raio - 22, cx + 15, cy - raio - 2],
                        radius=4, fill=(201, 164, 78), outline=(94, 74, 30), width=2)
    for dx in range(-9, 12, 6):
        d.line([cx + dx, cy - raio - 22, cx + dx, cy - raio - 2],
               fill=(94, 74, 30), width=2)
    # caixa e mostrador
    d.ellipse([cx - raio, cy - raio, cx + raio, cy + raio],
              fill=(201, 164, 78), outline=(94, 74, 30), width=3)
    r = raio - 12
    d.ellipse([cx - r, cy - r, cx + r, cy + r],
              fill=(250, 241, 214), outline=(138, 109, 47), width=2)
    engrenagem(d, cx - r * 0.40, cy - r * 0.38, 26, 12, giro, (201, 164, 78))
    engrenagem(d, cx + r * 0.42, cy - r * 0.40, 20, 10, -giro * 1.4, (176, 138, 62))
    engrenagem(d, cx + r * 0.38, cy + r * 0.42, 23, 11, giro * 0.8, (212, 178, 99))
    engrenagem(d, cx - r * 0.42, cy + r * 0.40, 17, 9, -giro, (168, 127, 52))
    for i in range(60):
        ang = math.radians(i * 6)
        r1 = r * 0.88 if i % 5 == 0 else r * 0.93
        d.line([cx + r1 * math.sin(ang), cy - r1 * math.cos(ang),
                cx + r * 0.98 * math.sin(ang), cy - r * 0.98 * math.cos(ang)],
               fill=(74, 58, 28), width=3 if i % 5 == 0 else 1)
    for i, numero in enumerate(ROMANOS):
        ang = math.radians(i * 30)
        d.text((cx + r * 0.76 * math.sin(ang), cy - r * 0.76 * math.cos(ang)),
               numero, font=fonte("serif", 15), fill=(58, 44, 20), anchor="mm")
    d.text((cx, cy - r * 0.17), "PONTEIRO", font=fonte("serif", 12),
           fill=(107, 85, 39), anchor="mm")
    d.text((cx, cy + r * 0.23), "ARA 447", font=fonte("serif", 10),
           fill=(107, 85, 39), anchor="mm")

    def mao(angulo_graus, comprimento, largura, cor):
        ang = math.radians(angulo_graus)
        ponta = (cx + comprimento * math.sin(ang), cy - comprimento * math.cos(ang))
        base_e = (cx - largura * math.cos(ang), cy - largura * math.sin(ang))
        base_d = (cx + largura * math.cos(ang), cy + largura * math.sin(ang))
        d.polygon([base_e, ponta, base_d], fill=cor)

    mao(-60 + risco * 1.2, r * 0.46, 7, (46, 36, 16))   # horas
    mao(-120 + risco * 2.4, r * 0.78, 5, (46, 36, 16))  # minutos = risco
    ang = math.radians(risco * 3.6)                       # segundos
    d.line([cx - r * 0.18 * math.sin(ang), cy + r * 0.18 * math.cos(ang),
            cx + r * 0.84 * math.sin(ang), cy - r * 0.84 * math.cos(ang)],
           fill=(166, 58, 46), width=2)
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7],
              fill=(201, 164, 78), outline=(74, 58, 28), width=2)


def ficha(d, risco, mostrar):
    x0, y0, x1, y1 = 468, 34, 792, 426
    d.rounded_rectangle([x0 + 5, y0 + 7, x1 + 5, y1 + 7], radius=5,
                        fill=(40, 26, 12))
    d.rounded_rectangle([x0, y0, x1, y1], radius=5,
                        fill=(247, 239, 218), outline=(201, 171, 99), width=2)
    d.rectangle([x0 + 8, y0 + 8, x1 - 8, y1 - 8], outline=(216, 192, 138), width=1)
    d.text(((x0 + x1) / 2, y0 + 30), "FICHA DE SERVIÇO",
           font=fonte("serif-bold", 17), fill=(46, 36, 16), anchor="mm")
    d.text(((x0 + x1) / 2, y0 + 54),
           f"risco {risco}/100 — ponteiro solto" if risco >= 40 else
           f"risco {risco}/100 — examinando…",
           font=fonte("serif", 13), fill=(107, 85, 39), anchor="mm")
    y = y0 + 82
    for severidade, tipo, onde in ACHADOS[:mostrar]:
        cor = CORES[severidade]
        # lupa do relojoeiro sobre o achado
        d.line([x0 + 40, y + 16, x0 + 54, y + 30], fill=(91, 61, 34), width=6)
        d.ellipse([x0 + 18, y - 4, x0 + 46, y + 24],
                  fill=(214, 232, 236), outline=(125, 97, 39), width=4)
        d.text((x0 + 32, y + 10), "!" if severidade == "alta" else "~",
               font=fonte("serif-bold", 16), fill=cor, anchor="mm")
        d.text((x0 + 62, y + 2), tipo, font=fonte("mono", 13),
               fill=(46, 36, 16), anchor="lm")
        d.text((x0 + 62, y + 19), onde, font=fonte("mono", 11),
               fill=(107, 85, 39), anchor="lm")
        y += 42
    d.text(((x0 + x1) / 2, y1 - 22),
           "25 achados · 17 alta · 6 média · 2 baixa",
           font=fonte("sans", 12), fill=(107, 85, 39), anchor="mm")


def quadro(risco, abertura, mostrar, giro):
    img = Image.new("RGB", (LARGURA, ALTURA), (92, 61, 38))
    d = ImageDraw.Draw(img)
    bancada(d)
    d.text((24, 24), "ARA 447 · PONTEIRO", font=fonte("serif-bold", 19),
           fill=(243, 227, 186))
    d.text((24, 50), "Cada ponteiro, sob a lupa.", font=fonte("serif", 14),
           fill=(232, 217, 176))
    tampa(d, 108, 258, 98, abertura)
    # dobradiça
    for dy in range(-30, 34, 12):
        d.rounded_rectangle([192, 258 + dy, 206, 258 + dy + 9], radius=3,
                            fill=(201, 164, 78), outline=(94, 74, 30))
    relogio(d, 328, 258, 134, risco, giro)
    ficha(d, risco, mostrar)
    return img


def main():
    assets = RAIZ / "assets"
    assets.mkdir(exist_ok=True)
    quadro(100, 1.0, len(ACHADOS), 24).save(assets / "print.png")
    quadros = []
    total = 20
    for i in range(total):
        fracao = i / (total - 1)
        risco = round(100 * fracao)
        abertura = min(1.0, i / 5)
        mostrar = max(0, min(len(ACHADOS), round(len(ACHADOS) * fracao)))
        quadros.append(quadro(risco, abertura, mostrar, i * 9))
    quadros[0].save(assets / "demo.gif", save_all=True,
                    append_images=quadros[1:], duration=120, loop=0,
                    optimize=True)
    print("print.png e demo.gif gerados em", assets)


if __name__ == "__main__":
    main()
