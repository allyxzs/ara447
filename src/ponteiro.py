"""ARA 447 Ponteiro — auditor heurístico local de código nativo.

Lê C, C++ e Rust como TEXTO e procura padrões arriscados envolvendo
ponteiros, ``unsafe``, FFI e casts perigosos. Nunca compila, nunca
executa e nunca carrega o código auditado; nada sai da máquina.

É uma heurística de leitura (expressões regulares + contexto de poucas
linhas), não uma análise de fluxo nem um provador: falsos positivos e
falsos negativos são esperados e documentados no README.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

EXTENSOES = {
    ".c": "C",
    ".h": "C/C++",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".hh": "C++",
    ".hxx": "C++",
    ".rs": "Rust",
}

PASTAS_IGNORADAS = {
    ".git", ".hg", ".svn", "node_modules", "target", "vendor",
    ".venv", "venv", "build", "dist", "__pycache__", ".idea", ".vscode",
}

TAMANHO_MAXIMO = 1_000_000  # bytes por arquivo
MAXIMO_ARQUIVOS = 5000

PESO = {"alta": 18, "media": 7, "baixa": 2}

# tipo -> (severidade, explicação curta, sugestão)
REGRAS = {
    "funcao-perigosa": ("alta", "função de cópia/formatação sem limite de tamanho",
                        "use a variante com tamanho (snprintf, strncpy com término garantido)"),
    "copia-sem-tamanho-conferido": ("media", "memcpy/memmove sem sizeof visível na linha",
                                    "confira se o tamanho vem do destino, não da origem"),
    "formato-vulneravel": ("alta", "printf com a própria variável como formato",
                           'use printf("%s", msg)'),
    "alocacao-sem-checagem": ("media", "resultado de malloc/calloc/realloc usado sem checagem de NULL próxima",
                              "teste NULL antes do primeiro uso"),
    "uso-apos-free": ("alta", "ponteiro usado depois de free(), sem reatribuição",
                      "anule o ponteiro após free() e não o reutilize"),
    "retorno-endereco-local": ("alta", "retorno de endereço de variável local (pendurado ao sair da função)",
                               "retorne cópia, aloque no heap ou receba um buffer do chamador"),
    "deref-sem-checagem": ("media", "parâmetro-ponteiro desreferenciado sem checagem de NULL antes, na função",
                           "cheque NULL (ou documente o pré-requisito) antes de desreferenciar"),
    "aritmetica-ponteiro": ("baixa", "aritmética de ponteiro sem fronteira visível",
                            "mantenha o ponteiro dentro do objeto e documente o limite"),
    "cast-estilo-c": ("media", "cast de ponteiro em estilo C, sem dizer a intenção",
                      "prefira static_cast/reinterpret_cast nomeados (C++) ou revise o tipo"),
    "reinterpret-cast": ("alta", "reinterpret_cast reinterpreta os bits sem checagem",
                         "confira alinhamento, aliasing e tempo de vida"),
    "const-cast": ("alta", "const_cast remove const; escrever pode ser comportamento indefinido",
                   "não escreva através dele; corrija a const-correção"),
    "inteiro-para-ponteiro": ("alta", "inteiro convertido diretamente em ponteiro",
                              "endereço mágico: documente a origem e o mapeamento"),
    "alloca": ("media", "alloca() aloca na pilha sem checagem de estouro",
               "prefira heap ou buffer de tamanho fixo conferido"),
    "unsafe-sem-justificativa": ("alta", "unsafe sem comentário SAFETY nas 3 linhas anteriores",
                                 "escreva // SAFETY: explicando por que os invariantes valem"),
    "bloco-unsafe-documentado": ("media", "unsafe com justificativa SAFETY registrada",
                                 "revise se a justificativa continua verdadeira"),
    "ffi-sem-fronteira": ("alta", "extern \"C\" sem comentário SAFETY: fronteira FFI sem contrato",
                          "documente o contrato (ponteiros, tamanhos, tempo de vida) e envolva em API segura"),
    "ffi-documentada": ("baixa", "extern \"C\" com contrato SAFETY registrado",
                        "mantenha o invólucro seguro como única porta de entrada"),
    "ponteiro-cru": ("alta", "ponteiro cru (*const/*mut) fora de uma fronteira mínima",
                     "confine o ponteiro cru e exponha referência/fatia segura"),
    "transmute": ("alta", "transmute reinterpreta bits entre tipos sem checagem",
                  "prefira conversão checada (from_le_bytes, TryFrom, bytemuck)"),
    "operacao-crua": ("alta", "operação sem checagem (get_unchecked, from_raw_parts, assume_init…)",
                      "use a variante checada ou prove o invariante no SAFETY"),
    "static-mut": ("alta", "static mut: estado global mutável sem sincronização",
                   "use Atomic*, OnceLock/Mutex ou thread_local"),
}


@dataclass
class Achado:
    arquivo: str
    linha: int
    tipo: str
    severidade: str
    linguagem: str
    trecho: str
    explicacao: str
    sugestao: str

    def rotulo(self) -> str:
        return f"{self.arquivo}:{self.linha}"


def _achado(arquivo, linha, tipo, linguagem, trecho):
    severidade, explicacao, sugestao = REGRAS[tipo]
    return Achado(arquivo, linha, tipo, severidade, linguagem,
                  trecho.strip()[:110], explicacao, sugestao)


# ---------------------------------------------------------------- limpeza

_RE_STRING = re.compile(r'"(?:\\.|[^"\\])*"')
_RE_CHAR = re.compile(r"'(?:\\.|[^'\\])'")


def _limpar_linhas(linhas):
    """Devolve (sem_comentario, codigo) por linha.

    ``sem_comentario`` mantém strings (para detectar extern "C" e o
    formato do printf); ``codigo`` também apaga strings e literais de
    caractere, para não acusar padrão citado em texto. Comentários de
    bloco /* */ atravessam linhas. Lifetimes de Rust ('a) não são
    apagados: só literais 'x' completos.
    """
    resultado = []
    em_bloco = False
    for bruta in linhas:
        saida = []
        i = 0
        while i < len(bruta):
            if em_bloco:
                fim = bruta.find("*/", i)
                if fim < 0:
                    i = len(bruta)
                else:
                    em_bloco = False
                    i = fim + 2
                continue
            if bruta.startswith("/*", i):
                em_bloco = True
                i += 2
                continue
            if bruta.startswith("//", i):
                break
            if bruta[i] == '"':
                # copia a string inteira sem interpretar // dentro dela
                j = i + 1
                while j < len(bruta):
                    if bruta[j] == "\\":
                        j += 2
                        continue
                    if bruta[j] == '"':
                        j += 1
                        break
                    j += 1
                saida.append(bruta[i:j])
                i = j
                continue
            saida.append(bruta[i])
            i += 1
        sem_comentario = "".join(saida)
        codigo = _RE_CHAR.sub("''", _RE_STRING.sub('""', sem_comentario))
        resultado.append((sem_comentario, codigo))
    return resultado


def _tem_safety(linhas_originais, indice):
    """Comentário SAFETY na própria linha ou nas 3 anteriores."""
    for j in range(max(0, indice - 3), indice + 1):
        if "SAFETY" in linhas_originais[j]:
            return True
    return False


# ------------------------------------------------------------------- C/C++

_RE_PERIGOSA = re.compile(r"\b(strcpy|strcat|sprintf|vsprintf|gets|stpcpy)\s*\(")
_RE_COPIA = re.compile(r"\b(memcpy|memmove)\s*\(")
_RE_FORMATO = re.compile(r"\b(printf|vprintf)\s*\(\s*([A-Za-z_]\w*)\s*\)")
_RE_FORMATO2 = re.compile(r"\b(fprintf|syslog)\s*\(\s*[^,()]+,\s*([A-Za-z_]\w*)\s*\)")
_RE_ALOCA = re.compile(r"\b([A-Za-z_]\w*)\s*=\s*(?:\([^)]*\)\s*)?(malloc|calloc|realloc)\s*\(")
_RE_FREE = re.compile(r"\bfree\s*\(\s*([A-Za-z_]\w*)\s*\)")
_RE_RETORNO_LOCAL = re.compile(r"\breturn\s+&([A-Za-z_]\w*)")
_RE_ARRAY_LOCAL = re.compile(r"\b(?:char|int|long|short|float|double|uint8_t|uint16_t|uint32_t|int8_t|int16_t|int32_t|unsigned|signed|size_t)\s+([A-Za-z_]\w*)\s*\[")
_RE_REINTERPRET = re.compile(r"\breinterpret_cast\s*<")
_RE_CONSTCAST = re.compile(r"\bconst_cast\s*<")
_RE_CAST_C = re.compile(r"\(\s*(?:const\s+)?[A-Za-z_][\w:]*(?:\s*<[^>]*>)?\s*\*+\s*\)\s*([A-Za-z_(]|\d)")
_RE_ALLOCA = re.compile(r"\balloca\s*\(")
_RE_DECL_PONTEIRO = re.compile(r"\b[A-Za-z_][\w:<>]*\s*\*+\s*([A-Za-z_]\w*)")
_RE_FUNCAO = re.compile(r"\(([^()]*)\)\s*(?:const\s*)?\{?\s*$")


def _parametros_ponteiro(codigo):
    """Nomes de parâmetros-ponteiro numa assinatura, se a linha for uma."""
    m = _RE_FUNCAO.search(codigo.rstrip())
    if not m or "=" in codigo.split("(")[0]:
        return []
    nomes = []
    for param in m.group(1).split(","):
        pm = re.search(r"\*\s*(?:const\s+)?([A-Za-z_]\w*)\s*(?:\[\s*\])?$", param.strip())
        if pm and pm.group(1) not in ("void",):
            nomes.append(pm.group(1))
    # assinatura de verdade tem um nome de função antes do parêntese e
    # não é uma chamada solta terminando em ';'
    antes = codigo[: m.start()].strip()
    if not antes or antes.endswith(("if", "while", "for", "switch", "return")):
        return []
    if codigo.rstrip().endswith(";") and "{" not in codigo:
        return nomes  # protótipo: registra, mas sem corpo não há deref
    return nomes


def _checado(codigo, nome):
    padroes = [
        rf"if\s*\(\s*!\s*{nome}\b",
        rf"if\s*\(\s*{nome}\s*(?:==|!=)\s*(?:NULL|nullptr|0)\b",
        rf"if\s*\(\s*(?:NULL|nullptr)\s*(?:==|!=)\s*{nome}\b",
        rf"if\s*\(\s*{nome}\s*\)",
        rf"assert\s*\(\s*{nome}\b",
        rf"\b{nome}\s*(?:==|!=)\s*(?:NULL|nullptr)\s*\?",
    ]
    return any(re.search(p, codigo) for p in padroes)


def _auditar_c(arquivo, linguagem, linhas, limpas):
    achados = []
    arrays_locais = set()
    ponteiros = set()
    params = []          # parâmetros-ponteiro da função corrente
    checados = set()     # já checados nesta função
    deref_acusado = set()
    profundidade = 0
    em_funcao = False
    liberados = {}       # nome -> linha do free()
    alocacoes = []       # (nome, indice) para conferir checagem próxima

    for i, ((sem_comentario, codigo), bruta) in enumerate(zip(limpas, linhas)):
        n = i + 1
        texto = codigo

        novos = _parametros_ponteiro(texto)
        if novos and "{" in texto:
            params = novos
            checados, deref_acusado = set(), set()
            em_funcao = True
            profundidade = texto.count("{") - texto.count("}")
            ponteiros.update(novos)
        elif em_funcao:
            profundidade += texto.count("{") - texto.count("}")
            if profundidade <= 0:
                em_funcao = False
                params, checados = [], set()
                arrays_locais = set()

        for m in _RE_DECL_PONTEIRO.finditer(texto):
            ponteiros.add(m.group(1))
        for m in _RE_ARRAY_LOCAL.finditer(texto):
            arrays_locais.add(m.group(1))

        if _RE_PERIGOSA.search(texto):
            achados.append(_achado(arquivo, n, "funcao-perigosa", linguagem, bruta))
        if _RE_COPIA.search(texto) and "sizeof" not in texto:
            achados.append(_achado(arquivo, n, "copia-sem-tamanho-conferido", linguagem, bruta))
        if _RE_FORMATO.search(sem_comentario) or _RE_FORMATO2.search(sem_comentario):
            achados.append(_achado(arquivo, n, "formato-vulneravel", linguagem, bruta))
        if _RE_ALLOCA.search(texto):
            achados.append(_achado(arquivo, n, "alloca", linguagem, bruta))
        if _RE_REINTERPRET.search(texto):
            achados.append(_achado(arquivo, n, "reinterpret-cast", linguagem, bruta))
        if _RE_CONSTCAST.search(texto):
            achados.append(_achado(arquivo, n, "const-cast", linguagem, bruta))

        cast = _RE_CAST_C.search(texto)
        if cast and "reinterpret_cast" not in texto and "const_cast" not in texto \
                and "static_cast" not in texto and "dynamic_cast" not in texto:
            if cast.group(1).isdigit():
                achados.append(_achado(arquivo, n, "inteiro-para-ponteiro", linguagem, bruta))
            else:
                achados.append(_achado(arquivo, n, "cast-estilo-c", linguagem, bruta))

        m = _RE_RETORNO_LOCAL.search(texto)
        if m and m.group(1) in arrays_locais | ponteiros | _locais(texto, linhas, i):
            achados.append(_achado(arquivo, n, "retorno-endereco-local", linguagem, bruta))
        else:
            m2 = re.search(r"\breturn\s+([A-Za-z_]\w*)\s*;", texto)
            if m2 and m2.group(1) in arrays_locais:
                achados.append(_achado(arquivo, n, "retorno-endereco-local", linguagem, bruta))

        m = _RE_ALOCA.search(texto)
        if m:
            alocacoes.append((m.group(1), i))
            liberados.pop(m.group(1), None)

        m = _RE_FREE.search(texto)
        if m:
            liberados[m.group(1)] = n
        else:
            for nome in list(liberados):
                if re.search(rf"\b{nome}\s*=[^=]", texto):
                    del liberados[nome]  # reatribuído: vida nova
                elif re.search(rf"(?:\*\s*{nome}\b|\b{nome}\s*(?:->|\[))", texto):
                    achados.append(_achado(arquivo, n, "uso-apos-free", linguagem, bruta))
                    del liberados[nome]

        for nome in params:
            if _checado(texto, nome):
                checados.add(nome)
            elif nome not in checados and nome not in deref_acusado and \
                    re.search(rf"(?:\*\s*{nome}\b|\b{nome}\s*(?:->|\[))", texto):
                # declaração do parâmetro em si não conta
                if nome not in novos:
                    achados.append(_achado(arquivo, n, "deref-sem-checagem", linguagem, bruta))
                    deref_acusado.add(nome)

        for nome in ponteiros:
            if re.search(rf"(?:\b{nome}\s*(?:\+\+|--|\+=|-=)|\b{nome}\s*=\s*{nome}\s*[+-])", texto):
                achados.append(_achado(arquivo, n, "aritmetica-ponteiro", linguagem, bruta))
                break

    # alocações: checagem de NULL nas 4 linhas seguintes?
    for nome, i in alocacoes:
        janela = "\n".join(c for _, c in limpas[i + 1: i + 5])
        if not _checado(janela, nome) and re.search(rf"\b{nome}\b", janela):
            achados.append(_achado(arquivo, i + 1, "alocacao-sem-checagem",
                                   linguagem, linhas[i]))
    return achados


def _locais(texto, linhas, i):
    """Nomes declarados como variável simples até aqui (para return &x)."""
    nomes = set()
    for bruta in linhas[: i + 1]:
        m = re.search(r"^\s*(?:char|int|long|short|float|double|unsigned|size_t|uint\d+_t|int\d+_t)\s+([A-Za-z_]\w*)\s*(?:=|;|\[)", bruta)
        if m:
            nomes.add(m.group(1))
    return nomes


# -------------------------------------------------------------------- Rust

_RE_UNSAFE = re.compile(r"\bunsafe\s*(?:\{|fn\b|impl\b|trait\b)")
_RE_FFI = re.compile(r'\bextern\s+"C"\s*(?:\{|fn\b)')
_RE_CRU = re.compile(r"(?:\*\s*(?:const|mut)\b|\bas\s+\*\s*(?:const|mut)\b)")
_RE_TRANSMUTE = re.compile(r"\btransmute\s*(?:::|<|\()")
_RE_CRUA = re.compile(
    r"\b(?:get_unchecked(?:_mut)?|unwrap_unchecked|new_unchecked|"
    r"from_raw_parts(?:_mut)?|from_raw|assume_init(?:_read|_ref|_mut)?|"
    r"set_len|copy_nonoverlapping)\s*(?:::|<|\()|"
    r"\bptr::(?:read|write|copy|copy_nonoverlapping)\b")
_RE_STATIC_MUT = re.compile(r"\bstatic\s+mut\b")


def _auditar_rust(arquivo, linhas, limpas):
    achados = []
    profundidade_extern = 0
    for i, ((sem_comentario, codigo), bruta) in enumerate(zip(limpas, linhas)):
        n = i + 1
        dentro_extern = profundidade_extern > 0
        if _RE_FFI.search(sem_comentario) and "{" in codigo:
            profundidade_extern = codigo.count("{") - codigo.count("}")
        elif dentro_extern:
            profundidade_extern += codigo.count("{") - codigo.count("}")
        if _RE_FFI.search(sem_comentario):
            tipo = "ffi-documentada" if _tem_safety(linhas, i) else "ffi-sem-fronteira"
            achados.append(_achado(arquivo, n, tipo, "Rust", bruta))
        if _RE_UNSAFE.search(codigo):
            tipo = "bloco-unsafe-documentado" if _tem_safety(linhas, i) \
                else "unsafe-sem-justificativa"
            achados.append(_achado(arquivo, n, tipo, "Rust", bruta))
        # ponteiro cru na assinatura extern já conta como achado FFI;
        # não duplicar o mesmo risco na mesma linha.
        if _RE_CRU.search(codigo) and not dentro_extern \
                and not _RE_FFI.search(sem_comentario):
            achados.append(_achado(arquivo, n, "ponteiro-cru", "Rust", bruta))
        if _RE_TRANSMUTE.search(codigo):
            achados.append(_achado(arquivo, n, "transmute", "Rust", bruta))
        if _RE_CRUA.search(codigo):
            achados.append(_achado(arquivo, n, "operacao-crua", "Rust", bruta))
        if _RE_STATIC_MUT.search(codigo):
            achados.append(_achado(arquivo, n, "static-mut", "Rust", bruta))
    return achados


# --------------------------------------------------------------- interface

def auditar_texto(arquivo: str, texto: str) -> list[Achado]:
    """Audita um único texto; a linguagem vem da extensão do nome."""
    linguagem = EXTENSOES.get(Path(arquivo).suffix.lower())
    if linguagem is None:
        raise ValueError(
            "extensão não suportada: use .c, .h, .cpp, .cc, .cxx, "
            ".hpp, .hh, .hxx ou .rs")
    linhas = texto.splitlines()
    limpas = _limpar_linhas(linhas)
    if linguagem == "Rust":
        achados = _auditar_rust(arquivo, linhas, limpas)
    else:
        achados = _auditar_c(arquivo, linguagem, linhas, limpas)
    return sorted(achados, key=lambda a: (a.linha, a.tipo))


def _resumo(achados, arquivos, linhas_total):
    por_severidade = Counter(a.severidade for a in achados)
    por_tipo = Counter(a.tipo for a in achados)
    por_linguagem = Counter(a.linguagem for a in achados)
    risco = min(100, sum(PESO[a.severidade] for a in achados))
    if risco == 0:
        veredito = "ponteiro no lugar"
    elif risco < 40:
        veredito = "relógio atrasando"
    else:
        veredito = "ponteiro solto"
    return {
        "arquivos_analisados": arquivos,
        "linhas_analisadas": linhas_total,
        "total": len(achados),
        "por_severidade": {s: por_severidade.get(s, 0)
                           for s in ("alta", "media", "baixa")},
        "por_tipo": dict(sorted(por_tipo.items())),
        "por_linguagem": dict(sorted(por_linguagem.items())),
        "risco": risco,
        "veredito": veredito,
        "achados": [asdict(a) for a in achados],
    }


def auditar_pasta(pasta) -> dict:
    """Varre uma pasta (só leitura de texto) e devolve o relatório."""
    raiz = Path(pasta).expanduser()
    if not raiz.exists():
        raise ValueError(f"pasta não encontrada: {pasta}")
    if raiz.is_file():
        if raiz.suffix.lower() not in EXTENSOES:
            raise ValueError("arquivo com extensão não suportada "
                             "(.c, .h, .cpp, .cc, .cxx, .hpp, .hh, .hxx, .rs)")
        texto = raiz.read_text(encoding="utf-8", errors="replace")
        achados = auditar_texto(raiz.name, texto)
        return _resumo(achados, 1, len(texto.splitlines()))
    if not raiz.is_dir():
        raise ValueError(f"não é uma pasta: {pasta}")

    achados, arquivos, linhas_total = [], 0, 0
    for dirpath, dirnames, filenames in os.walk(raiz, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in PASTAS_IGNORADAS)
        for nome in sorted(filenames):
            caminho = Path(dirpath) / nome
            if caminho.suffix.lower() not in EXTENSOES:
                continue
            if caminho.is_symlink():
                continue
            try:
                if caminho.stat().st_size > TAMANHO_MAXIMO:
                    continue
                dados = caminho.read_bytes()
            except OSError:
                continue
            if b"\x00" in dados:
                continue  # binário disfarçado
            if arquivos >= MAXIMO_ARQUIVOS:
                break
            texto = dados.decode("utf-8", errors="replace")
            arquivos += 1
            linhas_total += len(texto.splitlines())
            relativo = caminho.relative_to(raiz).as_posix()
            achados.extend(auditar_texto(relativo, texto))
    achados.sort(key=lambda a: (a.arquivo, a.linha, a.tipo))
    return _resumo(achados, arquivos, linhas_total)


# ------------------------------------------------- demonstração embutida
# Fontes FALSAS e óbvias, só para demonstrar cada família de regra.
# Nunca são compiladas nem executadas — são texto auditado em memória.

DEMO_FONTES = {
    "src/motor.c": """\
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void copia(char *destino, const char *origem) {
    strcpy(destino, origem);
    memcpy(destino, origem, strlen(origem) + 1);
}

int le(int *p) {
    return *p;
}

void avanca(char *p) {
    p++;
    *p = 'x';
}

char *prepara(void) {
    char *buf = malloc(64);
    buf[0] = 'a';
    free(buf);
    buf[1] = 'b';
    return buf;
}

char *nome_local(void) {
    char local[16] = "ara";
    return local;
}

void loga(char *msg) {
    printf(msg);
}

void *mapeia(void) {
    return (void *)0x4000;
}
""",
    "src/ponte.cpp": """\
#include <cstring>

int converte(void *p) {
    auto *q = reinterpret_cast<int *>(p);
    const int fixo = 1;
    int *r = const_cast<int *>(&fixo);
    char *s = (char *)p;
    (void)s;
    return *q + *r;
}
""",
    "src/fronteira.rs": """\
use std::slice;

extern "C" {
    fn ler(ptr: *mut u8, n: usize) -> i32;
}

static mut CONTADOR: u32 = 0;

pub unsafe fn cru(p: *const u8) -> u8 {
    unsafe { *p }
}

pub fn fatia(p: *mut u8, n: usize) -> &'static [u8] {
    unsafe { slice::from_raw_parts(p, n) }
}

pub fn bits(x: f32) -> u32 {
    unsafe { std::mem::transmute(x) }
}
""",
    "src/seguro.c": """\
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int le_seguro(int *p) {
    if (!p) return 0;
    return *p;
}

int copia_segura(char *destino, const char *origem, size_t n) {
    if (!destino) return -1;
    snprintf(destino, n, "%s", origem);
    char *buf = malloc(n);
    if (!buf) return -1;
    memcpy(buf, origem, sizeof(char) * n);
    free(buf);
    buf = NULL;
    printf("%s\\n", destino);
    return 0;
}
""",
    "src/seguro.rs": """\
// SAFETY: o chamador garante ponteiro válido e alinhado por 4 bytes;
// a fronteira pública abaixo confere o tamanho antes de chamar.
extern "C" {
    fn soma(ptr: *const u8) -> u32;
}

pub fn primeiro(v: &[u8]) -> Option<u8> {
    v.first().copied()
}

pub fn chama(v: &[u8]) -> u32 {
    if v.len() < 4 {
        return 0;
    }
    // SAFETY: v tem ao menos 4 bytes, como exige o contrato acima.
    unsafe { soma(v.as_ptr()) }
}
""",
}


def demonstracao() -> dict:
    """Audita as fontes embutidas, em memória, de forma determinística."""
    achados, linhas_total = [], 0
    for nome in sorted(DEMO_FONTES):
        texto = DEMO_FONTES[nome]
        linhas_total += len(texto.splitlines())
        achados.extend(auditar_texto(nome, texto))
    achados.sort(key=lambda a: (a.arquivo, a.linha, a.tipo))
    relatorio = _resumo(achados, len(DEMO_FONTES), linhas_total)
    relatorio["demonstracao"] = True
    return relatorio
