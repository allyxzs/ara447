"""Testes do ARA 447 Ponteiro (só biblioteca padrão)."""

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from grafico import gerar_svg  # noqa: E402
from ponteiro import (  # noqa: E402
    DEMO_FONTES, auditar_pasta, auditar_texto, demonstracao)
from web import Manipulador, pagina  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent


def tipos(arquivo, texto):
    return [a.tipo for a in auditar_texto(arquivo, texto)]


class TestDemonstracao(unittest.TestCase):
    def test_valores_ancora(self):
        rel = demonstracao()
        self.assertEqual(rel["arquivos_analisados"], 5)
        self.assertEqual(rel["linhas_analisadas"], 104)
        self.assertEqual(rel["total"], 25)
        self.assertEqual(rel["por_severidade"],
                         {"alta": 17, "media": 6, "baixa": 2})
        self.assertEqual(rel["por_linguagem"],
                         {"C": 10, "C++": 3, "Rust": 12})
        self.assertEqual(rel["risco"], 100)
        self.assertEqual(rel["veredito"], "ponteiro solto")

    def test_tipos_ancora(self):
        rel = demonstracao()
        self.assertEqual(rel["por_tipo"]["unsafe-sem-justificativa"], 4)
        self.assertEqual(rel["por_tipo"]["ponteiro-cru"], 2)
        self.assertEqual(rel["por_tipo"]["deref-sem-checagem"], 2)
        self.assertEqual(len(rel["por_tipo"]), 20)

    def test_deterministica(self):
        self.assertEqual(demonstracao(), demonstracao())

    def test_exemplos_seguros(self):
        self.assertEqual(auditar_texto("src/seguro.c",
                                       DEMO_FONTES["src/seguro.c"]), [])
        achados = auditar_texto("src/seguro.rs", DEMO_FONTES["src/seguro.rs"])
        self.assertEqual([a.tipo for a in achados],
                         ["ffi-documentada", "bloco-unsafe-documentado"])


class TestRegrasC(unittest.TestCase):
    def test_funcoes_perigosas(self):
        self.assertIn("funcao-perigosa",
                      tipos("a.c", "void f(char *d, char *o) { strcpy(d, o); }"))
        self.assertIn("funcao-perigosa", tipos("a.c", "void f(void) { gets(buf); }"))
        # snprintf não é sprintf
        self.assertNotIn("funcao-perigosa",
                         tipos("a.c", 'void f(char *d) { snprintf(d, 8, "%s", "x"); }'))

    def test_comentario_e_string_nao_acusam(self):
        texto = ('// strcpy(a, b) era o problema antigo\n'
                 'const char *s = "strcpy(a,b)";\n'
                 '/* gets(buf); */\n')
        self.assertEqual(tipos("a.c", texto), [])

    def test_formato_vulneravel(self):
        self.assertIn("formato-vulneravel",
                      tipos("a.c", "void f(char *m) { printf(m); }"))
        self.assertNotIn("formato-vulneravel",
                         tipos("a.c", 'void f(char *m) { printf("%s", m); }'))

    def test_deref_com_e_sem_checagem(self):
        self.assertIn("deref-sem-checagem",
                      tipos("a.c", "int f(int *p) {\n return *p;\n}\n"))
        self.assertNotIn("deref-sem-checagem",
                         tipos("a.c", "int f(int *p) {\n if (!p) return 0;\n"
                                      " return *p;\n}\n"))
        self.assertNotIn("deref-sem-checagem",
                         tipos("a.c", "int f(int *p) {\n if (p == NULL) return 0;\n"
                                      " return p[0];\n}\n"))

    def test_alocacao_e_uso_apos_free(self):
        texto = ("void f(void) {\n char *b = malloc(8);\n b[0] = 1;\n"
                 " free(b);\n b[1] = 2;\n}\n")
        achados = tipos("a.c", texto)
        self.assertIn("alocacao-sem-checagem", achados)
        self.assertIn("uso-apos-free", achados)
        seguro = ("void f(void) {\n char *b = malloc(8);\n if (!b) return;\n"
                  " b[0] = 1;\n free(b);\n b = NULL;\n}\n")
        self.assertEqual(tipos("a.c", seguro), [])

    def test_retorno_local(self):
        self.assertIn("retorno-endereco-local",
                      tipos("a.c", "char *f(void) {\n char local[8];\n"
                                   " return local;\n}\n"))
        self.assertIn("retorno-endereco-local",
                      tipos("a.c", "int *f(void) {\n int x = 1;\n"
                                   " return &x;\n}\n"))

    def test_casts(self):
        self.assertIn("reinterpret-cast",
                      tipos("a.cpp", "auto *q = reinterpret_cast<int *>(p);"))
        self.assertIn("const-cast",
                      tipos("a.cpp", "int *r = const_cast<int *>(&x);"))
        self.assertIn("cast-estilo-c", tipos("a.cpp", "char *s = (char *)p;"))
        self.assertIn("inteiro-para-ponteiro",
                      tipos("a.c", "void *f(void) { return (void *)0x4000; }"))
        # cast nomeado seguro não vira cast em estilo C
        self.assertNotIn("cast-estilo-c",
                         tipos("a.cpp", "auto *s = static_cast<char *>(p);"))

    def test_copia_e_alloca_e_aritmetica(self):
        self.assertIn("copia-sem-tamanho-conferido",
                      tipos("a.c", "void f(char *d, char *o) { memcpy(d, o, n); }"))
        self.assertNotIn("copia-sem-tamanho-conferido",
                         tipos("a.c", "void f(char *d, char *o) {"
                                      " memcpy(d, o, sizeof(char) * 8); }"))
        self.assertIn("alloca", tipos("a.c", "void f(int n) { char *b = alloca(n); }"))
        self.assertIn("aritmetica-ponteiro",
                      tipos("a.c", "void f(char *p) {\n p += 4;\n}\n"))


class TestRegrasRust(unittest.TestCase):
    def test_unsafe_com_e_sem_safety(self):
        self.assertIn("unsafe-sem-justificativa",
                      tipos("a.rs", "fn f() { unsafe { g(); } }"))
        documentado = ("// SAFETY: invariante garantido pelo chamador.\n"
                       "fn f() { unsafe { g(); } }\n")
        achados = tipos("a.rs", documentado)
        self.assertIn("bloco-unsafe-documentado", achados)
        self.assertNotIn("unsafe-sem-justificativa", achados)

    def test_ffi_com_e_sem_contrato(self):
        self.assertIn("ffi-sem-fronteira",
                      tipos("a.rs", 'extern "C" {\n fn ler(p: *mut u8);\n}\n'))
        documentado = ('// SAFETY: contrato documentado.\n'
                       'extern "C" {\n fn ler(p: *mut u8);\n}\n')
        achados = tipos("a.rs", documentado)
        self.assertIn("ffi-documentada", achados)
        # ponteiro cru dentro do bloco extern não é contado em dobro
        self.assertNotIn("ponteiro-cru", achados)

    def test_cru_transmute_operacao_static(self):
        self.assertIn("ponteiro-cru", tipos("a.rs", "fn f(p: *const u8) {}"))
        self.assertIn("transmute",
                      tipos("a.rs", "let x: u32 = unsafe { transmute(1.0f32) };"))
        self.assertIn("operacao-crua",
                      tipos("a.rs", "let v = unsafe { slice::from_raw_parts(p, n) };"))
        self.assertIn("operacao-crua",
                      tipos("a.rs", "let x = v.get_unchecked(0);"))
        self.assertIn("static-mut", tipos("a.rs", "static mut N: u32 = 0;"))

    def test_rust_seguro_limpo(self):
        texto = ("pub fn primeiro(v: &[u8]) -> Option<u8> {\n"
                 "    v.first().copied()\n}\n")
        self.assertEqual(tipos("a.rs", texto), [])

    def test_extensao_desconhecida(self):
        with self.assertRaises(ValueError):
            auditar_texto("a.py", "x = 1\n")


class TestPasta(unittest.TestCase):
    def test_varredura_e_ignorados(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "main.c").write_text(
                "void f(char *d, char *o) { strcpy(d, o); }\n", encoding="utf-8")
            (raiz / "lib.rs").write_text("static mut N: u32 = 0;\n",
                                         encoding="utf-8")
            (raiz / "notas.txt").write_text("strcpy(a,b)\n", encoding="utf-8")
            alvo = raiz / "target"
            alvo.mkdir()
            (alvo / "gerado.rs").write_text("static mut M: u32 = 0;\n",
                                            encoding="utf-8")
            rel = auditar_pasta(raiz)
            self.assertEqual(rel["arquivos_analisados"], 2)
            self.assertEqual(rel["total"], 2)

    def test_pasta_inexistente(self):
        with self.assertRaises(ValueError):
            auditar_pasta("/nao/existe/mesmo-447")

    def test_arquivo_unico(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "x.rs"
            caminho.write_text("static mut N: u32 = 0;\n", encoding="utf-8")
            rel = auditar_pasta(caminho)
            self.assertEqual(rel["total"], 1)
            self.assertEqual(rel["achados"][0]["arquivo"], "x.rs")


class TestGraficoEAssets(unittest.TestCase):
    def test_grafico_byte_a_byte(self):
        esperado = (RAIZ / "assets" / "grafico.svg").read_text(encoding="utf-8")
        self.assertEqual(gerar_svg(), esperado)

    def test_assets_existem(self):
        for nome in ("logo.svg", "grafico.svg", "demo.gif", "print.png"):
            caminho = RAIZ / "assets" / nome
            self.assertTrue(caminho.is_file() and caminho.stat().st_size > 0, nome)


class TestWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manipulador)
        cls.porta = cls.servidor.server_address[1]
        cls.fio = threading.Thread(target=cls.servidor.serve_forever, daemon=True)
        cls.fio.start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def _pedir(self, rota, dados=None, metodo=None):
        url = f"http://127.0.0.1:{self.porta}{rota}"
        corpo = None
        cabecalhos = {}
        if dados is not None:
            corpo = dados if isinstance(dados, bytes) else \
                json.dumps(dados).encode("utf-8")
            cabecalhos["Content-Type"] = "application/json"
        pedido = urllib.request.Request(url, data=corpo, headers=cabecalhos,
                                        method=metodo)
        try:
            with urllib.request.urlopen(pedido, timeout=5) as resposta:
                return resposta.status, resposta.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8")

    def test_pagina_e_saude_e_demo(self):
        status, corpo = self._pedir("/")
        self.assertEqual(status, 200)
        self.assertIn("PONTEIRO", corpo)
        self.assertIn("lupa", corpo)
        status, corpo = self._pedir("/api/saude")
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(corpo)["ok"])
        status, corpo = self._pedir("/api/demo")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(corpo)["total"], 25)

    def test_scan_trecho_e_pasta(self):
        status, corpo = self._pedir(
            "/api/scan", {"codigo": "static mut N: u32 = 0;\n",
                          "arquivo": "x.rs"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(corpo)["total"], 1)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.c").write_text(
                "void f(char *m) { printf(m); }\n", encoding="utf-8")
            status, corpo = self._pedir("/api/scan", {"pasta": tmp})
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(corpo)["total"], 1)

    def test_erros_400_404_405(self):
        self.assertEqual(self._pedir("/nada")[0], 404)
        self.assertEqual(self._pedir("/api/scan")[0], 405)
        self.assertEqual(self._pedir("/api/demo", {}, metodo="POST")[0], 405)
        self.assertEqual(self._pedir("/api/scan", b"{quebrado")[0], 400)
        self.assertEqual(self._pedir("/api/scan", {})[0], 400)
        self.assertEqual(self._pedir(
            "/api/scan", {"pasta": "/nao/existe-447"})[0], 400)
        self.assertEqual(self._pedir(
            "/api/scan", {"codigo": "x", "arquivo": "x.py"})[0], 400)
        self.assertEqual(self._pedir(
            "/api/scan", {"pasta": ".", "codigo": "x"})[0], 400)

    def test_pagina_sem_cdn(self):
        html = pagina()
        self.assertNotIn("http://", html.replace("http://127.0.0.1", ""))
        self.assertNotIn("https://", html)
        self.assertNotIn("<script src", html)
        self.assertNotIn("<link", html)


if __name__ == "__main__":
    unittest.main()
