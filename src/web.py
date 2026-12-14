"""Interface web local do ARA 447 Ponteiro.

Um relógio de bolso aberto sobre a bancada de madeira do relojoeiro:
tampa gravada à esquerda, engrenagens à mostra no mostrador, ponteiros
como agulhas que apontam o risco e uma lupa sobre cada achado.
Só escuta em 127.0.0.1; fontes do sistema, sem CDN, sem rede externa.
"""

from __future__ import annotations

import json
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ponteiro import auditar_pasta, auditar_texto, demonstracao, _resumo

PORTA_PADRAO = 4470
LIMITE_CORPO = 262_144

ROMANOS = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII",
           "IX", "X", "XI"]


def _marcas():
    partes = []
    for i in range(60):
        ang = math.radians(i * 6)
        grande = i % 5 == 0
        r1, r2 = (118, 132) if grande else (125, 132)
        x1, y1 = 150 + r1 * math.sin(ang), 150 - r1 * math.cos(ang)
        x2, y2 = 150 + r2 * math.sin(ang), 150 - r2 * math.cos(ang)
        partes.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="#4a3a1c" stroke-width="{2.4 if grande else 1}"/>')
    for i, numero in enumerate(ROMANOS):
        ang = math.radians(i * 30)
        x, y = 150 + 102 * math.sin(ang), 150 - 102 * math.cos(ang) + 6
        partes.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
            f'font-family="Georgia, serif" font-size="17" '
            f'fill="#3a2c14">{numero}</text>')
    return "".join(partes)


def _engrenagem(cx, cy, raio, dentes, classe, cor):
    pontos = []
    for i in range(dentes * 2):
        ang = math.radians(i * 180 / dentes)
        r = raio if i % 2 == 0 else raio * 0.82
        pontos.append(f"{cx + r * math.cos(ang):.1f},{cy + r * math.sin(ang):.1f}")
    raios = []
    for i in range(4):
        ang = math.radians(i * 45)
        raios.append(
            f'<line x1="{cx - raio * 0.62 * math.cos(ang):.1f}" '
            f'y1="{cy - raio * 0.62 * math.sin(ang):.1f}" '
            f'x2="{cx + raio * 0.62 * math.cos(ang):.1f}" '
            f'y2="{cy + raio * 0.62 * math.sin(ang):.1f}" '
            f'stroke="#5e4a1e" stroke-width="3"/>')
    return (
        f'<g class="engrenagem {classe}" style="transform-origin:{cx}px {cy}px">'
        f'<polygon points="{" ".join(pontos)}" fill="{cor}" '
        f'stroke="#5e4a1e" stroke-width="1.6"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{raio * 0.66:.1f}" fill="#e9dcba" '
        f'stroke="#5e4a1e" stroke-width="1.4"/>{"".join(raios)}'
        f'<circle cx="{cx}" cy="{cy}" r="5" fill="#8a6d2f" '
        f'stroke="#4a3a1c" stroke-width="1.4"/></g>')


def _relogio_svg():
    return f'''<svg viewBox="0 0 300 360" role="img"
  aria-label="Relógio de bolso aberto, engrenagens visíveis e ponteiros como agulhas">
 <defs>
  <radialGradient id="latao" cx="38%" cy="32%">
   <stop offset="0%" stop-color="#e8cf8f"/><stop offset="55%" stop-color="#c9a44e"/>
   <stop offset="100%" stop-color="#8a6d2f"/>
  </radialGradient>
  <radialGradient id="mostrador" cx="45%" cy="40%">
   <stop offset="0%" stop-color="#fdf6e0"/><stop offset="100%" stop-color="#e6d5a8"/>
  </radialGradient>
 </defs>
 <path d="M150 6 C 96 30, 60 66, 44 118" fill="none" stroke="#7a5f28"
   stroke-width="3" stroke-dasharray="5 4"/>
 <circle cx="150" cy="26" r="17" fill="none" stroke="url(#latao)" stroke-width="7"/>
 <rect x="136" y="40" width="28" height="18" rx="4" fill="url(#latao)" stroke="#5e4a1e"/>
 <path d="M140 40 v18 M147 40 v18 M154 40 v18 M161 40 v18" stroke="#5e4a1e" stroke-width="1.6"/>
 <circle cx="150" cy="200" r="146" fill="url(#latao)" stroke="#5e4a1e" stroke-width="2"/>
 <circle cx="150" cy="200" r="136" fill="none" stroke="#e8cf8f" stroke-width="2"/>
 <g transform="translate(0 50)">
  <circle cx="150" cy="150" r="134" fill="url(#mostrador)" stroke="#8a6d2f" stroke-width="1.6"/>
  {_engrenagem(96, 104, 34, 12, "gira-lento", "#c9a44e")}
  {_engrenagem(204, 96, 25, 10, "gira-reverso", "#b08a3e")}
  {_engrenagem(198, 208, 29, 11, "gira-lento", "#d4b263")}
  {_engrenagem(92, 202, 21, 9, "gira-reverso", "#a87f34")}
  <circle cx="150" cy="150" r="86" fill="#fdf6e0" fill-opacity="0.55"/>
  {_marcas()}
  <text x="150" y="112" text-anchor="middle" font-family="Georgia, serif"
    font-size="13" letter-spacing="3" fill="#6b5527">PONTEIRO</text>
  <text x="150" y="196" text-anchor="middle" font-family="Georgia, serif"
    font-size="10" letter-spacing="2" fill="#6b5527">ARA 447 · ALLYXZS</text>
  <g id="mao-hora" style="transform-origin:150px 150px">
   <path d="M150 150 L143 104 L150 88 L157 104 Z" fill="#2e2410"/></g>
  <g id="mao-minuto" style="transform-origin:150px 150px">
   <path d="M150 162 L146 66 L150 44 L154 66 Z" fill="#2e2410"/></g>
  <g id="mao-segundo" style="transform-origin:150px 150px">
   <line x1="150" y1="176" x2="150" y2="38" stroke="#a63a2e" stroke-width="1.8"/>
   <circle cx="150" cy="168" r="5" fill="none" stroke="#a63a2e" stroke-width="1.8"/></g>
  <circle cx="150" cy="150" r="7" fill="url(#latao)" stroke="#4a3a1c" stroke-width="1.6"/>
 </g>
</svg>'''


def _tampa_svg():
    return '''<svg viewBox="0 0 260 260" role="img"
  aria-label="Tampa gravada do relógio, aberta na dobradiça">
 <defs>
  <radialGradient id="latao-tampa" cx="38%" cy="30%">
   <stop offset="0%" stop-color="#ecd494"/><stop offset="60%" stop-color="#c9a44e"/>
   <stop offset="100%" stop-color="#7d6127"/>
  </radialGradient>
  <path id="arco-gravado" d="M130 130 m -92 0 a 92 92 0 1 1 184 0 a 92 92 0 1 1 -184 0"/>
 </defs>
 <circle cx="130" cy="130" r="124" fill="url(#latao-tampa)" stroke="#5e4a1e" stroke-width="2"/>
 <circle cx="130" cy="130" r="112" fill="none" stroke="#8a6d2f" stroke-width="1.4"/>
 <circle cx="130" cy="130" r="78" fill="none" stroke="#8a6d2f" stroke-width="1.2"/>
 <circle cx="130" cy="130" r="70" fill="none" stroke="#a5823c" stroke-width="1"
   stroke-dasharray="2 5"/>
 <text font-family="Georgia, serif" font-size="14.5" letter-spacing="4" fill="#5e4a1e">
  <textPath href="#arco-gravado">ARA 447 · PONTEIRO · ALLYXZS · MMXXVI ·</textPath>
 </text>
 <text x="130" y="152" text-anchor="middle" font-family="Georgia, serif"
   font-size="76" fill="#5e4a1e">P</text>
 <path d="M74 176 q56 22 112 0" fill="none" stroke="#8a6d2f" stroke-width="1.6"/>
 <path d="M86 188 q44 16 88 0" fill="none" stroke="#a5823c" stroke-width="1.2"/>
</svg>'''


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 447 Ponteiro — cada ponteiro, sob a lupa</title>
<style>
:root{--tinta:#2e2410;--papel:#f7efda;--latao:#8a6d2f;--alta:#a63a2e;
--media:#b06f1e;--baixa:#5d7a52}
*{box-sizing:border-box}
body{margin:0;color:var(--tinta);
font-family:ui-sans-system,system-ui,"Segoe UI",sans-serif;
background:
 radial-gradient(1100px 520px at 50% -80px,rgba(255,214,140,.28),transparent 60%),
 repeating-linear-gradient(90deg,#5b3d22 0 118px,#52371e 118px 122px),
 repeating-linear-gradient(0deg,rgba(0,0,0,.14) 0 2px,transparent 2px 26px),
 linear-gradient(#66452a,#4c331c);
min-height:100vh;padding:22px 16px 40px}
.placa{max-width:1180px;margin:0 auto 16px;text-align:center;color:#f3e3ba;
text-shadow:0 1px 2px rgba(0,0,0,.55)}
.placa h1{font-family:Georgia,"Times New Roman",serif;font-size:30px;
letter-spacing:5px;margin:0;font-weight:600}
.placa p{margin:4px 0 0;font-family:Georgia,serif;font-style:italic;font-size:16px}
.bancada{max-width:1180px;margin:0 auto;display:grid;gap:18px;
grid-template-columns:minmax(430px,1.05fr) minmax(340px,.95fr);align-items:start}
@media(max-width:900px){.bancada{grid-template-columns:1fr}}
.estojo{position:relative;display:flex;align-items:center;justify-content:center;
padding:26px 8px 10px}
.tampa{width:238px;flex:none;margin-right:-58px;transform:rotate(-9deg);
filter:drop-shadow(6px 10px 10px rgba(0,0,0,.45));z-index:1}
.relogio{width:330px;flex:none;filter:drop-shadow(8px 14px 14px rgba(0,0,0,.5));z-index:2}
.dobradiça{position:absolute;left:47%;top:52%;width:14px;height:64px;border-radius:6px;
background:repeating-linear-gradient(0deg,#c9a44e 0 9px,#7d6127 9px 12px);
box-shadow:inset 0 0 0 1px #5e4a1e;z-index:3}
.engrenagem{animation:girar 26s linear infinite}
.gira-reverso{animation-direction:reverse;animation-duration:19s}
@keyframes girar{to{transform:rotate(360deg)}}
#mao-hora,#mao-minuto,#mao-segundo{transition:transform 1.1s cubic-bezier(.3,1.4,.5,1)}
@media(prefers-reduced-motion:reduce){.engrenagem{animation:none}
#mao-hora,#mao-minuto,#mao-segundo{transition:none}}
.leitura{text-align:center;color:#f3e3ba;margin-top:2px}
.leitura .risco{font-family:Georgia,serif;font-size:34px}
.leitura .veredito{font-family:Georgia,serif;font-style:italic;font-size:17px}
.ficha{background:linear-gradient(#fbf4df,#f1e4c4);border:1px solid #c9ab63;
border-radius:4px;box-shadow:0 14px 30px rgba(0,0,0,.45);padding:20px 22px;
position:relative}
.ficha::before{content:"";position:absolute;inset:7px;border:1px solid #d8c08a;
pointer-events:none}
.ficha h2{font-family:Georgia,serif;letter-spacing:2px;font-size:17px;margin:2px 0 4px;
text-align:center}
.ficha .sub{text-align:center;font-size:12.5px;color:#6b5527;margin:0 0 14px;
font-family:Georgia,serif;font-style:italic}
label{display:block;font-size:12.5px;letter-spacing:1px;text-transform:uppercase;
color:#6b5527;margin:12px 0 4px}
input,textarea{width:100%;font:inherit;font-size:14px;color:var(--tinta);
background:#fffaf0;border:1px solid #c9ab63;border-radius:3px;padding:8px 10px}
textarea{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12.5px;min-height:96px}
input:focus,textarea:focus,button:focus-visible{outline:2px solid var(--latao);outline-offset:1px}
.botoes{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
button{font:inherit;font-size:14px;cursor:pointer;border-radius:3px;padding:9px 14px;
border:1px solid #5e4a1e;background:linear-gradient(#e8cf8f,#c9a44e);color:#2e2410;
box-shadow:0 2px 0 #5e4a1e}
button:active{transform:translateY(1px);box-shadow:0 1px 0 #5e4a1e}
button.secundario{background:#f7efda}
.resumo{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 4px}
.selo{border:1px solid #c9ab63;border-radius:999px;padding:3px 11px;font-size:13px;
background:#fffaf0}
.selo b{font-family:Georgia,serif}
.selo.alta{border-color:var(--alta);color:var(--alta)}
.selo.media{border-color:var(--media);color:var(--media)}
.selo.baixa{border-color:var(--baixa);color:var(--baixa)}
.erro{color:var(--alta);font-size:14px;min-height:20px;margin:10px 0 0}
.achados{max-width:1180px;margin:18px auto 0;display:grid;gap:12px;
grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}
.achado{background:linear-gradient(#fbf4df,#f3e8ca);border:1px solid #c9ab63;
border-radius:4px;padding:14px 16px 14px 74px;position:relative;
box-shadow:0 8px 18px rgba(0,0,0,.35)}
.lupa{position:absolute;left:14px;top:14px;width:44px;height:44px;border-radius:50%;
border:4px solid #7d6127;background:radial-gradient(circle at 34% 30%,
rgba(255,255,255,.85),rgba(190,220,230,.35) 55%,rgba(120,160,175,.45));
display:flex;align-items:center;justify-content:center;
font-family:Georgia,serif;font-size:19px;font-weight:700;
transition:transform .25s ease;transform-origin:70% 90%}
.lupa::after{content:"";position:absolute;right:-13px;bottom:-15px;width:7px;height:24px;
border-radius:4px;background:linear-gradient(#8a5a2b,#5b3d22);transform:rotate(-38deg)}
.achado:hover .lupa{transform:scale(1.4) rotate(-6deg)}
.lupa.alta{color:var(--alta)}.lupa.media{color:var(--media)}.lupa.baixa{color:var(--baixa)}
.achado h3{margin:0;font-size:14.5px;font-family:ui-monospace,Menlo,Consolas,monospace}
.achado .onde{font-size:12.5px;color:#6b5527;margin:2px 0 6px;
font-family:ui-monospace,Menlo,Consolas,monospace;word-break:break-all}
.achado code{display:block;font-size:12px;background:#2e2410;color:#f3e3ba;
border-radius:3px;padding:7px 9px;white-space:pre-wrap;word-break:break-all}
.achado p{font-size:13.5px;margin:8px 0 0;line-height:1.45}
.achado .dica{color:#5d4a22;font-style:italic}
.rodape{max-width:1180px;margin:20px auto 0;color:#e8d9b0;font-size:13px;
text-align:center;line-height:1.55;text-shadow:0 1px 2px rgba(0,0,0,.6)}
</style>
</head>
<body>
<header class="placa">
 <h1>ARA 447 · PONTEIRO</h1>
 <p>Cada ponteiro, sob a lupa.</p>
</header>
<main class="bancada">
 <section aria-label="Relógio de bolso aberto">
  <div class="estojo">
   <div class="tampa">__TAMPA__</div>
   <div class="dobradiça" aria-hidden="true"></div>
   <div class="relogio">__RELOGIO__</div>
  </div>
  <div class="leitura" aria-live="polite">
   <div class="risco" id="risco">—</div>
   <div class="veredito" id="veredito">abra a tampa e audite: o ponteiro aponta o risco</div>
  </div>
 </section>
 <section class="ficha" aria-label="Ficha de serviço do relojoeiro">
  <h2>FICHA DE SERVIÇO</h2>
  <p class="sub">auditoria heurística de C, C++ e Rust — só leitura de texto,
  nada é compilado nem executado, nada sai desta máquina</p>
  <label for="pasta">Pasta ou arquivo nesta máquina</label>
  <input id="pasta" type="text" placeholder="/home/voce/projeto" autocomplete="off">
  <label for="arquivo">…ou cole um trecho (nome decide a linguagem)</label>
  <input id="arquivo" type="text" value="trecho.rs" autocomplete="off">
  <textarea id="codigo" spellcheck="false"
   placeholder="unsafe { *p }"></textarea>
  <div class="botoes">
   <button id="btn-demo" type="button">Abrir a demonstração</button>
   <button id="btn-pasta" type="button" class="secundario">Auditar a pasta</button>
   <button id="btn-trecho" type="button" class="secundario">Auditar o trecho</button>
  </div>
  <p class="erro" id="erro" role="alert"></p>
  <div class="resumo" id="resumo"></div>
 </section>
</main>
<section class="achados" id="achados" aria-label="Achados sob a lupa"></section>
<footer class="rodape">
 Heurística de leitura: falsos positivos e negativos acontecem — cada achado é um
 convite a olhar de perto, não um veredito. Servidor só em 127.0.0.1:4470,
 sem contas, sem telemetria, sem rede externa.
</footer>
<script>
"use strict";
const $ = id => document.getElementById(id);
const SIMBOLO = {alta:"!", media:"~", baixa:"i"};

function apontar(risco){
  // minuto varre de VIII (risco 0) a IIII (risco 100), como um medidor
  $("mao-minuto").style.transform = "rotate(" + (-120 + risco * 2.4) + "deg)";
  $("mao-hora").style.transform = "rotate(" + (-60 + risco * 1.2) + "deg)";
  $("mao-segundo").style.transform = "rotate(" + (risco * 3.6) + "deg)";
  $("risco").textContent = risco + " / 100";
}

function selo(texto, classe){
  const s = document.createElement("span");
  s.className = "selo" + (classe ? " " + classe : "");
  s.textContent = texto;
  return s;
}

function mostrar(rel){
  apontar(rel.risco);
  $("veredito").textContent = rel.veredito + " — " + rel.total +
    " achado(s) em " + rel.arquivos_analisados + " arquivo(s), " +
    rel.linhas_analisadas + " linhas lidas";
  const resumo = $("resumo");
  resumo.replaceChildren(
    selo("alta: " + rel.por_severidade.alta, "alta"),
    selo("média: " + rel.por_severidade.media, "media"),
    selo("baixa: " + rel.por_severidade.baixa, "baixa"));
  for (const [ling, n] of Object.entries(rel.por_linguagem))
    resumo.appendChild(selo(ling + ": " + n));
  const caixa = $("achados");
  caixa.replaceChildren();
  if (!rel.achados.length){
    const vazio = document.createElement("article");
    vazio.className = "achado";
    const lupa = document.createElement("span");
    lupa.className = "lupa baixa"; lupa.textContent = "✓";
    const titulo = document.createElement("h3");
    titulo.textContent = "nada sob a lupa";
    const texto = document.createElement("p");
    texto.textContent = "Nenhum padrão conhecido apareceu. " +
      "Heurística não é prova: continue revisando à mão.";
    vazio.append(lupa, titulo, texto);
    caixa.appendChild(vazio);
    return;
  }
  for (const a of rel.achados){
    const cartao = document.createElement("article");
    cartao.className = "achado";
    const lupa = document.createElement("span");
    lupa.className = "lupa " + a.severidade;
    lupa.textContent = SIMBOLO[a.severidade] || "?";
    lupa.title = "severidade " + a.severidade;
    const titulo = document.createElement("h3");
    titulo.textContent = a.tipo;
    const onde = document.createElement("p");
    onde.className = "onde";
    onde.textContent = a.arquivo + ":" + a.linha + " · " + a.linguagem +
      " · severidade " + a.severidade;
    const trecho = document.createElement("code");
    trecho.textContent = a.trecho;
    const explicacao = document.createElement("p");
    explicacao.textContent = a.explicacao + ".";
    const dica = document.createElement("p");
    dica.className = "dica";
    dica.textContent = a.sugestao + ".";
    cartao.append(lupa, titulo, onde, trecho, explicacao, dica);
    caixa.appendChild(cartao);
  }
}

async function pedir(url, opcoes){
  $("erro").textContent = "";
  try {
    const resposta = await fetch(url, opcoes);
    const dados = await resposta.json();
    if (!resposta.ok) throw new Error(dados.erro || ("HTTP " + resposta.status));
    mostrar(dados);
  } catch (e) {
    $("erro").textContent = "Não deu: " + e.message;
  }
}

$("btn-demo").addEventListener("click", () => pedir("/api/demo"));
$("btn-pasta").addEventListener("click", () => pedir("/api/scan", {
  method: "POST", headers: {"Content-Type": "application/json"},
  body: JSON.stringify({pasta: $("pasta").value.trim()})}));
$("btn-trecho").addEventListener("click", () => pedir("/api/scan", {
  method: "POST", headers: {"Content-Type": "application/json"},
  body: JSON.stringify({codigo: $("codigo").value,
                        arquivo: $("arquivo").value.trim() || "trecho.c"})}));
pedir("/api/demo");
</script>
</body>
</html>
"""


def pagina() -> str:
    return (PAGINA.replace("__TAMPA__", _tampa_svg())
            .replace("__RELOGIO__", _relogio_svg()))


class Manipulador(BaseHTTPRequestHandler):
    server_version = "ARA447Ponteiro/1.0"

    def log_message(self, *args):  # bancada silenciosa
        pass

    def _json(self, codigo, dados):
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self._cabecalhos()
        self.end_headers()
        self.wfile.write(corpo)

    def _cabecalhos(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'; connect-src 'self'; "
            "img-src data:; base-uri 'none'; form-action 'none'")

    def _erro(self, codigo, mensagem):
        self._json(codigo, {"erro": mensagem})

    def _rota(self):
        return self.path.split("?", 1)[0]

    def do_GET(self):
        rota = self._rota()
        if rota == "/":
            corpo = pagina().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self._cabecalhos()
            self.end_headers()
            self.wfile.write(corpo)
        elif rota == "/api/saude":
            self._json(200, {"ok": True, "servico": "ara447-ponteiro",
                             "endereco": "127.0.0.1", "porta": PORTA_PADRAO})
        elif rota == "/api/demo":
            self._json(200, demonstracao())
        elif rota == "/api/scan":
            self._erro(405, "use POST /api/scan")
        else:
            self._erro(404, "rota não encontrada")

    def do_POST(self):
        if self._rota() != "/api/scan":
            if self._rota() in ("/", "/api/saude", "/api/demo"):
                self._erro(405, "método não permitido nesta rota")
            else:
                self._erro(404, "rota não encontrada")
            return
        tipo = self.headers.get("Content-Type", "")
        if "application/json" not in tipo:
            self._erro(400, "Content-Type deve ser application/json")
            return
        try:
            tamanho = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._erro(400, "Content-Length inválido")
            return
        if tamanho <= 0 or tamanho > LIMITE_CORPO:
            self._erro(400, f"corpo deve ter entre 1 e {LIMITE_CORPO} bytes")
            return
        try:
            dados = json.loads(self.rfile.read(tamanho).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._erro(400, "JSON inválido")
            return
        if not isinstance(dados, dict):
            self._erro(400, "o corpo deve ser um objeto JSON")
            return
        tem_pasta = "pasta" in dados
        tem_codigo = "codigo" in dados
        if tem_pasta == tem_codigo:
            self._erro(400, "envie exatamente um de: pasta, codigo")
            return
        try:
            if tem_pasta:
                if not isinstance(dados["pasta"], str) or not dados["pasta"].strip():
                    self._erro(400, "pasta deve ser um texto não vazio")
                    return
                self._json(200, auditar_pasta(dados["pasta"].strip()))
            else:
                codigo = dados["codigo"]
                arquivo = dados.get("arquivo", "trecho.c")
                if not isinstance(codigo, str) or not codigo.strip():
                    self._erro(400, "codigo deve ser um texto não vazio")
                    return
                if not isinstance(arquivo, str) or not arquivo.strip():
                    self._erro(400, "arquivo deve ser um texto não vazio")
                    return
                achados = auditar_texto(arquivo.strip(), codigo)
                self._json(200, _resumo(achados, 1, len(codigo.splitlines())))
        except ValueError as exc:
            self._erro(400, str(exc))

    def _metodo_nao_permitido(self):
        if self._rota() in ("/", "/api/saude", "/api/demo", "/api/scan"):
            self._erro(405, "método não permitido nesta rota")
        else:
            self._erro(404, "rota não encontrada")

    do_PUT = _metodo_nao_permitido
    do_DELETE = _metodo_nao_permitido
    do_PATCH = _metodo_nao_permitido
    do_HEAD = _metodo_nao_permitido


def servir(porta: int = PORTA_PADRAO) -> None:
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Manipulador)
    print(f"ARA 447 Ponteiro em http://127.0.0.1:{porta} "
          "(só nesta máquina; Ctrl+C para fechar a tampa)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nTampa fechada.")
    finally:
        servidor.server_close()
