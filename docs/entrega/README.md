# Entrega final — estrutura e geração do PDF

A entrega final é **um único PDF** com as Sprints 1 a 12, identificado com o número
do grupo e o nome do projeto. Esta pasta guarda as fontes em Markdown; o PDF é gerado
por `tools/gerar_pdf_entrega.py`.

O enunciado oficial da Sprint 12 é a fonte principal e prevalece sobre a TH-62.

## Arquivos

| Arquivo | Conteúdo |
| --- | --- |
| `entrega.json` | Dados da capa (grupo, projeto, subtítulo, curso, turma, disciplina e disciplina integrada, instituição, professores, integrantes, cidade e ano) e ordem das partes. |
| `integrantes.local.json` | **Não versionado** (o repositório é público). Matrículas dos integrantes, no formato `{"matriculas": {"Nome completo como em entrega.json": "01234567"}}`. Se existir, o gerador mostra a matrícula na capa e troca a lista de integrantes da Sprint 1 por uma tabela com nome, matrícula e papel. Sem ele, o PDF sai sem matrículas. Cada clone precisa pôr o caminho em `.git/info/exclude`. |
| `traininghub-simbolo.png` | Símbolo do logo sobre fundo transparente, usado na capa. Derivado de `public/images/traininghub-logo.png`: fundo escuro removido e "T" em azul-marinho (#0F172A). |
| `sprint-01.md` a `sprint-11.md` | Uma seção por Sprint, seguindo os itens "O documento deverá incluir" de cada enunciado. |
| `sprint-12.md` | Versão final: descrição, evidências, correções de bugs, code freeze, repositório, vídeos, modelo de registro do ensaio e ajustes finais. |

As imagens ficam em `docs/img/` e são citadas com caminho relativo, por exemplo
`![Login (desktop)](../img/th66-login-1440.png)`. Se o arquivo não existir, o PDF mostra
um quadro "Print pendente" com o caminho esperado.

Os prints `manual-*`, `sprintNN-*` e `entrega-*` foram capturados em 04/12/2026 com o
Chrome headless, a partir do pacote do CI com o `public/` da `main` (`a2e60f9`), num
banco temporário com os dados de demonstração. Os prints de terminal mostram a saída
real dos comandos. Os prints `entrega-ci-v1.0.0.png` e `entrega-release-v1.0.0.png`
vêm das páginas públicas do GitHub (CI do commit da tag e release `v1.0.0`).

## Regras de preenchimento

- Campos a completar estão como `[PREENCHER: ...]`. Seções inteiras a escrever têm o
  comentário `<!-- PENDENTE: ... -->`, que não aparece no PDF.
- **Não afirmar que algo estava pronto numa Sprint se não estava.** Use as datas dos
  merges (`git log --merges --first-parent origin/main`) e os `docs/TH-*.md` para situar cada entrega.
- Cada Sprint começa em página nova. Use `##` para as seções; o gerador numera como
  `<sprint>.<n>` e as lista no sumário.

## Markdown aceito

Títulos (`#` a `####`), parágrafos, listas (com aninhamento e `[ ]`/`[x]`), tabelas,
blocos de código, citações (`>`), linha horizontal, imagens, links, `**negrito**`,
`*itálico*` e `` `código` ``. HTML solto não é interpretado.

## Diagramas Mermaid

Blocos ` ```mermaid ` (diagramas de classes, MER, modelo relacional, casos de uso) são
desenhados no PDF pelo `mermaid.min.js`. O arquivo não fica no repositório. Para obtê-lo
(uma vez, com Node.js instalado):

```powershell
cd C:\Projetos\trainingHub\build
npm pack mermaid@11
tar -xzf (Get-ChildItem mermaid-*.tgz).Name package/dist/mermaid.min.js
New-Item -ItemType Directory -Force entrega | Out-Null
Move-Item package\dist\mermaid.min.js entrega\mermaid.min.js
```

Também é possível apontar outro caminho com a variável `MERMAID_JS`. Sem o arquivo, o
PDF sai com o código do diagrama e um aviso. A versão testada foi a 11.17.2.

## Gerar o PDF

Requisitos: Python 3 (só biblioteca padrão) e Google Chrome 131 ou mais novo. Para
outro navegador baseado no Chromium, defina `CHROME` com o caminho do executável.

```powershell
python tools\gerar_pdf_entrega.py           # rascunho: lista as pendências e gera mesmo assim
python tools\gerar_pdf_entrega.py --final   # recusa enquanto houver [PREENCHER] ou PENDENTE
```

Saída em `build/entrega/` (ignorado pelo Git):

- `entrega-final.html`: documento intermediário, útil para conferir no navegador;
- `Grupo-<n>-TrainingHub-Entrega-Final.pdf`: o PDF (`Grupo-XX-...` enquanto o número
  do grupo não estiver preenchido).

Como funciona:

1. Converte cada `.md` em HTML e monta capa, sumário e partes.
2. Imprime capa, sumário e cada parte separadamente com o Chrome headless e conta as
   páginas de cada um.
3. Imprime o documento completo, com a página inicial de cada Sprint no sumário.
4. Avisa se o total de páginas final for diferente do previsto pela medição.

A numeração vai no rodapé, à direita, a partir da capa (que é a página 1, sem número
impresso). O rodapé esquerdo traz "TrainingHub — Entrega final".
