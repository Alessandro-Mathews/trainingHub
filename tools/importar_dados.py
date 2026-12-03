"""Importa dados do TrainingHub a partir de um arquivo JSON, usando somente a API existente.

Uso:
    python tools/importar_dados.py arquivo.json --url http://127.0.0.1:8080 \
        --academia-id 1 --email admin@exemplo.com [--dry-run] [--senha-stdin]

A senha e pedida com getpass (ou lida da entrada padrao com --senha-stdin) e nunca e
impressa nem salva. Login, permissoes e validacoes sao os da propria API: o usuario
precisa ser ADMIN ou GESTOR da academia informada.

Secoes opcionais, processadas nesta ordem: exercicios, planos, treinos, restricoes,
atribuicoes. A importacao e idempotente: o que ja existe e reutilizado. Antes de
escrever, o arquivo inteiro e validado e todas as referencias sao resolvidas; se algo
estiver errado, nada e gravado. Nao ha transacao: se a API recusar um item no meio da
importacao, o que ja foi criado permanece, e rodar de novo completa o restante.
"""

import argparse
import getpass
import http.cookiejar
import json
import sys
import urllib.error
import urllib.request

GRUPOS = ("Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
          "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas")
CATEGORIAS = ("lesao", "condicao", "limitacao", "outra")
SECOES = ("exercicios", "planos", "treinos", "restricoes", "atribuicoes")
ESPACOS = " \t\r\n\f\v"

# Campos aceitos em cada item: nome -> obrigatorio?
CAMPOS = {
    "exercicios": {"nome": True, "grupo_muscular": True, "descricao": False},
    "planos": {"nome": True, "descricao": False, "valor_centavos": True, "duracao_dias": True},
    "treinos": {"nome": True, "descricao": False, "exercicios": False},
    "composicao": {"exercicio": True, "series": True, "repeticoes": True, "descanso_segundos": False, "ordem": True},
    "restricoes": {"aluno_email": True, "categoria": True, "grupo_muscular": True, "descricao": False},
    "atribuicoes": {"aluno_email": True, "treino": True},
}


class ErroImportacao(Exception):
    """Erro que encerra a importacao com uma mensagem para o usuario."""


class ErroApi(ErroImportacao):
    def __init__(self, metodo, caminho, status, mensagem):
        super().__init__(f"{metodo} {caminho} -> HTTP {status}: {mensagem}")
        self.status = status


# ---------------------------------------------------------------- leitura e validacao local

def ler_arquivo(caminho):
    def sem_duplicatas(pares):
        objeto = {}
        for chave, valor in pares:
            if chave in objeto:
                raise ErroImportacao(f"Chave JSON duplicada: '{chave}'")
            objeto[chave] = valor
        return objeto

    def constante_invalida(nome):
        raise ErroImportacao(f"Valor JSON invalido: {nome}")

    try:
        with open(caminho, encoding="utf-8") as arquivo:
            return json.load(arquivo, object_pairs_hook=sem_duplicatas, parse_constant=constante_invalida)
    except OSError as erro:
        raise ErroImportacao(f"Nao foi possivel ler '{caminho}': {erro.strerror}") from None
    except (json.JSONDecodeError, UnicodeDecodeError) as erro:
        raise ErroImportacao(f"JSON invalido em '{caminho}': {erro}") from None


def texto_valido(valor):
    if not isinstance(valor, str) or "\x00" in valor:
        return False
    try:
        valor.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def validar(dados):
    """Devolve a lista de erros encontrados no arquivo, cada um indicando o item."""
    erros = []
    if not isinstance(dados, dict):
        return ["A raiz do arquivo deve ser um objeto JSON."]
    for chave in dados:
        if chave not in SECOES:
            erros.append(f"Secao desconhecida: '{chave}'. Secoes aceitas: {', '.join(SECOES)}.")

    def campos(item, rotulo, esquema):
        if not isinstance(item, dict):
            erros.append(f"{rotulo}: deve ser um objeto.")
            return False
        for chave in item:
            if chave not in esquema:
                erros.append(f"{rotulo}: campo desconhecido '{chave}'.")
        for chave, obrigatorio in esquema.items():
            if obrigatorio and chave not in item:
                erros.append(f"{rotulo}: campo obrigatorio '{chave}' ausente.")
        return True

    def nome(item, campo, rotulo):
        valor = item.get(campo)
        if campo in item and (not texto_valido(valor) or not valor.strip(ESPACOS)):
            erros.append(f"{rotulo}: '{campo}' deve ser um texto nao vazio.")
            return None
        return valor if isinstance(valor, str) else None

    def descricao(item, rotulo):
        valor = item.get("descricao")
        if valor is not None and not texto_valido(valor):
            erros.append(f"{rotulo}: 'descricao' deve ser texto ou null.")

    def grupo(item, rotulo):
        if "grupo_muscular" in item and item["grupo_muscular"] not in GRUPOS:
            erros.append(f"{rotulo}: grupo_muscular '{item['grupo_muscular']}' nao e canonico. "
                         f"Use exatamente um de: {', '.join(GRUPOS)}.")

    def numero(item, campo, minimo, rotulo, opcional=False):
        if campo not in item or (opcional and item[campo] is None):
            return
        if not inteiro(item[campo]) or item[campo] < minimo or item[campo] > 2**63 - 1:
            erros.append(f"{rotulo}: '{campo}' deve ser inteiro >= {minimo}.")

    def lista(secao):
        valor = dados.get(secao, [])
        if not isinstance(valor, list):
            erros.append(f"Secao '{secao}' deve ser uma lista.")
            return []
        return valor

    vistos = set()
    for indice, item in enumerate(lista("exercicios")):
        rotulo = f"exercicios[{indice}]"
        if not campos(item, rotulo, CAMPOS["exercicios"]):
            continue
        valor = nome(item, "nome", rotulo)
        descricao(item, rotulo)
        grupo(item, rotulo)
        if valor in vistos:
            erros.append(f"{rotulo}: exercicio '{valor}' repetido no arquivo.")
        vistos.add(valor)

    vistos = set()
    for indice, item in enumerate(lista("planos")):
        rotulo = f"planos[{indice}]"
        if not campos(item, rotulo, CAMPOS["planos"]):
            continue
        valor = nome(item, "nome", rotulo)
        descricao(item, rotulo)
        numero(item, "valor_centavos", 0, rotulo)
        numero(item, "duracao_dias", 1, rotulo)
        if valor in vistos:
            erros.append(f"{rotulo}: plano '{valor}' repetido no arquivo.")
        vistos.add(valor)

    vistos = set()
    for indice, item in enumerate(lista("treinos")):
        rotulo = f"treinos[{indice}]"
        if not campos(item, rotulo, CAMPOS["treinos"]):
            continue
        valor = nome(item, "nome", rotulo)
        descricao(item, rotulo)
        if valor in vistos:
            erros.append(f"{rotulo}: treino '{valor}' repetido no arquivo.")
        vistos.add(valor)
        composicao = item.get("exercicios", [])
        if not isinstance(composicao, list):
            erros.append(f"{rotulo}: 'exercicios' deve ser uma lista.")
            continue
        exercicios, ordens = set(), set()
        for posicao, parte in enumerate(composicao):
            sub = f"{rotulo} ('{valor}').exercicios[{posicao}]"
            if not campos(parte, sub, CAMPOS["composicao"]):
                continue
            referencia = nome(parte, "exercicio", sub)
            numero(parte, "series", 1, sub)
            numero(parte, "repeticoes", 1, sub)
            numero(parte, "descanso_segundos", 0, sub, opcional=True)
            numero(parte, "ordem", 1, sub)
            if referencia in exercicios:
                erros.append(f"{sub}: exercicio '{referencia}' repetido no mesmo treino.")
            exercicios.add(referencia)
            if inteiro(parte.get("ordem")) and parte["ordem"] in ordens:
                erros.append(f"{sub}: ordem {parte['ordem']} repetida no mesmo treino.")
            ordens.add(parte.get("ordem"))

    vistos = set()
    for indice, item in enumerate(lista("restricoes")):
        rotulo = f"restricoes[{indice}]"
        if not campos(item, rotulo, CAMPOS["restricoes"]):
            continue
        email = nome(item, "aluno_email", rotulo)
        grupo(item, rotulo)
        if "categoria" in item and item["categoria"] not in CATEGORIAS:
            erros.append(f"{rotulo}: categoria '{item['categoria']}' invalida. Use: {', '.join(CATEGORIAS)}.")
        texto = item.get("descricao")
        if texto is not None and (not texto_valido(texto) or not texto.strip(ESPACOS) or len(texto) > 1000):
            erros.append(f"{rotulo}: 'descricao' deve ser null ou texto nao vazio com ate 1000 caracteres.")
        chave = (email, item.get("categoria"), item.get("grupo_muscular"), texto)
        if chave in vistos:
            erros.append(f"{rotulo}: restricao repetida no arquivo.")
        vistos.add(chave)

    vistos = set()
    for indice, item in enumerate(lista("atribuicoes")):
        rotulo = f"atribuicoes[{indice}]"
        if not campos(item, rotulo, CAMPOS["atribuicoes"]):
            continue
        email = nome(item, "aluno_email", rotulo)
        nome(item, "treino", rotulo)
        if email in vistos:
            erros.append(f"{rotulo}: aluno '{email}' tem mais de uma atribuicao (um aluno possui um unico treino atual).")
        vistos.add(email)
    return erros


# ---------------------------------------------------------------- cliente HTTP

class Api:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.cliente = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def chamar(self, metodo, caminho, corpo=None):
        dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8") if corpo is not None else None
        cabecalhos = {"Content-Type": "application/json"} if corpo is not None else {}
        requisicao = urllib.request.Request(self.url + caminho, data=dados, method=metodo, headers=cabecalhos)
        try:
            with self.cliente.open(requisicao, timeout=30) as resposta:
                return json.loads(resposta.read().decode("utf-8") or "null")
        except urllib.error.HTTPError as erro:
            try:
                conteudo = json.loads(erro.read().decode("utf-8"))
                mensagem = conteudo.get("erro") or conteudo.get("message") or str(conteudo)
            except (ValueError, AttributeError):
                mensagem = erro.reason
            raise ErroApi(metodo, caminho, erro.code, mensagem) from None
        except urllib.error.URLError as erro:
            raise ErroImportacao(f"Nao foi possivel conectar a {self.url}: {erro.reason}") from None


# ---------------------------------------------------------------- planejamento

class Plano:
    """Estado atual lido da API e acoes calculadas antes de qualquer escrita."""

    def __init__(self):
        self.acoes = []        # (secao, rotulo, tipo, executar)
        self.problemas = []    # erros de referencia que impedem a importacao
        self.avisos = []
        self.exercicios = {}   # nome -> {"id": int|None, "ativo": bool}
        self.treinos = {}      # nome -> {"id": int|None, "ativo": bool}
        self.alunos = {}       # email -> aluno_id

    def acao(self, secao, rotulo, tipo, executar=None):
        self.acoes.append((secao, rotulo, tipo, executar))


def unico(registros, nome, tipo, plano):
    encontrados = [r for r in registros if r["nome"] == nome]
    if len(encontrados) > 1:
        plano.problemas.append(f"Ha {len(encontrados)} {tipo}s chamados '{nome}' na academia; o nome e ambiguo.")
    return encontrados[0] if encontrados else None


def planejar(api, dados, academia):
    plano = Plano()

    # Exercicios: nome unico por academia (TH-43).
    existentes = api.chamar("GET", "/api/exercicios")
    for registro in existentes:
        plano.exercicios[registro["nome"]] = {"id": registro["id"], "ativo": registro["ativo"]}
    for item in dados.get("exercicios", []):
        rotulo = f"exercicio '{item['nome']}'"
        atual = next((r for r in existentes if r["nome"] == item["nome"]), None)
        if atual:
            if atual["grupo_muscular"] != item["grupo_muscular"]:
                plano.avisos.append(f"{rotulo}: ja existe com grupo '{atual['grupo_muscular']}'; mantido como esta.")
            plano.acao("exercicios", rotulo, "reutilizar" + ("" if atual["ativo"] else " (inativo)"))
            continue
        plano.exercicios[item["nome"]] = {"id": None, "ativo": True}
        corpo = {"nome": item["nome"], "grupo_muscular": item["grupo_muscular"], "descricao": item.get("descricao")}

        def criar(corpo=corpo):
            plano.exercicios[corpo["nome"]]["id"] = api.chamar("POST", "/api/exercicios", corpo)["id"]
        plano.acao("exercicios", rotulo, "criar", criar)

    # Planos: nome unico por academia (TH-36).
    if dados.get("planos"):
        existentes = api.chamar("GET", "/api/planos")
        for item in dados["planos"]:
            rotulo = f"plano '{item['nome']}'"
            atual = next((r for r in existentes if r["nome"] == item["nome"]), None)
            if atual:
                plano.acao("planos", rotulo, "reutilizar" + ("" if atual["ativo"] else " (inativo)"))
                continue
            corpo = {key: item.get(key) for key in ("nome", "descricao", "valor_centavos", "duracao_dias")}
            plano.acao("planos", rotulo, "criar", lambda corpo=corpo: api.chamar("POST", "/api/planos", corpo))

    # Treinos e composicao (TH-44/45). Nomes de treino podem repetir na API; aqui precisam ser unicos.
    precisa_treinos = dados.get("treinos") or dados.get("atribuicoes")
    existentes = api.chamar("GET", "/api/treinos") if precisa_treinos else []
    for registro in existentes:
        if sum(r["nome"] == registro["nome"] for r in existentes) == 1:
            plano.treinos[registro["nome"]] = {"id": registro["id"], "ativo": registro["ativo"]}
    for item in dados.get("treinos", []):
        rotulo = f"treino '{item['nome']}'"
        atual = unico(existentes, item["nome"], "treino", plano)
        composicao = []
        if atual:
            plano.acao("treinos", rotulo, "reutilizar" + ("" if atual["ativo"] else " (inativo)"))
            composicao = api.chamar("GET", f"/api/treinos/{atual['id']}/exercicios")
        else:
            plano.treinos[item["nome"]] = {"id": None, "ativo": True}
            corpo = {"nome": item["nome"], "descricao": item.get("descricao")}

            def criar(corpo=corpo):
                plano.treinos[corpo["nome"]]["id"] = api.chamar("POST", "/api/treinos", corpo)["id"]
            plano.acao("treinos", rotulo, "criar", criar)
        presentes = {parte["exercicio_id"]: parte for parte in composicao}
        ocupadas = {parte["ordem"]: parte["exercicio_id"] for parte in composicao}
        for parte in item.get("exercicios", []):
            sub = f"{rotulo} / exercicio '{parte['exercicio']}' (ordem {parte['ordem']})"
            exercicio = plano.exercicios.get(parte["exercicio"])
            if exercicio is None:
                plano.problemas.append(f"{sub}: exercicio nao existe no arquivo nem na academia.")
                continue
            if exercicio["id"] is not None and exercicio["id"] in presentes:
                plano.acao("composicao", sub, "reutilizar")
                continue
            if not exercicio["ativo"]:
                plano.problemas.append(f"{sub}: exercicio inativo nao pode entrar em uma composicao.")
                continue
            if parte["ordem"] in ocupadas:
                plano.problemas.append(f"{sub}: a ordem {parte['ordem']} ja e usada por outro exercicio do treino.")
                continue

            def adicionar(nome_treino=item["nome"], parte=parte):
                corpo = {"exercicio_id": plano.exercicios[parte["exercicio"]]["id"], "series": parte["series"],
                         "repeticoes": parte["repeticoes"], "ordem": parte["ordem"]}
                if parte.get("descanso_segundos") is not None:
                    corpo["descanso_segundos"] = parte["descanso_segundos"]
                api.chamar("POST", f"/api/treinos/{plano.treinos[nome_treino]['id']}/exercicios", corpo)
            plano.acao("composicao", sub, "criar", adicionar)

    # Alunos por e-mail: /api/usuarios traz o e-mail; /api/alunos liga usuario_id ao aluno.
    emails = {item["aluno_email"] for secao in ("restricoes", "atribuicoes") for item in dados.get(secao, [])}
    if emails:
        usuarios = {u["email"]: u["id"] for u in api.chamar("GET", f"/api/usuarios?academia_id={academia}")}
        alunos = {a["usuario_id"]: a["id"] for a in api.chamar("GET", "/api/alunos")}
        for email in sorted(emails):
            if email not in usuarios:
                plano.problemas.append(f"aluno '{email}': nenhum usuario com este e-mail na academia.")
            elif usuarios[email] not in alunos:
                plano.problemas.append(f"aluno '{email}': o usuario existe, mas nao esta cadastrado como Aluno.")
            else:
                plano.alunos[email] = alunos[usuarios[email]]

    # Restricoes (TH-47): igualdade por aluno + categoria + grupo + descricao, ativas ou inativas.
    cache = {}
    for item in dados.get("restricoes", []):
        email = item["aluno_email"]
        rotulo = f"restricao {item['categoria']}/{item['grupo_muscular']} de '{email}'"
        if email not in plano.alunos:
            continue
        aluno = plano.alunos[email]
        if aluno not in cache:
            cache[aluno] = api.chamar("GET", f"/api/alunos/{aluno}/restricoes")
        igual = next((r for r in cache[aluno] if r["categoria"] == item["categoria"]
                      and r["grupo_muscular"] == item["grupo_muscular"] and r["descricao"] == item.get("descricao")), None)
        if igual:
            plano.acao("restricoes", rotulo, "reutilizar" + ("" if igual["ativo"] else " (inativa, nao reativada)"))
            continue
        corpo = {"categoria": item["categoria"], "grupo_muscular": item["grupo_muscular"],
                 "descricao": item.get("descricao")}
        plano.acao("restricoes", rotulo, "criar",
                   lambda aluno=aluno, corpo=corpo: api.chamar("POST", f"/api/alunos/{aluno}/restricoes", corpo))

    # Atribuicoes (TH-46): um treino atual por aluno.
    for item in dados.get("atribuicoes", []):
        email = item["aluno_email"]
        rotulo = f"atribuicao de '{item['treino']}' a '{email}'"
        treino = plano.treinos.get(item["treino"])
        if treino is None:
            if not any(r["nome"] == item["treino"] for r in existentes):
                plano.problemas.append(f"{rotulo}: treino nao existe no arquivo nem na academia.")
            elif not any(t.get("nome") == item["treino"] for t in dados.get("treinos", [])):
                plano.problemas.append(f"{rotulo}: ha mais de um treino com este nome na academia.")
            continue
        if email not in plano.alunos:
            continue
        aluno = plano.alunos[email]
        atual = api.chamar("GET", f"/api/alunos/{aluno}/treino")["treino"]
        if atual and treino["id"] is not None and atual["id"] == treino["id"]:
            plano.acao("atribuicoes", rotulo, "reutilizar")
            continue
        if not treino["ativo"]:
            plano.problemas.append(f"{rotulo}: treino inativo nao pode ser atribuido.")
            continue
        tipo = "substituir" if atual else "criar"
        if atual:
            plano.avisos.append(f"{rotulo}: substitui o treino atual '{atual['nome']}'.")
        plano.acao("atribuicoes", rotulo, tipo, lambda aluno=aluno, nome_treino=item["treino"]: api.chamar(
            "PUT", f"/api/alunos/{aluno}/treino", {"treino_id": plano.treinos[nome_treino]["id"]}))
    return plano


# ---------------------------------------------------------------- execucao

def resumo(contagem, erros):
    print("\nResumo:")
    for secao in ("exercicios", "planos", "treinos", "composicao", "restricoes", "atribuicoes"):
        valores = contagem.get(secao)
        if valores:
            print(f"  {secao:<12} criados: {valores['criados']:>3}   reutilizados: {valores['reutilizados']:>3}")
    print(f"  erros: {erros}")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Importa dados do TrainingHub pela API a partir de um JSON.")
    parser.add_argument("arquivo", help="arquivo JSON com as secoes a importar")
    parser.add_argument("--url", default="http://127.0.0.1:8080", help="endereco do servidor (padrao: %(default)s)")
    parser.add_argument("--academia-id", type=int, required=True, help="academia do login")
    parser.add_argument("--email", required=True, help="e-mail de um ADMIN ou GESTOR da academia")
    parser.add_argument("--dry-run", action="store_true", help="valida e mostra o plano, sem escrever")
    parser.add_argument("--senha-stdin", action="store_true",
                        help="le a senha da primeira linha da entrada padrao (para automacao)")
    args = parser.parse_args(argv)

    try:
        dados = ler_arquivo(args.arquivo)
        erros = validar(dados)
        if erros:
            print(f"O arquivo tem {len(erros)} erro(s) de validacao; nada foi enviado:", file=sys.stderr)
            for erro in erros:
                print(f"  - {erro}", file=sys.stderr)
            return 2

        senha = sys.stdin.readline().rstrip("\r\n") if args.senha_stdin else getpass.getpass("Senha: ")
        api = Api(args.url)
        try:
            api.chamar("POST", "/api/auth/login", {"academia_id": args.academia_id, "email": args.email, "senha": senha})
        except ErroApi as erro:
            raise ErroImportacao(f"Falha no login de '{args.email}' na academia {args.academia_id}: "
                                 f"HTTP {erro.status}.") from None
        finally:
            senha = None

        plano = planejar(api, dados, args.academia_id)
        for aviso in plano.avisos:
            print(f"Aviso: {aviso}")
        if plano.problemas:
            print(f"Referencias com problema ({len(plano.problemas)}); nada foi gravado:", file=sys.stderr)
            for problema in plano.problemas:
                print(f"  - {problema}", file=sys.stderr)
            return 3

        contagem = {}
        prefixo = "[dry-run] " if args.dry_run else ""
        for secao, rotulo, tipo, executar in plano.acoes:
            valores = contagem.setdefault(secao, {"criados": 0, "reutilizados": 0})
            if tipo.startswith("reutilizar"):
                print(f"{prefixo}reutilizado  {rotulo}{tipo[len('reutilizar'):]}")
                valores["reutilizados"] += 1
                continue
            if args.dry_run:
                verbo = "criaria" if tipo == "criar" else "substituiria"
            else:
                verbo = "criado" if tipo == "criar" else "substituido"
                try:
                    executar()
                except ErroApi as erro:
                    print(f"\nErro em {rotulo}: {erro}", file=sys.stderr)
                    print("A importacao parou. O que ja foi criado permanece; corrija e rode de novo.", file=sys.stderr)
                    resumo(contagem, 1)
                    return 1
            print(f"{prefixo}{verbo:<12} {rotulo}")
            valores["criados"] += 1
        resumo(contagem, 0)
        if args.dry_run:
            print("Dry-run: nada foi gravado.")
        return 0
    except ErroImportacao as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrompido.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
