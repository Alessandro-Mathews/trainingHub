"""TH-61: validacao integrada antes da entrega. Um fluxo E2E curto pela API real,
com servidor e SQLite temporarios e duas academias.

So o bootstrap usa SQL (migrations, as duas academias e o primeiro ADMIN de cada).
Todo o resto e criado pela API: usuarios, Instrutor, Aluno, vinculo, Plano,
Matricula, Exercicios, Restricao, Treino, Recomendacao e atribuicao.
"""

from contextlib import closing
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "TH24-test-password"
NEW_PASSWORD = "TH61-senha-fluxo"
A, B = 1, 2**53 + 1  # a academia B usa um ID acima de 2^53
SECRET = "TH61-descricao-sigilosa"
AG, AGI = {"ADMIN", "GESTOR"}, {"ADMIN", "GESTOR", "INSTRUTOR"}


def ids(value):
    """Todos os valores de chaves terminadas em id, recursivamente."""
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if (key == "id" or key.endswith("_id")) and type(item) is int:
                found.add(item)
            found |= ids(item)
    elif isinstance(value, list):
        for item in value:
            found |= ids(item)
    return found


def run():
    development = ROOT / "data/traininghub.db"
    before = hashlib.sha256(development.read_bytes()).digest() if development.exists() else None
    env = dict(os.environ)
    env["PATH"] = str(ROOT / "build") + os.pathsep + env["PATH"]
    checked = 0
    try:
        encoded = subprocess.check_output([str(ROOT / "build/security-tests/security_tests.exe"),
                                           "--fixture-hash"], env=env, text=True).strip()

        def safe(content):
            assert not any(secret in content for secret in (PASSWORD.encode(), NEW_PASSWORD.encode(),
                encoded.encode(), b'"senha_hash"', b'"senha"', b"$argon2id$")), "Credential exposed"

        with tempfile.TemporaryDirectory(prefix="th61-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "fluxos.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    result = db.execute(statement, values).fetchall()
                    db.commit()
                    return result

            # Bootstrap: migrations 001-014, duas academias e o primeiro ADMIN de cada.
            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    db.executescript(migration.read_text(encoding="utf-8"))
                admin_role = db.execute("SELECT id FROM perfil WHERE nome='Administrador'").fetchone()[0]
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)", [(A, "Academia Norte"), (B, "Academia Sul")])
                db.executemany("INSERT INTO usuario(academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,?,?)",
                               [(A, admin_role, "Norte Admin", "admin@norte.test", encoded),
                                (B, admin_role, "Sul Admin", "admin@sul.test", encoded)])
                db.commit()

            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
            config["listeners"] = [{"address": "127.0.0.1", "port": port}]
            config["db_clients"][0]["filename"] = database.as_posix()
            config["db_clients"][0]["connection_number"] = 3
            config["app"]["document_root"] = (ROOT / "public").as_posix()
            (directory / "config.json").write_text(json.dumps(config), encoding="utf-8")
            base = f"http://127.0.0.1:{port}"
            anonymous = urllib.request.build_opener()

            def request(method, endpoint, body=None, expected=200, actor=None):
                nonlocal checked
                raw = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
                req = urllib.request.Request(base + endpoint, method=method, data=raw,
                                             headers={"Content-Type": "application/json"} if raw is not None else {})
                try:
                    response = (actor or anonymous).open(req, timeout=20)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, endpoint, response.code, expected, content)
                    safe(content)
                    checked += 1
                    return json.loads(content) if content else None

            def login(email, academy, password=NEW_PASSWORD, expected=200):
                actor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                value = request("POST", "/api/auth/login", {"academia_id": academy, "email": email,
                                                            "senha": password}, expected, actor)
                if expected == 200:
                    assert value["academiaId"] == academy
                return actor

            def me(actor, role):
                value = request("GET", "/api/auth/me", actor=actor)
                assert value["role"] == role, value
                return value

            def cadastrar_academia(admin, academy, prefix):
                """ADMIN cadastra pela API: Gestor, Instrutor, Aluno, vinculo, Plano e Matricula."""
                me(admin, "ADMIN")
                assert [a["id"] for a in request("GET", "/api/academias", actor=admin)] == [academy]
                perfis = {p["nome"]: p["id"] for p in request("GET", "/api/perfis", actor=admin)}
                tenant = {"academia": academy}
                for role, nome in (("gestor", "Gestor"), ("instrutor", "Instrutor"), ("aluno", "Aluno")):
                    user = request("POST", "/api/usuarios", {"academia_id": academy, "perfil_id": perfis[nome],
                        "nome": f"{prefix} {nome}", "email": f"{role}@{prefix.lower()}.test", "senha": NEW_PASSWORD}, 201, admin)
                    assert user["academia_id"] == academy and user["ativo"] is True
                    tenant[f"usuario_{role}"] = user["id"]
                tenant["instrutor"] = request("POST", "/api/instrutores", {"usuario_id": tenant["usuario_instrutor"]}, 201, admin)["id"]
                tenant["aluno"] = request("POST", "/api/alunos", {"usuario_id": tenant["usuario_aluno"]}, 201, admin)["id"]
                request("PUT", f"/api/alunos/{tenant['aluno']}/instrutor", {"instrutor_id": tenant["instrutor"]}, 200, admin)
                assert request("GET", f"/api/alunos/{tenant['aluno']}/instrutor", actor=admin)["instrutor_id"] == tenant["instrutor"]
                plano = request("POST", "/api/planos", {"nome": f"{prefix} Mensal", "descricao": "Plano do fluxo",
                                                         "valor_centavos": 9990, "duracao_dias": 30}, 201, admin)
                tenant["plano"] = plano["id"]
                matricula = request("POST", "/api/matriculas", {"aluno_id": tenant["aluno"], "plano_id": plano["id"]}, 201, admin)
                assert (matricula["nome_plano_contratado"], matricula["valor_contratado_centavos"]) == (f"{prefix} Mensal", 9990)
                tenant["matricula"] = matricula["id"]
                actors = {"ADMIN": admin}
                for role in ("gestor", "instrutor", "aluno"):
                    actors[role.upper()] = login(f"{role}@{prefix.lower()}.test", academy)
                    tenant[f"me_{role}"] = me(actors[role.upper()], role.upper())
                tenant["usuarios"] = {tenant[f"usuario_{r}"] for r in ("gestor", "instrutor", "aluno")}
                return tenant, actors

            with (directory / "server.log").open("w+b") as log:
                server = subprocess.Popen([str(ROOT / "build/traininghub.exe")], cwd=directory, env=env,
                    stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                try:
                    for _ in range(100):
                        try:
                            request("GET", "/api/health")
                            break
                        except urllib.error.URLError:
                            if server.poll() is not None:
                                raise RuntimeError("Isolated TH-61 server failed to start")
                            time.sleep(.1)
                    else:
                        raise RuntimeError("Isolated TH-61 server startup timed out")

                    # Login: sem sessao, senha errada e academia errada recebem 401.
                    request("GET", "/api/auth/me", expected=401)
                    login("admin@norte.test", A, "senha-errada", 401)
                    login("admin@norte.test", B, PASSWORD, 401)
                    admin_a, admin_b = login("admin@norte.test", A, PASSWORD), login("admin@sul.test", B, PASSWORD)

                    # Academia A: cadastro administrativo pela API e login dos quatro perfis.
                    norte, atores_a = cadastrar_academia(admin_a, A, "Norte")
                    gestor_a, instrutor_a, aluno_a = (atores_a[r] for r in ("GESTOR", "INSTRUTOR", "ALUNO"))
                    assert norte["me_instrutor"]["instrutorId"] == norte["instrutor"]
                    aluno = norte["aluno"]
                    exercicios = {}
                    for indice, grupo in enumerate(["Peitoral", "Costas", "Ombros", "Quadríceps", "Glúteos", "Abdômen"]):
                        for n in (1, 2):
                            criado = request("POST", "/api/exercicios", {"nome": f"Norte {grupo} {n}", "grupo_muscular": grupo},
                                             201, admin_a if indice % 2 else gestor_a)
                            exercicios[criado["id"]] = grupo
                    restricao = request("POST", f"/api/alunos/{aluno}/restricoes", {"categoria": "lesao",
                        "grupo_muscular": "Ombros", "descricao": SECRET}, 201, admin_a)

                    # Perfis: amostra da matriz de autorizacao com sessoes reais.
                    for method, endpoint, actor, status in [
                            ("GET", "/api/alunos", None, 401), ("GET", "/api/me/treino", None, 401),
                            ("GET", "/api/alunos", aluno_a, 403), ("GET", "/api/planos", aluno_a, 403),
                            ("GET", "/api/treinos", aluno_a, 403), ("GET", "/api/recomendacoes", aluno_a, 403),
                            ("GET", f"/api/alunos/{aluno}/restricoes", aluno_a, 403),
                            ("GET", "/api/matriculas", instrutor_a, 403), ("GET", "/api/me/treino", instrutor_a, 403),
                            ("GET", "/api/usuarios?academia_id=1", instrutor_a, 403),
                            ("GET", "/api/academias", gestor_a, 403), ("GET", "/api/me/matriculas", gestor_a, 403),
                            ("GET", "/api/me/alunos", gestor_a, 403), ("GET", "/api/me/treino", admin_a, 403)]:
                        request(method, endpoint, None, status, actor)
                    for endpoint, body in [("/api/planos", {"nome": "X", "valor_centavos": 1, "duracao_dias": 1}),
                                           ("/api/exercicios", {"nome": "X", "grupo_muscular": "Peitoral"}),
                                           (f"/api/alunos/{aluno}/restricoes", {"categoria": "outra", "grupo_muscular": "Costas"})]:
                        request("POST", endpoint, body, 403, instrutor_a)
                    request("POST", f"/api/alunos/{aluno}/recomendacoes", {"dias_por_semana": 1, "exercicios_por_dia": 1}, 403, aluno_a)

                    # Instrutor: alunos vinculados, restricao reduzida, treino manual e atribuicao.
                    assert request("GET", "/api/me/alunos", actor=instrutor_a) == [{"id": aluno, "nome": "Norte Aluno", "elegivel": True}]
                    assert request("GET", f"/api/alunos/{aluno}/restricoes", actor=instrutor_a) == [
                        {"id": restricao["id"], "categoria": "lesao", "grupo_muscular": "Ombros"}]
                    manual = request("POST", "/api/treinos", {"nome": "Norte Treino manual"}, 201, instrutor_a)
                    assert manual["responsavel_instrutor_id"] == norte["instrutor"]
                    for ordem, exercicio in enumerate(list(exercicios)[:2], 1):
                        request("POST", f"/api/treinos/{manual['id']}/exercicios", {"exercicio_id": exercicio, "series": 3,
                                "repeticoes": 12, "descanso_segundos": 60, "ordem": ordem}, 201, instrutor_a)
                    request("PUT", f"/api/alunos/{aluno}/treino", {"treino_id": manual["id"]}, 200, instrutor_a)
                    assert request("GET", "/api/me/treino", actor=aluno_a)["treino"]["id"] == manual["id"]

                    # Instrutor: gera a recomendacao, ajusta um item e aprova.
                    rascunho = request("POST", f"/api/alunos/{aluno}/recomendacoes",
                                       {"dias_por_semana": 2, "exercicios_por_dia": 3}, 201, instrutor_a)
                    assert rascunho["status"] == "RASCUNHO" and rascunho["treino_id"] is None and rascunho["itens"]
                    assert "Ombros" not in {i["grupo_muscular"] for i in rascunho["itens"]}
                    assert {i["dia"] for i in rascunho["itens"]} == {1, 2}
                    assert SECRET not in json.dumps(rascunho, ensure_ascii=False)
                    item = rascunho["itens"][0]
                    ajustado = request("PUT", f"/api/recomendacoes/{rascunho['id']}/itens/{item['id']}",
                        {"exercicio_id": item["exercicio_id"], "series": 4, "repeticoes": 10, "descanso_segundos": 90,
                         "ordem": item["ordem"]}, 200, instrutor_a)
                    assert (ajustado["itens"][0]["series"], ajustado["itens"][0]["descanso_segundos"]) == (4, 90)
                    aprovado = request("POST", f"/api/recomendacoes/{rascunho['id']}/aprovar", {"nome": "Norte Treino recomendado"},
                                       200, instrutor_a)
                    recomendacao = aprovado["recomendacao"]
                    assert recomendacao["status"] == "APROVADA" and recomendacao["treino_id"] is not None
                    assert aprovado["atribuicao"]["aluno_id"] == aluno
                    assert aprovado["atribuicao"]["treino_id"] == recomendacao["treino_id"]
                    request("POST", f"/api/recomendacoes/{rascunho['id']}/rejeitar", {}, 409, gestor_a)
                    assert [r["id"] for r in request("GET", "/api/recomendacoes?status=APROVADA", actor=gestor_a)] == [rascunho["id"]]

                    # Aluno: ve o treino aprovado e a propria matricula.
                    treino = request("GET", "/api/me/treino", actor=aluno_a)["treino"]
                    assert (treino["id"], treino["nome"], treino["ativo"]) == (recomendacao["treino_id"], "Norte Treino recomendado", True)
                    assert [(i["exercicio_id"], i["ordem"], i["series"], i["repeticoes"], i["descanso_segundos"])
                            for i in treino["exercicios"]] == [
                        (i["exercicio_id"], i["ordem"], i["series"], i["repeticoes"], i["descanso_segundos"])
                        for i in ajustado["itens"]]
                    matriculas = request("GET", "/api/me/matriculas", actor=aluno_a)
                    assert [(m["id"], m["plano_id"], m["situacao"]) for m in matriculas] == [
                        (norte["matricula"], norte["plano"], "ATIVA")]
                    assert request("GET", f"/api/alunos/{aluno}/treino", actor=gestor_a)["treino"]["id"] == treino["id"]
                    # Logout encerra a sessao do aluno.
                    request("POST", "/api/auth/logout", None, 200, aluno_a)
                    request("GET", "/api/me/treino", expected=401, actor=aluno_a)
                    aluno_a = login("aluno@norte.test", A)

                    # Academia B: mesmo cadastro, mais um treino proprio atribuido ao aluno de B.
                    sul, atores_b = cadastrar_academia(admin_b, B, "Sul")
                    exercicio_b = request("POST", "/api/exercicios", {"nome": "Sul Supino", "grupo_muscular": "Peitoral"}, 201, admin_b)
                    treino_b = request("POST", "/api/treinos", {"nome": "Sul Treino"}, 201, admin_b)
                    request("POST", f"/api/treinos/{treino_b['id']}/exercicios", {"exercicio_id": exercicio_b["id"],
                            "series": 3, "repeticoes": 12, "ordem": 1}, 201, admin_b)
                    request("PUT", f"/api/alunos/{sul['aluno']}/treino", {"treino_id": treino_b["id"]}, 200, admin_b)
                    rascunho_b = request("POST", f"/api/alunos/{sul['aluno']}/recomendacoes",
                                         {"dias_por_semana": 1, "exercicios_por_dia": 1}, 201, atores_b["INSTRUTOR"])
                    assert [i["exercicio_id"] for i in rascunho_b["itens"]] == [exercicio_b["id"]]

                    # Isolamento: nenhum perfil de B le ou altera um recurso de A. Quem tem
                    # permissao recebe 404 (indistinguivel de inexistente); quem nao tem, 403.
                    recursos = [(f"/api/alunos/{aluno}", AG), (f"/api/alunos/{aluno}/instrutor", AG),
                                (f"/api/instrutores/{norte['instrutor']}", AG),
                                (f"/api/usuarios/{norte['usuario_aluno']}?academia_id={B}", AG),
                                (f"/api/planos/{norte['plano']}", AG), (f"/api/matriculas/{norte['matricula']}", AG),
                                (f"/api/alunos/{aluno}/matriculas", AG), (f"/api/exercicios/{next(iter(exercicios))}", AGI),
                                (f"/api/treinos/{treino['id']}", AGI), (f"/api/treinos/{treino['id']}/exercicios", AGI),
                                (f"/api/alunos/{aluno}/treino", AGI), (f"/api/alunos/{aluno}/restricoes", AGI),
                                (f"/api/recomendacoes/{rascunho['id']}", AGI), (f"/api/alunos/{aluno}/recomendacoes", AGI)]
                    for role, actor in atores_b.items():
                        for endpoint, allowed in recursos:
                            request("GET", endpoint, expected=404 if role in allowed else 403, actor=actor)
                        if role in AG:
                            request("GET", f"/api/usuarios?academia_id={A}", expected=403, actor=actor)
                    # Listas de B: so dados de B, nenhum ID ou nome de A.
                    proprios_a = {"/api/alunos": {aluno}, "/api/instrutores": {norte["instrutor"]},
                                  "/api/planos": {norte["plano"]}, "/api/matriculas": {norte["matricula"]},
                                  f"/api/usuarios?academia_id={B}": norte["usuarios"], "/api/exercicios": set(exercicios),
                                  "/api/treinos": {manual["id"], treino["id"]}, "/api/recomendacoes": {rascunho["id"]},
                                  "/api/academias": {A}}
                    for role, actor in atores_b.items():
                        for endpoint, forbidden in proprios_a.items():
                            allowed = {"/api/academias": {"ADMIN"}}.get(endpoint, AGI if endpoint in (
                                "/api/exercicios", "/api/treinos", "/api/recomendacoes") else AG)
                            if role not in allowed:
                                continue
                            value = request("GET", endpoint, actor=actor)
                            assert value, (role, endpoint)  # B tem dados proprios em todas as listas
                            assert not ({v["id"] for v in value} & forbidden), (role, endpoint)
                            assert "Norte" not in json.dumps(value, ensure_ascii=False), (role, endpoint)
                    assert request("GET", "/api/me/alunos", actor=atores_b["INSTRUTOR"]) == [
                        {"id": sul["aluno"], "nome": "Sul Aluno", "elegivel": True}]
                    proprio_b = request("GET", "/api/me/treino", actor=atores_b["ALUNO"])["treino"]
                    assert proprio_b["id"] == treino_b["id"] and "Norte" not in json.dumps(proprio_b, ensure_ascii=False)
                    assert [m["id"] for m in request("GET", "/api/me/matriculas", actor=atores_b["ALUNO"])] == [sul["matricula"]]
                    # Escritas de B sobre A: sempre 404, nada muda em A.
                    for method, endpoint, body, actor in [
                            ("PUT", f"/api/alunos/{aluno}/treino", {"treino_id": treino_b["id"]}, admin_b),
                            ("PUT", f"/api/alunos/{sul['aluno']}/treino", {"treino_id": treino["id"]}, admin_b),
                            ("PUT", f"/api/alunos/{aluno}/instrutor", {"instrutor_id": sul["instrutor"]}, admin_b),
                            ("PUT", f"/api/planos/{norte['plano']}/status", {"ativo": False}, admin_b),
                            ("PUT", f"/api/exercicios/{next(iter(exercicios))}/status", {"ativo": False}, atores_b["GESTOR"]),
                            ("PUT", f"/api/treinos/{treino['id']}/status", {"ativo": False}, admin_b),
                            ("POST", f"/api/alunos/{aluno}/restricoes", {"categoria": "outra", "grupo_muscular": "Costas"}, admin_b),
                            ("POST", f"/api/alunos/{aluno}/recomendacoes", {"dias_por_semana": 1, "exercicios_por_dia": 1},
                             atores_b["INSTRUTOR"]),
                            ("POST", f"/api/recomendacoes/{rascunho['id']}/rejeitar", {}, admin_b)]:
                        request(method, endpoint, body, 404, actor)
                    # E o caminho inverso: A tambem nao enxerga B.
                    request("GET", f"/api/alunos/{sul['aluno']}", expected=404, actor=admin_a)
                    request("GET", f"/api/treinos/{treino_b['id']}", expected=404, actor=instrutor_a)
                    assert request("GET", "/api/me/treino", actor=aluno_a)["treino"] == treino
                    assert request("GET", f"/api/recomendacoes/{rascunho['id']}", actor=admin_a)["status"] == "APROVADA"
                    assert request("GET", f"/api/planos/{norte['plano']}", actor=admin_a)["ativo"] is True
                    assert request("GET", f"/api/alunos/{aluno}/instrutor", actor=admin_a)["instrutor_id"] == norte["instrutor"]

                    # Banco temporario consistente ao fim do fluxo.
                    assert sql("PRAGMA integrity_check") == [("ok",)]
                    assert sql("PRAGMA foreign_key_check") == []
                    assert sql("SELECT academia_id, COUNT(*) FROM treino GROUP BY academia_id ORDER BY academia_id") == [(A, 2), (B, 1)]
                    assert sql("SELECT status, COUNT(*) FROM recomendacao GROUP BY status") == [("APROVADA", 1), ("RASCUNHO", 1)]
                    assert sql("SELECT COUNT(*) FROM restricao_aluno") == [(1,)]
                    assert server.poll() is None
                finally:
                    if server.poll() is None:
                        server.terminate()
                    try:
                        server.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait(timeout=5)
                    log.seek(0)
                    content = log.read()
                    safe(content)
                    assert SECRET.encode() not in content, "Restriction description logged"
    finally:
        after = hashlib.sha256(development.read_bytes()).digest() if development.exists() else None
        assert before == after, "Development database changed"
    print(f"TH-61 passed: {checked} HTTP checks; login of the four profiles in two academies, administrative "
          "registration through the API (users, Instrutor, Aluno, link, Plano, Matricula, Exercicios, Restricao), "
          "manual workout, recommendation generated/adjusted/approved, student self-service, role sample and "
          "bidirectional tenant isolation. Development DB unchanged.")


if __name__ == "__main__":
    run()
