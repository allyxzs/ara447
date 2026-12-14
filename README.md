# ARA 447 Ponteiro

<p align="center"><img src="assets/logo.svg" alt="Logo do ARA 447 Ponteiro: relógio de bolso de latão com engrenagens visíveis, algarismos romanos e ponteiros como agulhas" width="180"></p>

<p align="center"><strong>Cada ponteiro, sob a lupa.</strong></p>

<p align="center"><img src="assets/demo.gif" alt="Demonstração do ARA 447 Ponteiro: a tampa gravada do relógio de bolso abre na dobradiça, as engrenagens giram, os ponteiros varrem até o risco 100 e a ficha de serviço enche de achados, cada um sob a lupa do relojoeiro" width="820"></p>

Auditor **heurístico e 100% local** de código nativo, em Python 3.12
só com a biblioteca padrão. Aponte para uma pasta com C, C++ ou Rust
e o Ponteiro lê o código **como texto** — nunca compila, nunca
executa, nunca carrega o código auditado — procurando o que costuma
dar defeito de memória: ponteiro desreferenciado sem checagem,
`unsafe` sem justificativa, fronteira FFI sem contrato e cast que
reinterpreta bits sem dizer nada a ninguém.

![Interface do Ponteiro: relógio de bolso aberto sobre a bancada de madeira, tampa gravada à esquerda, engrenagens à mostra no mostrador, ponteiros apontando o risco e ficha de serviço com uma lupa sobre cada achado](assets/print.png)

## O que ele procura

### C e C++

| Tipo | O que é | Severidade |
|---|---|---|
| `funcao-perigosa` | `strcpy`, `strcat`, `sprintf`, `vsprintf`, `gets`, `stpcpy` — cópia/formatação sem limite | alta |
| `copia-sem-tamanho-conferido` | `memcpy`/`memmove` sem `sizeof` visível na linha | média |
| `formato-vulneravel` | `printf(msg)` — a variável vira a string de formato | alta |
| `alocacao-sem-checagem` | `malloc`/`calloc`/`realloc` usado sem checagem de `NULL` nas 4 linhas seguintes | média |
| `uso-apos-free` | ponteiro desreferenciado/indexado depois de `free()`, sem reatribuição | alta |
| `retorno-endereco-local` | `return local;` / `return &x;` — endereço pendurado ao sair da função | alta |
| `deref-sem-checagem` | parâmetro-ponteiro desreferenciado sem checagem de `NULL` antes, na função | média |
| `aritmetica-ponteiro` | `p++`, `p += n`, `p = p + n` sem fronteira visível | baixa |
| `cast-estilo-c` | `(char *)p` — cast de ponteiro sem dizer a intenção | média |
| `reinterpret-cast` | `reinterpret_cast<...>` reinterpreta os bits | alta |
| `const-cast` | `const_cast<...>` remove o `const` | alta |
| `inteiro-para-ponteiro` | `(void *)0x4000` — inteiro virando endereço | alta |
| `alloca` | alocação na pilha sem checagem de estouro | média |

### Rust

| Tipo | O que é | Severidade |
|---|---|---|
| `unsafe-sem-justificativa` | `unsafe { }`, `unsafe fn/impl/trait` sem comentário `SAFETY` nas 3 linhas anteriores | alta |
| `bloco-unsafe-documentado` | `unsafe` com justificativa `SAFETY` registrada (revise se continua verdadeira) | média |
| `ffi-sem-fronteira` | `extern "C"` sem contrato `SAFETY` — fronteira FFI sem fronteira segura | alta |
| `ffi-documentada` | `extern "C"` com contrato registrado | baixa |
| `ponteiro-cru` | `*const`/`*mut` fora da assinatura `extern` (lá já conta como FFI, sem duplicar) | alta |
| `transmute` | `transmute` reinterpreta bits entre tipos | alta |
| `operacao-crua` | `get_unchecked`, `unwrap_unchecked`, `new_unchecked`, `from_raw_parts`, `from_raw`, `assume_init`, `set_len`, `ptr::read/write/copy`… | alta |
| `static-mut` | estado global mutável sem sincronização | alta |

Detalhes que evitam alarme falso:

- padrão dentro de comentário (`//`, `/* */`) ou de string **não** é
  acusado — o texto é limpo antes da leitura, mantendo os números de
  linha;
- `snprintf` não é `sprintf`, `printf("%s", msg)` não é formato
  vulnerável e `memcpy` com `sizeof` na linha passa;
- parâmetro checado com `if (!p)`, `if (p == NULL)`, `assert(p)` etc.
  antes da desreferência não é acusado;
- `free(b); b = NULL;` encerra o rastro do uso-após-free;
- `unsafe`/`extern "C"` **com** `// SAFETY:` por perto descem de
  severidade em vez de sumir — a justificativa também merece revisão;
- `.git/`, `target/`, `node_modules/`, `vendor/`, `build/` e afins
  não são lidos; binários (byte NUL), links simbólicos e arquivos
  acima de 1 MB são pulados; teto de 5.000 arquivos por varredura;
- o risco vai de 0 a 100 (alta = 18, média = 7, baixa = 2, com teto)
  e o veredito é *ponteiro no lugar*, *relógio atrasando* ou
  *ponteiro solto* — é para onde o ponteiro dos minutos aponta.

## Demonstração (valores reais)

`bin/ara447 demo` audita cinco fontes **falsas e óbvias** embutidas
(três com defeitos de propósito, duas escritas do jeito seguro), em
memória, sem tocar o disco. Saída determinística:

```text
== ARA 447 Ponteiro — demonstração com fontes falsas ==
arquivos analisados: 5 (104 linhas)
achados: 25 (alta 17, média 6, baixa 2)
risco: 100/100 — ponteiro solto

[ALTA ] src/fronteira.rs:3           ffi-sem-fronteira              extern "C" sem comentário SAFETY: fronteira FFI sem contrato
[ALTA ] src/fronteira.rs:7           static-mut                     static mut: estado global mutável sem sincronização
[ALTA ] src/fronteira.rs:9           ponteiro-cru                   ponteiro cru (*const/*mut) fora de uma fronteira mínima
[ALTA ] src/fronteira.rs:9           unsafe-sem-justificativa       unsafe sem comentário SAFETY nas 3 linhas anteriores
[ALTA ] src/fronteira.rs:10          unsafe-sem-justificativa       unsafe sem comentário SAFETY nas 3 linhas anteriores
[ALTA ] src/fronteira.rs:13          ponteiro-cru                   ponteiro cru (*const/*mut) fora de uma fronteira mínima
[ALTA ] src/fronteira.rs:14          operacao-crua                  operação sem checagem (get_unchecked, from_raw_parts, assume_init…)
[ALTA ] src/fronteira.rs:14          unsafe-sem-justificativa       unsafe sem comentário SAFETY nas 3 linhas anteriores
[ALTA ] src/fronteira.rs:18          transmute                      transmute reinterpreta bits entre tipos sem checagem
[ALTA ] src/fronteira.rs:18          unsafe-sem-justificativa       unsafe sem comentário SAFETY nas 3 linhas anteriores
[ALTA ] src/motor.c:6                funcao-perigosa                função de cópia/formatação sem limite de tamanho
[MEDIA] src/motor.c:7                copia-sem-tamanho-conferido    memcpy/memmove sem sizeof visível na linha
[MEDIA] src/motor.c:11               deref-sem-checagem             parâmetro-ponteiro desreferenciado sem checagem de NULL antes, na função
[BAIXA] src/motor.c:15               aritmetica-ponteiro            aritmética de ponteiro sem fronteira visível
[MEDIA] src/motor.c:16               deref-sem-checagem             parâmetro-ponteiro desreferenciado sem checagem de NULL antes, na função
[MEDIA] src/motor.c:20               alocacao-sem-checagem          resultado de malloc/calloc/realloc usado sem checagem de NULL próxima
[ALTA ] src/motor.c:23               uso-apos-free                  ponteiro usado depois de free(), sem reatribuição
[ALTA ] src/motor.c:29               retorno-endereco-local         retorno de endereço de variável local (pendurado ao sair da função)
[ALTA ] src/motor.c:33               formato-vulneravel             printf com a própria variável como formato
[ALTA ] src/motor.c:37               inteiro-para-ponteiro          inteiro convertido diretamente em ponteiro
[ALTA ] src/ponte.cpp:4              reinterpret-cast               reinterpret_cast reinterpreta os bits sem checagem
[ALTA ] src/ponte.cpp:6              const-cast                     const_cast remove const; escrever pode ser comportamento indefinido
[MEDIA] src/ponte.cpp:7              cast-estilo-c                  cast de ponteiro em estilo C, sem dizer a intenção
[BAIXA] src/seguro.rs:3              ffi-documentada                extern "C" com contrato SAFETY registrado
[MEDIA] src/seguro.rs:16             bloco-unsafe-documentado       unsafe com justificativa SAFETY registrada

Heurística de leitura: confira cada achado sob a lupa antes de mexer no código.
```

Repare nos dois arquivos seguros: `src/seguro.c` rende **zero**
achados e `src/seguro.rs` rende só os dois registros documentados
(`ffi-documentada` e `bloco-unsafe-documentado`).

![Gráfico dos achados da demonstração por tipo](assets/grafico.svg)

O gráfico é gerado pelo próprio código: `bin/ara447 grafico` tem de
reproduzir `assets/grafico.svg` **byte a byte** (a CI confere).

## Como usar

Requer Python 3.12+. Sem dependências, sem instalação:

```sh
./bin/ara447 demo                  # demonstração embutida
./bin/ara447 scan ~/meu-projeto    # audita uma pasta (ou um arquivo)
./bin/ara447 scan ~/meu-projeto --json
./bin/ara447 serve                 # http://127.0.0.1:4470
./bin/ara447 grafico               # regrava assets/grafico.svg
./bin/ara447 help
```

Ou pelo `Makefile` (`make demo`, `make scan PASTA=~/meu-projeto`,
`make serve`, `make grafico`, `make testes`, `make ajuda`).

Na interface web — um relógio de bolso aberto sobre a bancada de
madeira, com tampa gravada, engrenagens girando e uma lupa sobre cada
achado — dá para auditar uma pasta desta máquina ou colar um trecho
(o nome do arquivo decide a linguagem: `.c`, `.h`, `.cpp`, `.cc`,
`.cxx`, `.hpp`, `.hh`, `.hxx` ou `.rs`).

### API JSON (só em 127.0.0.1:4470)

| Rota | Método | Resposta |
|---|---|---|
| `/` | GET | a interface do relógio de bolso |
| `/api/saude` | GET | `{"ok": true, "servico": "ara447-ponteiro", ...}` |
| `/api/demo` | GET | relatório da demonstração |
| `/api/scan` | POST `{"pasta": "/caminho"}` | relatório da pasta |
| `/api/scan` | POST `{"codigo": "...", "arquivo": "trecho.rs"}` | relatório do trecho |

Erros são JSON `{"erro": "..."}`: **400** para corpo inválido, pasta
inexistente ou extensão não suportada; **404** para rota desconhecida;
**405** para método errado numa rota conhecida. O corpo do POST tem
teto de 256 KB.

Cada achado traz `arquivo`, `linha`, `tipo`, `severidade`,
`linguagem`, o `trecho` da linha (cortado em 110 caracteres),
`explicacao` e `sugestao`. O relatório traz ainda
`arquivos_analisados`, `linhas_analisadas`, `total`,
`por_severidade`, `por_tipo`, `por_linguagem`, `risco` e `veredito`.

## Privacidade

- Tudo roda **nesta máquina**: o servidor escuta só em
  `127.0.0.1:4470`, sem contas, sem telemetria, sem CDN, sem nenhuma
  chamada de rede externa — as fontes são as do sistema.
- O código auditado é lido como texto e **nunca** compilado,
  executado ou carregado; a auditoria não escreve nada na pasta
  auditada.
- Os trechos dos achados aparecem só para você, no seu terminal e na
  sua interface local.

## Limitações (leia antes de confiar)

Isto é uma **heurística de leitura** — expressões regulares mais um
pouco de contexto de linhas vizinhas —, não uma análise de fluxo, não
um compilador e não um provador:

- **falsos positivos acontecem**: um `memcpy` com tamanho correto vindo
  de outra linha, um ponteiro já validado pelo chamador, um
  `reinterpret_cast` perfeitamente alinhado — tudo isso é acusado do
  mesmo jeito, porque a ferramenta não sabe o que você sabe;
- **falsos negativos também**: defeito que atravessa funções, macros
  que escondem o padrão, ponteiro que escapa por uma struct, `unsafe`
  gerado por macro — a lupa não vê o que não está escrito na linha;
- a checagem de `NULL` só é reconhecida em formas comuns
  (`if (!p)`, `p == NULL`, `assert(p)`…) e dentro da mesma função;
- não substitui `clippy`, `-fsanitize=address,undefined`, Miri,
  revisão humana nem testes — é a primeira passada rápida antes
  deles, para decidir onde olhar de perto.

Cada achado é um convite a olhar sob a lupa, não um veredito.

## Estrutura

```text
bin/ara447              lançador (Python 3.12, só biblioteca padrão)
src/ponteiro.py         regras, varredura e demonstração embutida
src/cli.py              demo / scan / serve / grafico / help
src/web.py              relógio de bolso aberto + API JSON local
src/grafico.py          SVG determinístico da demonstração
tests/test_ponteiro.py  suíte de testes (unittest)
tools/make_assets.py    gera print.png e demo.gif (PIL, 820x460)
assets/                 logo.svg, demo.gif, print.png, grafico.svg
```

## Testes

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

A suíte trava os valores-âncora da demonstração (5 arquivos, 104
linhas, 25 achados — 17 alta, 6 média, 2 baixa — risco 100/100),
exercita cada família de regra nos dois sentidos (acusa o defeito,
poupa o jeito seguro), confere o gráfico byte a byte e sobe o
servidor numa porta efêmera para testar 200/400/404/405.

## Licença

MIT © 2026 allyxzs — veja [LICENSE](LICENSE).
