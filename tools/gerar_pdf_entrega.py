"""Gera o PDF da entrega final a partir de docs/entrega/*.md.

Uso (PowerShell ou MSYS2, com Python 3 e Google Chrome instalados):

    python tools/gerar_pdf_entrega.py            # rascunho: avisa o que falta preencher
    python tools/gerar_pdf_entrega.py --final    # recusa se houver [PREENCHER] ou PENDENTE

Saída em build/entrega/: o HTML intermediário e o PDF
"Grupo-<n>-TrainingHub-Entrega-Final.pdf".

Só usa a biblioteca padrão do Python. O Markdown aceito é o subconjunto usado em
docs/entrega/: títulos, parágrafos, listas (inclusive aninhadas e com [ ]/[x]),
tabelas, blocos de código, citações, linhas horizontais, imagens, links, negrito,
itálico e código em linha. Imagem cujo arquivo não existe vira um quadro
"Print pendente" com o caminho esperado.

O PDF é impresso pelo Chrome headless. A numeração das páginas usa as margin boxes
de @page (Chrome 131 ou mais novo). Cada parte começa em página nova; o número de
páginas de cada parte é medido numa primeira passada, e o sumário recebe a página
inicial de cada Sprint.

Matrículas: se existir docs/entrega/integrantes.local.json (fora do Git, porque o
repositório é público), a matrícula aparece na capa e na identificação da equipe da
Sprint 1. Formato: {"matriculas": {"Nome completo como em entrega.json": "01234567"}}.
Sem o arquivo, o PDF sai sem matrículas.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTREGA = ROOT / 'docs' / 'entrega'
# Links relativos para arquivos do repositório viram links para o GitHub (lido de entrega.json).
REPOSITORIO = 'https://github.com/Alessandro-Mathews/trainingHub'
OUT = ROOT / 'build' / 'entrega'
INTEGRANTES_LOCAL = ENTREGA / 'integrantes.local.json'
LIMITE_LINHA_CAPA = 62  # caracteres; acima disso, a matrícula vai para uma linha menor abaixo do nome
BLOCO_INTEGRANTES = re.compile(r'<!-- integrantes:inicio.*?-->.*?<!-- integrantes:fim -->', re.S)
CHROME_CANDIDATES = [
    os.environ.get('CHROME', ''),
    r'C:\Program Files\Google\Chrome\Application\chrome.exe',
    r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
    r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
    'google-chrome', 'chromium', 'chromium-browser',
]
PENDENCIA = re.compile(r'\[PREENCHER[^\]]*\]|<!--\s*PENDENTE[^>]*-->')

CSS = r'''
@page { size: A4; margin: 22mm 20mm 20mm 25mm;
  @bottom-right { content: counter(page); font: 9pt "Segoe UI", Arial, sans-serif; color: #64748B; }
  @bottom-left { content: "TrainingHub — Entrega final"; font: 9pt "Segoe UI", Arial, sans-serif; color: #94A3B8; } }
@page capa { margin: 30mm 20mm 20mm 30mm; @bottom-right { content: none; } @bottom-left { content: none; } }
* { box-sizing: border-box; }
body { font: 10.5pt/1.5 "Segoe UI", Arial, sans-serif; color: #0F172A; margin: 0; }
/* Capa no padrão acadêmico (ABNT): margens 3 cm (topo, esquerda) e 2 cm (base, direita). */
.capa { page: capa; height: 246mm; display: flex; flex-direction: column; justify-content: space-between;
  text-align: center; font-size: 12pt; line-height: 1.5; color: #000; }
.capa .topo, .capa .integrantes, .capa .rodape { text-transform: uppercase; }
.capa .topo strong { font-weight: 700; }
.capa .simbolo { width: 25mm; display: block; margin: 0 auto 5mm; }
.capa .titulo { font-size: 20pt; font-weight: 700; color: #0F172A; text-transform: uppercase; letter-spacing: .5pt; }
.capa .linha { width: 40mm; border-top: 1.2pt solid #22C55E; margin: 4mm auto; }
.capa .subtitulo { font-size: 14pt; text-wrap: balance; }
.capa .integrante { white-space: nowrap; }
.capa .integrante .matricula { font-size: 10pt; color: #334155; margin-bottom: 1mm; }
.capa .natureza { margin-left: 50%; text-align: justify; font-size: 11pt; line-height: 1.4; hyphens: auto; }
.sumario .repositorio { font-size: 10pt; color: #334155; margin: -3mm 0 6mm; }
.parte { break-before: page; }
h1 { font-size: 20pt; border-bottom: 3px solid #22C55E; padding-bottom: 2mm; margin: 0 0 6mm; }
h2 { font-size: 14pt; margin: 8mm 0 3mm; break-after: avoid; }
h3 { font-size: 11.5pt; margin: 6mm 0 2mm; break-after: avoid; }
h4 { font-size: 10.5pt; margin: 4mm 0 2mm; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
table { border-collapse: collapse; width: 100%; margin: 3mm 0 4mm; font-size: 9pt; break-inside: auto; }
tr { break-inside: avoid; }
th, td { border: 1px solid #CBD5E1; padding: 1.5mm 2mm; text-align: left; vertical-align: top; }
td code, p code, li code { overflow-wrap: anywhere; }
th { background: #E2E8F0; }
code { font-family: Consolas, "Courier New", monospace; font-size: 9pt; background: #F1F5F9; padding: 0 1mm; border-radius: 2px; }
pre { background: #F1F5F9; border: 1px solid #E2E8F0; padding: 3mm; font-size: 8.5pt; white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { border-left: 3px solid #22C55E; margin: 3mm 0; padding: 1mm 4mm; color: #334155; background: #F7F9FC; }
figure { margin: 4mm 0; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; max-height: 120mm; border: 1px solid #E2E8F0; }
figcaption { font-size: 9pt; color: #475569; margin-top: 1mm; }
.print-pendente { border: 2px dashed #94A3B8; padding: 10mm 4mm; color: #475569; background: #F7F9FC; }
ul.tarefas { list-style: none; padding-left: 4mm; }
figure.diagrama { break-inside: avoid; }
pre.mermaid { background: none; border: 0; padding: 0; text-align: center; }
pre.mermaid svg { max-width: 100%; max-height: 225mm; height: auto; }
pre.mermaid-ausente { font-size: 7.5pt; }
pre.mermaid-ausente::before { content: "Diagrama Mermaid (renderizador ausente: ver docs/entrega/README.md)"; display: block; font-weight: 600; margin-bottom: 2mm; }
a { color: #16A34A; text-decoration: none; }
hr { border: 0; border-top: 1px solid #CBD5E1; margin: 6mm 0; }
.sumario h1 { margin-bottom: 8mm; }
.sumario ol { list-style: none; padding: 0; margin: 0; }
.sumario li.nivel1 { font-weight: 600; margin-top: 2.5mm; display: flex; }
.sumario li.nivel2 { margin-left: 8mm; font-size: 9.5pt; color: #334155; }
.sumario li.nivel1 a { flex: 1; color: #0F172A; }
.sumario li.nivel1 .pagina { margin-left: 3mm; }
.sumario li.nivel1 a::after { content: ""; }
'''


# ---------------- Markdown (subconjunto) ----------------

def inline(text, base):
    codes = []

    def keep_code(match):
        codes.append(f'<code>{html.escape(match.group(1))}</code>')
        return f'\x00{len(codes) - 1}\x00'

    text = re.sub(r'`([^`]+)`', keep_code, text)
    text = html.escape(text, quote=False)
    text = re.sub(r'&lt;(https?://[^&\s]+)&gt;', lambda m: f'<a href="{m.group(1)}">{m.group(1)}</a>', text)
    text = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', lambda m: image(m.group(1), m.group(2), base, inline_only=True), text)
    text = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: f'<a href="{html.escape(link_href(html.unescape(m.group(2)), base))}">{m.group(1)}</a>', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', text)
    text = re.sub(r'(?<![\w])_(?!\s)(.+?)(?<!\s)_(?![\w])', r'<em>\1</em>', text)
    return re.sub('\x00(\\d+)\x00', lambda m: codes[int(m.group(1))], text)


def link_href(target, base):
    """Aponta links relativos (../manual-tecnico.md#apis) para o arquivo no GitHub, branch main."""
    if re.match(r'^(https?:|mailto:|#)', target):
        return target
    caminho, sep, fragmento = target.partition('#')
    try:
        relativo = (base / caminho).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return target
    return f'{REPOSITORIO}/blob/main/{relativo}{sep}{fragmento}'


def image(alt, src, base, inline_only=False):
    path = (base / src).resolve()
    alt_html = html.escape(alt)
    if path.is_file():
        body = f'<img src="{path.as_uri()}" alt="{alt_html}">'
    else:
        body = (f'<div class="print-pendente"><strong>Print pendente</strong><br>{alt_html}<br>'
                f'<code>{html.escape(src)}</code></div>')
    return body if inline_only else f'<figure>{body}<figcaption>{alt_html}</figcaption></figure>'


def table(lines, base):
    def cells(line):
        line = line.strip()
        if line.startswith('|'):
            line = line[1:]
        if line.endswith('|'):
            line = line[:-1]
        return [cell.strip() for cell in re.split(r'(?<!\\)\|', line)]

    head = ''.join(f'<th>{inline(cell, base)}</th>' for cell in cells(lines[0]))
    rows = ''.join('<tr>' + ''.join(f'<td>{inline(cell, base)}</td>' for cell in cells(line)) + '</tr>'
                   for line in lines[2:])
    return f'<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'


ITEM = re.compile(r'^(\s*)([-*]|\d+\.)\s+(.*)$')


def lists(lines, base):
    """Listas aninhadas por indentação; continuação = linha mais indentada que o marcador."""
    items = []
    for line in lines:
        match = ITEM.match(line)
        if match:
            items.append([len(match.group(1)), match.group(2)[-1] == '.', match.group(3)])
        elif items and line.strip():
            items[-1][2] += ' ' + line.strip()
    out, stack = [], []

    def open_list(indent, ordered, first_text):
        tag = 'ol' if ordered else 'ul'
        tasks = ' class="tarefas"' if re.match(r'\[[ xX]\]\s', first_text) else ''
        out.append(f'<{tag}{tasks}>')
        stack.append((indent, tag))

    for indent, ordered, text in items:
        while stack and indent < stack[-1][0]:
            out.append(f'</li></{stack.pop()[1]}>')
        if not stack or indent > stack[-1][0]:
            open_list(indent, ordered, text)
        else:
            out.append('</li>')
        task = re.match(r'\[([ xX])\]\s+(.*)$', text)
        if task:
            mark = '☑' if task.group(1) in 'xX' else '☐'
            out.append(f'<li>{mark} {inline(task.group(2), base)}')
        else:
            out.append(f'<li>{inline(text, base)}')
    while stack:
        out.append(f'</li></{stack.pop()[1]}>')
    return ''.join(out)


def markdown(text, base, numero, headings):
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    lines = text.splitlines()
    out, i, h2 = [], 0, 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith('```'):
            j = i + 1
            while j < len(lines) and not lines[j].startswith('```'):
                j += 1
            code = html.escape('\n'.join(lines[i + 1:j]))
            if line.strip() == '```mermaid':
                out.append(f'<figure class="diagrama"><pre class="mermaid">{code}</pre></figure>')
            else:
                out.append('<pre><code>' + code + '</code></pre>')
            i = j + 1
            continue
        heading = re.match(r'^(#{1,4})\s+(.*)$', line)
        if heading:
            level, title = len(heading.group(1)), heading.group(2).strip()
            anchor = f'p{numero}-{len(headings)}'
            if level == 2:
                h2 += 1
                title = f'{numero}.{h2} {title}'
            if level <= 2:
                headings.append((level, title, anchor))
            out.append(f'<h{level} id="{anchor}">{inline(title, base)}</h{level}>')
            i += 1
            continue
        if re.match(r'^\s*(-{3,}|\*{3,})\s*$', line):
            out.append('<hr>')
            i += 1
            continue
        if line.lstrip().startswith('|') and i + 1 < len(lines) and re.match(r'^\s*\|?[\s:|-]+\|?\s*$', lines[i + 1]):
            j = i
            while j < len(lines) and lines[j].lstrip().startswith('|'):
                j += 1
            out.append(table(lines[i:j], base))
            i = j
            continue
        if line.startswith('>'):
            j = i
            while j < len(lines) and lines[j].startswith('>'):
                j += 1
            quoted = [re.sub(r'^>\s?', '', item) for item in lines[i:j]]
            out.append('<blockquote>' + '<br>'.join(inline(item, base) for item in quoted) + '</blockquote>')
            i = j
            continue
        if ITEM.match(line):
            j = i
            while j < len(lines):
                if ITEM.match(lines[j]) or (lines[j].startswith((' ', '\t')) and lines[j].strip()):
                    j += 1
                elif not lines[j].strip() and j + 1 < len(lines) and ITEM.match(lines[j + 1]):
                    j += 1
                else:
                    break
            out.append(lists(lines[i:j], base))
            i = j
            continue
        alone = re.match(r'^!\[([^\]]*)\]\(([^)\s]+)\)\s*$', line)
        if alone:
            out.append(image(alone.group(1), alone.group(2), base))
            i += 1
            continue
        j = i
        while (j < len(lines) and lines[j].strip() and not lines[j].startswith(('#', '```', '>', '|'))
               and not ITEM.match(lines[j])):
            j += 1
        out.append('<p>' + inline(' '.join(item.strip() for item in lines[i:j]), base) + '</p>')
        i = j
    return '\n'.join(out)


# ---------------- Documento ----------------

def capa(meta):
    # Símbolo do logo sobre fundo transparente (derivado de public/images/traininghub-logo.png).
    simbolo = ROOT / 'docs' / 'entrega' / 'traininghub-simbolo.png'
    simbolo_html = f'<img class="simbolo" src="{simbolo.as_uri()}" alt="">' if simbolo.is_file() else ''
    esc = lambda value: html.escape(str(value))
    matriculas = meta.get('matriculas')
    if matriculas:
        linhas = []
        for nome in meta['integrantes']:
            if len(nome) + 3 + len(matriculas[nome]) <= LIMITE_LINHA_CAPA:
                linhas.append(f'<div class="integrante">{esc(nome)} — {esc(matriculas[nome])}</div>')
            else:
                linhas.append(f'<div class="integrante">{esc(nome)}<div class="matricula">{esc(matriculas[nome])}</div></div>')
        integrantes = ''.join(linhas)
    else:
        integrantes = '<br>'.join(esc(nome) for nome in meta['integrantes'])
    professores = ' e '.join(esc(nome) for nome in meta['professores'])
    natureza = (f"Documento de entrega final das Sprints 1 a 12 do Grupo {esc(meta['grupo'])}, apresentado à "
                f"disciplina de {esc(meta['disciplina'])}, em integração com {esc(meta['disciplina_integrada'])}, "
                f"sob orientação dos professores {professores}.")
    return f'''<section class="capa" lang="pt-BR">
<div class="topo"><strong>{esc(meta['instituicao'])}</strong><br>Curso de {esc(meta['curso'])} — Turma {esc(meta['turma'])}</div>
<div class="integrantes">{integrantes}</div>
<div>{simbolo_html}<div class="titulo">{esc(meta['projeto'])}</div><div class="linha"></div>
<div class="subtitulo">{esc(meta['subtitulo'])}</div></div>
<div class="natureza">{natureza}</div>
<div class="rodape">{esc(meta['cidade'])}<br>{esc(meta['ano'])}</div>
</section>'''


def sumario(headings_by_part, pages):
    items = []
    for (numero, headings), page in zip(headings_by_part, pages):
        for level, title, anchor in headings:
            if level == 1:
                items.append(f'<li class="nivel1"><a href="#{anchor}">{inline(title, ROOT)}</a>'
                             f'<span class="pagina">{page}</span></li>')
            else:
                items.append(f'<li class="nivel2"><a href="#{anchor}">{inline(title, ROOT)}</a></li>')
    repositorio = html.escape(REPOSITORIO)
    return (f'<section class="sumario parte"><h1>Sumário</h1>'
            f'<p class="repositorio">Repositório: <a href="{repositorio}">{repositorio}</a></p>'
            f'<ol>{"".join(items)}</ol></section>')


def carregar_matriculas(meta):
    """Lê integrantes.local.json, se existir; exige uma matrícula numérica para cada integrante."""
    if not INTEGRANTES_LOCAL.is_file():
        return None
    dados = json.loads(INTEGRANTES_LOCAL.read_text(encoding='utf-8'))
    matriculas = {str(nome): str(valor).strip() for nome, valor in dados.get('matriculas', {}).items()}
    faltam = [nome for nome in meta['integrantes'] if not matriculas.get(nome, '').isdigit()]
    if faltam:
        sys.exit(f'{INTEGRANTES_LOCAL.name}: matrícula ausente ou inválida para: {", ".join(faltam)}')
    return matriculas


def tabela_integrantes(meta):
    """Tabela Markdown da identificação da equipe, com matrícula e papel."""
    linhas = ['| Nome | Matrícula | Papel |', '| --- | --- | --- |']
    for nome in meta['integrantes']:
        linhas.append(f"| {nome} | {meta['matriculas'][nome]} | {meta.get('papeis', {}).get(nome, '—')} |")
    return 'Integrantes:\n\n' + '\n'.join(linhas) + '\n'


def mermaid_js():
    """mermaid.min.js local: variável MERMAID_JS ou build/entrega/mermaid.min.js."""
    for candidate in (os.environ.get('MERMAID_JS', ''), str(OUT / 'mermaid.min.js')):
        if candidate and Path(candidate).is_file():
            return Path(candidate).resolve()
    return None


def documento(body):
    script = ''
    if 'class="mermaid"' in body:
        local = mermaid_js()
        if local:
            script = (f'<script src="{local.as_uri()}"></script><script>mermaid.initialize({{startOnLoad: true, '
                      "theme: 'neutral', securityLevel: 'strict', flowchart: {htmlLabels: true}});</script>")
        else:
            body = body.replace('<pre class="mermaid">', '<pre class="mermaid-ausente">')
    return (f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>TrainingHub — Entrega final</title>'
            f'<style>{CSS}</style></head><body>{body}{script}</body></html>')


def chrome():
    for candidate in CHROME_CANDIDATES:
        if candidate and (Path(candidate).is_file() or shutil.which(candidate)):
            return shutil.which(candidate) or candidate
    sys.exit('Chrome/Edge não encontrado. Defina a variável CHROME com o caminho do executável.')


def imprimir(browser, html_file, pdf_file):
    with tempfile.TemporaryDirectory(prefix='th-entrega-') as profile:
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--no-first-run', f'--user-data-dir={profile}',
                        '--no-pdf-header-footer', '--allow-file-access-from-files', '--virtual-time-budget=20000',
                        f'--print-to-pdf={pdf_file}', html_file.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    if not pdf_file.is_file():
        sys.exit(f'O Chrome não gerou {pdf_file}.')


def paginas(pdf_file):
    return len(re.findall(rb'/Type\s*/Page(?![s\w])', pdf_file.read_bytes()))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--final', action='store_true', help='falha se houver campo [PREENCHER] ou seção PENDENTE')
    args = parser.parse_args()

    global REPOSITORIO
    meta = json.loads((ENTREGA / 'entrega.json').read_text(encoding='utf-8'))
    REPOSITORIO = meta['repositorio'].rstrip('/')
    meta['matriculas'] = carregar_matriculas(meta)
    print('Matrículas:', f'{INTEGRANTES_LOCAL.name} encontrado' if meta['matriculas'] else 'sem arquivo local (PDF sem matrículas)')
    pendencias = [f'entrega.json: {value}' for value in PENDENCIA.findall(json.dumps(meta, ensure_ascii=False))]
    partes = []
    for parte in meta['partes']:
        source = (ENTREGA / parte['arquivo']).read_text(encoding='utf-8')
        if meta['matriculas']:
            source = BLOCO_INTEGRANTES.sub(lambda _: tabela_integrantes(meta), source)
        pendencias += [f"{parte['arquivo']}: {item}" for item in PENDENCIA.findall(source)]
        headings = []
        body = markdown(source, ENTREGA, parte['numero'], headings)
        partes.append((parte['numero'], headings, f'<section class="parte">{body}</section>'))

    if pendencias:
        print(f'{len(pendencias)} pendência(s):')
        for item in pendencias:
            print('  -', ' '.join(item.split()))
        if args.final:
            sys.exit('Versão final recusada: preencha os campos acima.')

    OUT.mkdir(parents=True, exist_ok=True)
    if any('class="mermaid"' in bloco for _, _, bloco in partes) and not mermaid_js():
        print('Aviso: há diagramas Mermaid, mas mermaid.min.js não foi encontrado; eles sairão como código.')
        print('  Veja "Diagramas Mermaid" em docs/entrega/README.md.')
    browser = chrome()
    # 1ª passada: páginas da capa, do sumário e de cada parte, impressas separadamente.
    medidas = []
    blocos = [capa(meta), sumario([(n, h) for n, h, _ in partes], ['000'] * len(partes))] + [b for _, _, b in partes]
    for index, bloco in enumerate(blocos):
        bloco = bloco.replace('class="parte"', 'class=""', 1) if index else bloco
        medida_html = OUT / f'medida-{index}.html'
        medida_pdf = OUT / f'medida-{index}.pdf'
        medida_html.write_text(documento(bloco), encoding='utf-8')
        imprimir(browser, medida_html, medida_pdf)
        medidas.append(paginas(medida_pdf))
        medida_html.unlink()
        medida_pdf.unlink()
    inicio, starts = 1 + medidas[0] + medidas[1], []
    for count in medidas[2:]:
        starts.append(inicio)
        inicio += count

    # 2ª passada: documento completo com o sumário numerado.
    final_html = OUT / 'entrega-final.html'
    body = capa(meta) + sumario([(n, h) for n, h, _ in partes], starts) + ''.join(b for _, _, b in partes)
    final_html.write_text(documento(body), encoding='utf-8')
    grupo = re.sub(r'\W+', '', str(meta['grupo'])) or 'XX'
    if PENDENCIA.search(str(meta['grupo'])):
        grupo = 'XX'
    final_pdf = OUT / f'Grupo-{grupo}-TrainingHub-Entrega-Final.pdf'
    imprimir(browser, final_html, final_pdf)
    total = paginas(final_pdf)
    esperado = inicio - 1
    print(f'PDF: {final_pdf} ({total} páginas)')
    if total != esperado:
        print(f'Aviso: a medição previu {esperado} páginas; confira os números do sumário.')


if __name__ == '__main__':
    main()
