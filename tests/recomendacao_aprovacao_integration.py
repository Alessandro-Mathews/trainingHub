"""TH-58: rascunho, ajustes, aprovacao e rejeicao de recomendacoes pela API real, com SQLite isolado."""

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
import threading
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "TH24-test-password"
LARGE = 2**53 + 1
GRUPOS = ["Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
          "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"]
SUMMARY = {"id", "aluno", "status", "pontuacao", "criado_em", "decidido_em", "treino_id", "total_itens"}
FULL = SUMMARY | {"parametros", "combinacoes_avaliadas", "criado_por_usuario_id", "decidido_por_usuario_id",
                  "motivo_rejeicao", "aviso", "itens"}
ITEM = {"id", "dia", "posicao", "ordem", "exercicio_id", "nome", "grupo_muscular", "ativo", "series",
        "repeticoes", "descanso_segundos"}
BODY = {"dias_por_semana": 2, "exercicios_por_dia": 2, "grupos_alvo": ["Peitoral", "Costas", "Quadríceps"]}


def run():
    development = ROOT / "data/traininghub.db"
    before = hashlib.sha256(development.read_bytes()).digest() if development.exists() else None
    env = dict(os.environ)
    env["PATH"] = str(ROOT / "build") + os.pathsep + env["PATH"]
    checked = 0
    try:
        encoded = subprocess.check_output([str(ROOT / "build/security-tests/security_tests.exe"),
                                           "--fixture-hash"], env=env, text=True).strip()

        def safe(content, internal=False):
            assert not any(secret in content for secret in
                (PASSWORD.encode(), encoded.encode(), b'"senha_hash"', b"$argon2id$")), "Secret exposed"
            if internal:
                assert not any(token in content.lower() for token in
                    (b"select ", b"insert ", b"sqlite", b"constraint", b"schema", b"traceback", b".db", b"c:\\")), \
                    "Internal detail exposed"

        with tempfile.TemporaryDirectory(prefix="th58-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "aprovacao.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    result = db.execute(statement, values).fetchall()
                    db.commit()
                    return result

            def count(table):
                return sql(f"SELECT COUNT(*) FROM {table}")[0][0]

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    db.executescript(migration.read_text(encoding="utf-8"))
                db.execute("INSERT INTO perfil(nome) VALUES('TH58 desconhecido')")
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)", [(1, "A"), (2, "B"), (LARGE, "Grande")])
                for identity, role, academy, name in [(100, "Administrador", 1, "Admin"), (101, "Gestor", 1, "Gestor"),
                        (102, "Instrutor", 1, "Instrutor A"), (103, "Aluno", 1, "Bruna"), (104, "Aluno", 1, "Caio"),
                        (105, "Instrutor", 1, "Instrutor B"), (106, "TH58 desconhecido", 1, "Desconhecido"),
                        (107, "Instrutor", 1, "Sem cadastro"), (108, "Aluno", 1, "Ana"),
                        (110, "Administrador", 2, "Admin B"), (112, "Instrutor", 2, "Instrutor externo"),
                        (113, "Aluno", 2, "Externa"), (120, "Administrador", LARGE, "Admin G"),
                        (121, "Aluno", LARGE, "Grande")]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,?,?,?)",
                               (identity, academy, roles[role], name, f"u{identity}@example.test", encoded))
                db.executemany("INSERT INTO instrutor(id,usuario_id) VALUES(?,?)", [(501, 102), (502, 105), (601, 112)])
                db.executemany("INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(?,?,?)",
                               [(503, 103, 501), (504, 104, 502), (508, 108, 501), (703, 113, 601), (LARGE, 121, None)])
                exercises = [(1000 + 10 * g + n, 1, f"Exercicio {g}-{n}", grupo, 1)
                             for g, grupo in enumerate(GRUPOS) for n in (1, 2)]
                exercises += [(1999, 1, "Peitoral inativo", "Peitoral", 0), (2001, 2, "Externo", "Peitoral", 1),
                              (LARGE, LARGE, "Grande", "Costas", 1)]
                db.executemany("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular,ativo) VALUES(?,?,?,?,?)", exercises)
                db.commit()

            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
            config["listeners"] = [{"address": "127.0.0.1", "port": port}]
            config["db_clients"][0]["filename"] = database.as_posix()
            # Production setting: one connection, transactions serialize.
            config["db_clients"][0]["connection_number"] = 1
            config["app"]["document_root"] = (ROOT / "public").as_posix()
            (directory / "config.json").write_text(json.dumps(config), encoding="utf-8")
            base = f"http://127.0.0.1:{port}"
            anonymous = urllib.request.build_opener()
            lock = threading.Lock()

            def request(method, endpoint, body=None, expected=200, actor=None, content_type="application/json"):
                nonlocal checked
                raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode() if body is not None else None
                req = urllib.request.Request(base + endpoint, method=method, data=raw,
                    headers={} if content_type is None or raw is None else {"Content-Type": content_type})
                try:
                    response = (actor or anonymous).open(req, timeout=30)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, endpoint, response.code, expected, content)
                    safe(content, response.code >= 400)
                    if endpoint.startswith(("/api/recomendacoes", "/api/me/alunos")) or "/recomendacoes" in endpoint:
                        assert response.headers.get("Cache-Control") == "no-store", endpoint
                    with lock:
                        checked += 1
                    if expected == 204:
                        assert content == b""
                        return None
                    assert "application/json" in response.headers.get("Content-Type", "")
                    value = json.loads(content)
                    if expected >= 400:
                        assert set(value) in ({"erro"}, {"message"}), value
                    return value

            def login(identity, academy=1):
                actor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                value = request("POST", "/api/auth/login", {"academia_id": academy,
                    "email": f"u{identity}@example.test", "senha": PASSWORD}, actor=actor)
                assert value["userId"] == identity and value["academiaId"] == academy
                return actor

            def check_full(value, aluno, nome, status):
                assert set(value) == FULL, set(value)
                assert value["aluno"] == {"id": aluno, "nome": nome} and value["status"] == status
                assert value["total_itens"] == len(value["itens"])
                assert "nao significa que os exercicios sejam seguros" in value["aviso"]
                ordens = [item["ordem"] for item in value["itens"]]
                assert ordens == sorted(ordens)
                for item in value["itens"]:
                    assert set(item) == ITEM
                    assert item["dia"] == item["ordem"] // 100 and item["posicao"] == item["ordem"] % 100
                    assert 1 <= item["dia"] <= value["parametros"]["dias_por_semana"] and item["posicao"] >= 1
                return value

            def draft(actor, aluno=503, body=BODY, nome="Bruna"):
                value = request("POST", f"/api/alunos/{aluno}/recomendacoes", body, 201, actor)
                return check_full(value, aluno, nome, "RASCUNHO")

            def put_item(rec, item, body, expected=200, actor=None):
                return request("PUT", f"/api/recomendacoes/{rec}/itens/{item}", body, expected, actor)

            def entry(item, **changes):
                value = {"exercicio_id": item["exercicio_id"], "series": item["series"],
                         "repeticoes": item["repeticoes"], "ordem": item["ordem"]}
                value.update(changes)
                return value

            def frozen():
                return {table: sql(f"SELECT * FROM {table} ORDER BY id")
                        for table in ("treino", "treino_exercicio", "aluno_treino")}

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
                                raise RuntimeError("Isolated TH-58 server failed to start")
                            time.sleep(.1)
                    else:
                        raise RuntimeError("Isolated TH-58 server startup timed out")

                    admin, gestor, instructor, instructor_two = (login(i) for i in (100, 101, 102, 105))
                    student, unknown, no_record = (login(i) for i in (103, 106, 107))
                    admin_b, admin_large = login(110, 2), login(120, LARGE)

                    # /me exposes the instructor record resolved by the server.
                    assert request("GET", "/api/auth/me", actor=instructor)["instrutorId"] == 501
                    assert request("GET", "/api/auth/me", actor=no_record)["instrutorId"] is None
                    for actor in (admin, gestor, student):
                        assert request("GET", "/api/auth/me", actor=actor)["instrutorId"] is None

                    # GET /api/me/alunos: only an eligible INSTRUTOR, only current links.
                    linked = request("GET", "/api/me/alunos", actor=instructor)
                    assert linked == [{"id": 508, "nome": "Ana", "elegivel": True},
                                      {"id": 503, "nome": "Bruna", "elegivel": True}], linked
                    assert request("GET", "/api/me/alunos", actor=instructor_two) == [
                        {"id": 504, "nome": "Caio", "elegivel": True}]
                    for actor in (admin, gestor, student, unknown, no_record):
                        request("GET", "/api/me/alunos", expected=403, actor=actor)
                    request("GET", "/api/me/alunos", expected=401)
                    request("GET", "/api/me/alunos?x=1", expected=400, actor=instructor)

                    # Authentication and role before body validation.
                    path = "/api/alunos/503/recomendacoes"
                    request("POST", path, BODY, 401)
                    request("POST", path, b"{", 401)
                    for actor in (student, unknown):
                        request("POST", path, BODY, 403, actor)
                        request("POST", path, b"{", 403, actor)
                        request("GET", path, expected=403, actor=actor)
                        request("GET", "/api/recomendacoes", expected=403, actor=actor)
                    request("POST", path, BODY, 403, no_record)

                    # Draft by the linked instructor: nothing about workouts changes.
                    state = frozen()
                    first = draft(instructor)
                    assert frozen() == state, "Draft must not create a workout"
                    assert first["parametros"] == BODY and first["pontuacao"] > 0 and first["treino_id"] is None
                    assert first["criado_por_usuario_id"] == 102 and first["decidido_em"] is None
                    assert len(first["itens"]) == 4 and all(i["series"] == 3 and i["repeticoes"] == 12
                        and i["descanso_segundos"] == 60 and i["ativo"] for i in first["itens"])
                    assert {i["grupo_muscular"] for i in first["itens"]} <= set(BODY["grupos_alvo"])
                    rec = first["id"]

                    # Engine without result: 200 with motivo, nothing saved.
                    before_count = count("recomendacao")
                    none = request("POST", path, {"dias_por_semana": 2, "exercicios_por_dia": 2,
                                                  "grupos_alvo": ["Peitoral"]}, 200, admin)
                    assert none["recomendacao"] is None and none["motivo"] == "GRUPOS_INSUFICIENTES"
                    assert count("recomendacao") == before_count

                    # Reads: roles, link, tenant.
                    for actor in (admin, gestor, instructor):
                        assert request("GET", f"/api/recomendacoes/{rec}", actor=actor) == first
                    for actor in (instructor_two, admin_b):
                        request("GET", f"/api/recomendacoes/{rec}", expected=404, actor=actor)
                    for actor in (student, unknown, no_record):
                        request("GET", f"/api/recomendacoes/{rec}", expected=403, actor=actor)
                    request("GET", f"/api/recomendacoes/{rec}", expected=401)
                    summary = request("GET", path, actor=instructor)
                    assert [s["id"] for s in summary] == [rec] and set(summary[0]) == SUMMARY
                    assert summary[0]["aluno"] == {"id": 503, "nome": "Bruna"} and summary[0]["total_itens"] == 4
                    request("GET", "/api/alunos/504/recomendacoes", expected=404, actor=instructor)
                    request("GET", path, expected=404, actor=admin_b)
                    assert request("GET", "/api/alunos/504/recomendacoes", actor=admin) == []
                    assert [s["id"] for s in request("GET", "/api/recomendacoes", actor=admin)] == [rec]
                    assert request("GET", "/api/recomendacoes", actor=instructor_two) == []
                    assert request("GET", "/api/recomendacoes", actor=admin_b) == []
                    assert [s["id"] for s in request("GET", "/api/recomendacoes?status=RASCUNHO", actor=gestor)] == [rec]
                    assert request("GET", "/api/recomendacoes?status=APROVADA", actor=gestor) == []
                    for query in ("status=rascunho", "status=", "status=RASCUNHO&status=APROVADA", "outro=1",
                                  "status=RASCUNHO&outro=1", "status"):
                        request("GET", "/api/recomendacoes?" + query, expected=400, actor=admin)
                    request("GET", f"/api/recomendacoes/{rec}?x=1", expected=400, actor=admin)
                    for text in ("0", "-1", "abc", "1.0", "9223372036854775808"):
                        request("GET", f"/api/recomendacoes/{text}", expected=400, actor=admin)
                    request("GET", f"/api/recomendacoes/{2**63 - 1}", expected=404, actor=admin)

                    # Adjustments in RASCUNHO.
                    items = first["itens"]
                    free = 1021  # Ombros: outside grupos_alvo, so never in the draft
                    assert free not in {i["exercicio_id"] for i in items}
                    adjusted = put_item(rec, items[1]["id"], entry(items[1], exercicio_id=free, series=5,
                                        repeticoes=8, ordem=105, descanso_segundos=None), actor=instructor)
                    check_full(adjusted, 503, "Bruna", "RASCUNHO")
                    changed = next(i for i in adjusted["itens"] if i["id"] == items[1]["id"])
                    assert (changed["exercicio_id"], changed["series"], changed["repeticoes"], changed["ordem"],
                            changed["descanso_segundos"], changed["dia"], changed["posicao"]) == (free, 5, 8, 105, None, 1, 5)
                    target = items[2]["id"]
                    put_item(rec, target, entry(items[2], exercicio_id=items[0]["exercicio_id"]), 409, admin)
                    put_item(rec, target, entry(items[2], ordem=items[0]["ordem"]), 409, admin)
                    put_item(rec, target, entry(items[2], exercicio_id=1999), 400, admin)
                    put_item(rec, target, entry(items[2], exercicio_id=2001), 404, admin)
                    put_item(rec, target, entry(items[2], exercicio_id=999999), 404, admin)
                    put_item(rec, target, entry(items[2], ordem=301), 400, admin)
                    put_item(rec, 999999, entry(items[2]), 404, admin)
                    put_item(rec, target, entry(items[2]), 404, instructor_two)
                    put_item(rec, target, entry(items[2]), 404, admin_b)
                    put_item(rec, target, entry(items[2]), 403, student)
                    put_item(rec, target, entry(items[2]), 401)
                    for invalid in [{}, entry(items[2], ordem=100), entry(items[2], ordem=700), entry(items[2], ordem=0),
                                    entry(items[2], ordem=99), entry(items[2], series=0), entry(items[2], repeticoes=-1),
                                    entry(items[2], descanso_segundos=-1), entry(items[2], series=3.0),
                                    entry(items[2], series="3"), entry(items[2], exercicio_id=True),
                                    entry(items[2], extra=1), entry(items[2], exercicio_id=2**63)]:
                        put_item(rec, target, invalid, 400, admin)
                    for invalid in [b"", b"{", b"[]", b'{"series":1,"series":2}']:
                        put_item(rec, target, invalid, 400, admin)
                    request("PUT", f"/api/recomendacoes/{rec}/itens/{target}", entry(items[2]), 400, admin, "text/plain")
                    request("PUT", f"/api/recomendacoes/{rec}/itens/{target}?x=1", entry(items[2]), 400, admin)
                    restricted = next(g for g in GRUPOS if g not in BODY["grupos_alvo"] and g != "Ombros")
                    request("POST", "/api/alunos/503/restricoes", {"categoria": "lesao", "grupo_muscular": restricted}, 201, admin)
                    blocked = next(e[0] for e in exercises if e[3] == restricted and e[1] == 1 and e[4] == 1)
                    put_item(rec, target, entry(items[2], exercicio_id=blocked), 400, admin)
                    assert request("GET", f"/api/recomendacoes/{rec}", actor=admin)["itens"][2]["id"] == target

                    # Remove an item.
                    request("DELETE", f"/api/recomendacoes/{rec}/itens/{items[3]['id']}", expected=204, actor=instructor)
                    request("DELETE", f"/api/recomendacoes/{rec}/itens/{items[3]['id']}", expected=404, actor=instructor)
                    request("DELETE", f"/api/recomendacoes/{rec}/itens/{target}", expected=404, actor=instructor_two)
                    request("DELETE", f"/api/recomendacoes/{rec}/itens/{target}", expected=403, actor=student)
                    request("DELETE", f"/api/recomendacoes/{rec}/itens/{target}?x=1", expected=400, actor=admin)
                    current = request("GET", f"/api/recomendacoes/{rec}", actor=admin)
                    assert current["total_itens"] == 3

                    # Approval by the linked instructor: workout, composition and assignment.
                    for invalid in [b"", b"[]", {"nome": "  "}, {"nome": 1}, {"outro": 1}, {"nome": "a", "outro": 1}]:
                        request("POST", f"/api/recomendacoes/{rec}/aprovar", invalid, 400, instructor)
                    request("POST", f"/api/recomendacoes/{rec}/aprovar", {}, 400, instructor, "text/plain")
                    request("POST", f"/api/recomendacoes/{rec}/aprovar", {}, 404, instructor_two)
                    request("POST", f"/api/recomendacoes/{rec}/aprovar", {}, 404, admin_b)
                    request("POST", f"/api/recomendacoes/{rec}/aprovar", {}, 403, student)
                    request("POST", f"/api/recomendacoes/{rec}/aprovar", {}, 401)
                    approved = request("POST", f"/api/recomendacoes/{rec}/aprovar", {}, 200, instructor)
                    assert set(approved) == {"recomendacao", "atribuicao"}
                    decided = check_full(approved["recomendacao"], 503, "Bruna", "APROVADA")
                    treino = decided["treino_id"]
                    assert treino and decided["decidido_por_usuario_id"] == 102 and decided["decidido_em"]
                    assert approved["atribuicao"]["aluno_id"] == 503 and approved["atribuicao"]["treino_id"] == treino
                    assert sql("SELECT academia_id,responsavel_instrutor_id,nome LIKE 'Recomendação #%' FROM treino "
                               "WHERE id=?", (treino,)) == [(1, 501, 1)]
                    assigned = request("GET", "/api/alunos/503/treino", actor=admin)["treino"]
                    assert assigned["id"] == treino
                    assert [(e["exercicio_id"], e["ordem"], e["series"], e["repeticoes"], e["descanso_segundos"])
                            for e in assigned["exercicios"]] == \
                           [(i["exercicio_id"], i["ordem"], i["series"], i["repeticoes"], i["descanso_segundos"])
                            for i in current["itens"]]
                    assert request("GET", "/api/me/treino", actor=student)["treino"]["id"] == treino

                    # Decided: no second decision, no adjustment.
                    request("POST", f"/api/recomendacoes/{rec}/aprovar", {}, 409, admin)
                    request("POST", f"/api/recomendacoes/{rec}/rejeitar", {}, 409, admin)
                    put_item(rec, target, entry(items[2], series=6), 409, admin)
                    request("DELETE", f"/api/recomendacoes/{rec}/itens/{target}", expected=409, actor=admin)
                    assert count("treino") == 1

                    # Rejection: optional reason, creates nothing, freezes the draft.
                    rejected_id = draft(gestor)["id"]
                    for invalid in [b"", {"motivo": ""}, {"motivo": " "}, {"motivo": "x" * 1001}, {"motivo": 1},
                                    {"outro": 1}]:
                        request("POST", f"/api/recomendacoes/{rejected_id}/rejeitar", invalid, 400, gestor)
                    rejected = request("POST", f"/api/recomendacoes/{rejected_id}/rejeitar",
                                       {"motivo": "Prefiro outra divisão"}, 200, gestor)
                    check_full(rejected, 503, "Bruna", "REJEITADA")
                    assert rejected["motivo_rejeicao"] == "Prefiro outra divisão" and rejected["treino_id"] is None
                    assert count("treino") == 1
                    request("POST", f"/api/recomendacoes/{rejected_id}/aprovar", {}, 409, admin)
                    request("POST", f"/api/recomendacoes/{rejected_id}/rejeitar", {}, 409, admin)
                    assert [s["id"] for s in request("GET", "/api/recomendacoes?status=REJEITADA", actor=admin)] == [rejected_id]

                    # A restriction created after the draft blocks approval; nothing is written.
                    late = draft(admin)
                    group = late["itens"][0]["grupo_muscular"]
                    request("POST", "/api/alunos/503/restricoes", {"categoria": "lesao", "grupo_muscular": group}, 201, admin)
                    state = frozen()
                    request("POST", f"/api/recomendacoes/{late['id']}/aprovar", {}, 400, admin)
                    assert frozen() == state
                    assert request("GET", f"/api/recomendacoes/{late['id']}", actor=admin)["status"] == "RASCUNHO"
                    sql("UPDATE restricao_aluno SET ativo=0 WHERE aluno_id=503")

                    # Administrative approval with a custom name; responsible is the student's instructor.
                    named = request("POST", f"/api/recomendacoes/{late['id']}/aprovar", {"nome": "Plano de dezembro"}, 200, admin)
                    named_treino = named["recomendacao"]["treino_id"]
                    assert sql("SELECT nome,responsavel_instrutor_id FROM treino WHERE id=?", (named_treino,)) == \
                           [("Plano de dezembro", 501)]
                    assert named["atribuicao"]["id"] == approved["atribuicao"]["id"], "Association keeps its id"

                    # Concurrent decisions: one wins, the other gets 409.
                    def race(calls):
                        results = []

                        def call(method, endpoint, body, actor, success=200):
                            try:
                                request(method, endpoint, body, success, actor)
                                results.append(success)
                            except AssertionError as error:
                                results.append(error.args[0][2] if error.args and isinstance(error.args[0], tuple) else 0)

                        threads = [threading.Thread(target=call, args=c) for c in calls]
                        for thread in threads:
                            thread.start()
                        for thread in threads:
                            thread.join(60)
                        return sorted(results)

                    twice = draft(admin)["id"]
                    assert race([("POST", f"/api/recomendacoes/{twice}/aprovar", {}, admin),
                                 ("POST", f"/api/recomendacoes/{twice}/aprovar", {}, gestor)]) == [200, 409]
                    mixed = draft(admin)["id"]
                    assert race([("POST", f"/api/recomendacoes/{mixed}/aprovar", {}, admin),
                                 ("POST", f"/api/recomendacoes/{mixed}/rejeitar", {}, gestor)]) == [200, 409]
                    assert sql("SELECT COUNT(*) FROM recomendacao WHERE status='APROVADA' AND treino_id IS NULL") == [(0,)]
                    assert count("treino") == sql("SELECT COUNT(*) FROM recomendacao WHERE status='APROVADA'")[0][0]

                    # TH-68: DELETE /api/recomendacoes/{id} removes a draft and its items; decided ones stay.
                    doomed = draft(instructor)["id"]
                    target_path = f"/api/recomendacoes/{doomed}"
                    request("DELETE", target_path, expected=401)
                    for actor in (student, unknown):
                        request("DELETE", target_path, expected=403, actor=actor)
                    request("DELETE", target_path, b"{", 401)
                    request("DELETE", target_path, b"{", 403, student)
                    request("DELETE", target_path, expected=403, actor=no_record)
                    request("DELETE", target_path, expected=404, actor=instructor_two)
                    request("DELETE", target_path, expected=404, actor=admin_b)
                    request("DELETE", target_path + "?x=1", expected=400, actor=admin)
                    request("DELETE", target_path, {}, 400, admin)
                    request("DELETE", target_path, b"{", 400, admin)
                    for text in ("0", "-1", "abc", "9223372036854775808"):
                        request("DELETE", f"/api/recomendacoes/{text}", expected=400, actor=admin)
                    request("DELETE", f"/api/recomendacoes/{2**63 - 1}", expected=404, actor=admin)
                    assert sql("SELECT COUNT(*) FROM recomendacao_item WHERE recomendacao_id=?", (doomed,))[0][0] > 0
                    workouts = frozen()
                    request("DELETE", target_path, expected=204, actor=instructor)
                    assert frozen() == workouts, "Deleting a draft must not touch workouts"
                    assert sql("SELECT COUNT(*) FROM recomendacao WHERE id=?", (doomed,)) == [(0,)]
                    assert sql("SELECT COUNT(*) FROM recomendacao_item WHERE recomendacao_id=?", (doomed,)) == [(0,)]
                    request("GET", target_path, expected=404, actor=admin)
                    request("DELETE", target_path, expected=404, actor=admin)
                    assert doomed not in [s["id"] for s in request("GET", "/api/recomendacoes", actor=admin)]
                    for decided_id, status in ((rec, "APROVADA"), (rejected_id, "REJEITADA")):
                        request("DELETE", f"/api/recomendacoes/{decided_id}", expected=409, actor=admin)
                        assert request("GET", f"/api/recomendacoes/{decided_id}", actor=admin)["status"] == status
                    assert frozen() == workouts
                    by_gestor = draft(gestor)["id"]
                    request("DELETE", f"/api/recomendacoes/{by_gestor}", expected=204, actor=gestor)

                    # Delete and approve together: one wins; the loser gets 404 or 409.
                    contested = draft(admin)["id"]
                    outcome = race([("DELETE", f"/api/recomendacoes/{contested}", None, admin, 204),
                                    ("POST", f"/api/recomendacoes/{contested}/aprovar", {}, gestor)])
                    assert outcome in ([200, 409], [204, 404]), outcome
                    remaining = sql("SELECT status FROM recomendacao WHERE id=?", (contested,))
                    assert remaining == ([("APROVADA",)] if outcome == [200, 409] else []), remaining
                    assert sql("SELECT COUNT(*) FROM recomendacao_item WHERE recomendacao_id=?", (contested,))[0][0] \
                        == (0 if outcome == [204, 404] else sql("SELECT COUNT(*) FROM treino_exercicio te JOIN "
                            "recomendacao r ON r.treino_id=te.treino_id WHERE r.id=?", (contested,))[0][0])

                    # Inactive exercise after the draft, empty draft and ineligible student: 400.
                    stale = draft(admin)
                    sql("UPDATE exercicio SET ativo=0 WHERE id=?", (stale["itens"][0]["exercicio_id"],))
                    request("POST", f"/api/recomendacoes/{stale['id']}/aprovar", {}, 400, admin)
                    sql("UPDATE exercicio SET ativo=1 WHERE id=?", (stale["itens"][0]["exercicio_id"],))
                    empty = draft(admin)
                    for value in empty["itens"]:
                        request("DELETE", f"/api/recomendacoes/{empty['id']}/itens/{value['id']}", expected=204, actor=admin)
                    request("POST", f"/api/recomendacoes/{empty['id']}/aprovar", {}, 400, admin)
                    sql("UPDATE usuario SET ativo=0 WHERE id=103")
                    request("POST", f"/api/recomendacoes/{stale['id']}/aprovar", {}, 400, admin)
                    request("POST", path, BODY, 400, admin)
                    sql("UPDATE usuario SET ativo=1 WHERE id=103")

                    # Tenant and int64 above 2^53.
                    request("POST", "/api/alunos/703/recomendacoes", BODY, 404, admin)
                    request("POST", "/api/alunos/503/recomendacoes", BODY, 404, admin_b)
                    large = request("POST", f"/api/alunos/{LARGE}/recomendacoes",
                                    {"dias_por_semana": 1, "exercicios_por_dia": 1}, 201, admin_large)
                    assert large["aluno"]["id"] == LARGE and large["itens"][0]["exercicio_id"] == LARGE
                    assert request("GET", f"/api/recomendacoes/{large['id']}", actor=admin_large)["aluno"]["id"] == LARGE
                    request("GET", f"/api/recomendacoes/{large['id']}", expected=404, actor=admin)

                    # Strict body on draft creation.
                    for invalid in [b"", b"{", {**BODY, "extra": 1}, {"dias_por_semana": 7, "exercicios_por_dia": 1}]:
                        request("POST", path, invalid, 400, admin)
                    request("POST", path + "?x=1", BODY, 400, admin)
                    request("POST", path, BODY, 400, admin, "text/plain")

                    # The TH-57 preview still writes nothing.
                    before_count = count("recomendacao")
                    request("POST", "/api/alunos/503/recomendacao-treino", BODY, 200, admin)
                    assert count("recomendacao") == before_count
                    assert sql("PRAGMA foreign_key_check") == []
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
                    safe(log.read())
    finally:
        after = hashlib.sha256(development.read_bytes()).digest() if development.exists() else None
        assert before == after, "Development database changed"
    print(f"TH-58 passed: {checked} HTTP checks; draft, adjustments only in RASCUNHO, transactional approval with "
          "workout and assignment, rejection, late restriction, concurrent decisions (one 409), roles, link, tenant, "
          "/api/me/alunos, /me instrutorId, strict JSON and int64. Development DB unchanged.")


if __name__ == "__main__":
    run()
