# Registro de mudanças

## 1.0.0 — 2026-12-14

- Primeira versão do ARA 447 Ponteiro: auditor heurístico local de
  código nativo em Python 3.12, só biblioteca padrão.
- Regras para C/C++: funções perigosas sem limite, cópia sem tamanho
  conferido, formato vulnerável, alocação sem checagem de `NULL`, uso
  após `free`, retorno de endereço local, desreferência de parâmetro
  sem checagem, aritmética de ponteiro, casts em estilo C,
  `reinterpret_cast`, `const_cast`, inteiro-para-ponteiro e `alloca`.
- Regras para Rust: `unsafe` com e sem justificativa `SAFETY`,
  fronteira FFI `extern "C"` com e sem contrato, ponteiro cru,
  `transmute`, operações sem checagem e `static mut`.
- CLI `demo`/`scan`/`serve`/`grafico`/`help`, API JSON local em
  `127.0.0.1:4470` e interface de relógio de bolso aberto sobre a
  bancada de madeira, com lupa sobre cada achado.
- Demonstração determinística: 5 arquivos, 104 linhas, 25 achados
  (17 alta, 6 média, 2 baixa), risco 100/100.
