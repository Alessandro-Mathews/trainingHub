"""TH-43: real HTTP sessions and SQLite, isolated from development data."""

from concurrent.futures import ThreadPoolExecutor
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
MAXIMUM = 2**63 - 1
GROUPS = ("Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
          "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas")
FIELDS = {"id", "academia_id", "nome", "descricao", "grupo_muscular", "ativo", "criado_em"}
VALID = {"nome": "Supino reto", "descricao": "Exercício com barra.", "grupo_muscular": "Peitoral"}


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
                           (PASSWORD.encode(), encoded.encode(), b'"senha"', b'"senha_hash"', b"$argon2id$")), "Credential exposed"
            if internal:
                assert not any(token in content.lower() for token in
                    (b"select ", b"insert ", b"update ", b"sqlite", b"constraint", b"schema", b"traceback", b".db", b"c:\\")), "Internal detail exposed"

        with tempfile.TemporaryDirectory(prefix="th43-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "exercicio.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    rows = db.execute(statement, values).fetchall()
                    db.commit()
                    return rows

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    if migration.name < "009_exercicio.sql":
                        db.executescript(migration.read_text(encoding="utf-8"))
                db.execute("UPDATE perfil SET id=id+?", (2**40,))
                db.execute("INSERT INTO perfil(nome) VALUES('TH43 desconhecido')")
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)",
                               [(1, "A"), (2, "B"), (3, "FK sem Usuarios"), (LARGE, "Grande")])
                for identity, role, tenant in [(100, "Administrador", 1), (101, "Gestor", 1),
                        (102, "Instrutor", 1), (103, "Aluno", 1), (104, "TH43 desconhecido", 1),
                        (110, "Administrador", 2), (111, "Gestor", 2), (120, "Administrador", LARGE)]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,'TH43',?,?)",
                               (identity, tenant, roles[role], f"u{identity}@example.test", encoded))
                db.execute("INSERT INTO aluno(usuario_id) VALUES(103)")
                db.execute("INSERT INTO instrutor(usuario_id) VALUES(102)")
                db.execute("UPDATE aluno SET instrutor_id=1 WHERE usuario_id=103")
                db.execute("INSERT INTO plano(academia_id,nome,valor_centavos,duracao_dias) VALUES(1,'Anterior',1000,30)")
                db.execute("INSERT INTO matricula(academia_id,aluno_id,plano_id,nome_plano_contratado,"
                           "valor_contratado_centavos,duracao_contratada_dias,data_inicio,data_fim,cancelado_em) "
                           "VALUES(1,1,1,'Anterior',1000,30,'2026-01-01 00:00:00','2026-01-31 00:00:00',NULL)")
                db.commit()
                tables = ("academia", "perfil", "usuario", "aluno", "instrutor", "plano", "matricula")
                previous = {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                db.executescript((ROOT / "migrations/009_exercicio.sql").read_text(encoding="utf-8"))
                assert previous == {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                assert db.execute("SELECT * FROM exercicio").fetchall() == []
                assert db.execute("PRAGMA foreign_key_check").fetchall() == []
                db.execute("INSERT INTO sqlite_sequence(name,seq) VALUES('exercicio',?)", (2**40,))
                db.commit()
            assert [column[1] for column in sql("PRAGMA table_info(exercicio)")] == [
                "id", "academia_id", "nome", "descricao", "grupo_muscular", "ativo", "criado_em"]
            assert sql("PRAGMA foreign_key_list(exercicio)")[0][2:7] == ("academia", "academia_id", "id", "RESTRICT", "RESTRICT")
            indexes = sql("PRAGMA index_list(exercicio)")
            assert len(indexes) == 1 and indexes[0][2] == 1
            assert [row[2] for row in sql(f"PRAGMA index_info('{indexes[0][1]}')")] == ["academia_id", "nome"]
            query_plan = sql("EXPLAIN QUERY PLAN SELECT id,academia_id,nome,descricao,grupo_muscular,ativo,criado_em "
                             "FROM exercicio WHERE academia_id=? ORDER BY id", (1,))
            assert any("SEARCH exercicio USING INDEX" in row[3] for row in query_plan), query_plan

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
            admin = anonymous

            def snapshot():
                try:
                    return sql("SELECT * FROM exercicio ORDER BY id")
                except sqlite3.OperationalError:
                    # Only the controlled missing-table checks make this snapshot unavailable.
                    return None

            def request(method, path, body=None, expected=200, client=None, content_type="application/json"):
                nonlocal checked
                previous_rows = snapshot() if expected >= 400 else None
                data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode() if body is not None else None
                headers = {} if content_type is None else {"Content-Type": content_type}
                req = urllib.request.Request(base + path, method=method, data=data, headers=headers)
                try:
                    response = (client or admin).open(req, timeout=20)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, path, response.code, expected, content)
                    safe(content, response.code >= 400)
                    payload = json.loads(content)
                    safe(json.dumps(payload, ensure_ascii=False).encode(), response.code >= 400)
                    assert "application/json" in response.headers.get("Content-Type", "")
                    if path.startswith("/api/exercicios"):
                        assert response.headers.get("Cache-Control") == "no-store"
                    if response.code >= 400:
                        assert set(payload) in ({"erro"}, {"message"})
                        if previous_rows is not None:
                            assert snapshot() == previous_rows, "Rejected request changed exercises"
                    checked += 1
                    return payload

            def login(identity, tenant=1):
                client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                context = request("POST", "/api/auth/login", {"academia_id": tenant,
                    "email": f"u{identity}@example.test", "senha": PASSWORD}, client=client)
                assert context["userId"] == identity and context["academiaId"] == tenant
                return client

            def persisted(value):
                assert set(value) == FIELDS
                assert all(type(value[key]) is int and value[key] > 0 for key in ("id", "academia_id"))
                assert isinstance(value["nome"], str) and value["nome"].strip(" \t\r\n\f\v")
                assert value["descricao"] is None or isinstance(value["descricao"], str)
                assert value["grupo_muscular"] in GROUPS
                assert type(value["ativo"]) is bool
                assert isinstance(value["criado_em"], str) and len(value["criado_em"]) == 19
                assert sql("SELECT id,academia_id,nome,descricao,grupo_muscular,ativo,criado_em "
                    "FROM exercicio WHERE id=?", (value["id"],)) == [(value["id"], value["academia_id"], value["nome"],
                    value["descricao"], value["grupo_muscular"], int(value["ativo"]), value["criado_em"])]

            def create(body=None, client=None, tenant=1):
                body = VALID if body is None else body
                value = request("POST", "/api/exercicios", body, 201, client)
                persisted(value)
                assert value["academia_id"] == tenant and value["ativo"] is True
                assert all(value[key] == body[key] for key in ("nome", "grupo_muscular"))
                assert value["descricao"] == body.get("descricao")
                assert request("GET", f'/api/exercicios/{value["id"]}', client=client) == value
                return value

            def update(identity, body, client=None):
                original = sql("SELECT academia_id,ativo,criado_em FROM exercicio WHERE id=?", (identity,))
                value = request("PUT", f"/api/exercicios/{identity}", body, client=client)
                persisted(value)
                assert value["id"] == identity
                assert all(value[key] == body[key] for key in ("nome", "grupo_muscular"))
                assert value["descricao"] == body.get("descricao")
                assert sql("SELECT academia_id,ativo,criado_em FROM exercicio WHERE id=?", (identity,)) == original
                assert request("GET", f"/api/exercicios/{identity}", client=client) == value
                return value

            def status(identity, active, client=None):
                original = sql("SELECT id,academia_id,nome,descricao,grupo_muscular,criado_em FROM exercicio WHERE id=?", (identity,))
                value = request("PUT", f"/api/exercicios/{identity}/status", {"ativo": active}, client=client)
                persisted(value)
                assert value["id"] == identity and value["ativo"] is active
                assert sql("SELECT id,academia_id,nome,descricao,grupo_muscular,criado_em FROM exercicio WHERE id=?", (identity,)) == original
                assert request("GET", f"/api/exercicios/{identity}", client=client) == value
                return value

            with (directory / "server.log").open("w+b") as log:
                server = subprocess.Popen([str(ROOT / "build/traininghub.exe")], cwd=directory, env=env,
                    stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                try:
                    for _ in range(100):
                        try:
                            request("GET", "/api/health", client=anonymous)
                            break
                        except urllib.error.URLError:
                            if server.poll() is not None:
                                raise RuntimeError("Isolated TH-43 server failed to start")
                            time.sleep(0.1)
                    else:
                        raise RuntimeError("Isolated TH-43 server startup timed out")

                    admin = login(100)
                    gestor = login(101)
                    instrutor = login(102)
                    admin_b = login(110, 2)
                    gestor_b = login(111, 2)
                    admin_large = login(120, LARGE)
                    assert request("GET", "/api/exercicios") == []
                    assert request("GET", "/api/exercicios", client=instrutor) == []
                    assert request("GET", "/api/exercicios", client=admin_b) == []
                    first = create()
                    path = f'/api/exercicios/{first["id"]}'
                    assert first["id"] > 2**40
                    assert request("GET", "/api/exercicios", client=instrutor) == [first]
                    assert request("GET", path, client=instrutor) == first
                    second = create({"nome": "  Livre João  ", "grupo_muscular": "Costas"}, gestor)
                    assert second["descricao"] is None
                    assert request("GET", "/api/exercicios") == [first, second]
                    create(VALID | {"nome": "Descrição null", "descricao": None})
                    create(VALID | {"nome": "Descrição vazia", "descricao": ""})
                    create(VALID | {"nome": "supino reto"})
                    create(VALID | {"nome": " Supino reto"})
                    request("POST", "/api/exercicios", VALID, 409)
                    request("PUT", f'/api/exercicios/{second["id"]}', VALID, 409)
                    other = create(client=admin_b, tenant=2)
                    create(VALID | {"nome": "Exclusivo B"}, gestor_b, 2)
                    gestor_immutable = {key: second[key] for key in ("id", "academia_id", "ativo", "criado_em")}
                    updated_by_gestor = update(second["id"], {
                        "nome": "Exercício atualizado pelo gestor",
                        "descricao": "Atualização realizada pelo gestor",
                        "grupo_muscular": "Ombros",
                    }, gestor)
                    assert {key: updated_by_gestor[key] for key in gestor_immutable} == gestor_immutable
                    gestor_list = request("GET", "/api/exercicios", client=gestor)
                    assert updated_by_gestor in gestor_list
                    assert all(value["academia_id"] == second["academia_id"] for value in gestor_list)
                    assert other["id"] not in [value["id"] for value in gestor_list]
                    for group in GROUPS:
                        create(VALID | {"nome": "Canônico " + group, "grupo_muscular": group})
                        update(first["id"], VALID | {"grupo_muscular": group})
                    update(first["id"], {"nome": VALID["nome"], "grupo_muscular": "Peitoral"})
                    assert request("GET", path)["descricao"] is None
                    update(first["id"], VALID | {"descricao": ""})
                    update(first["id"], VALID | {"descricao": None})
                    update(first["id"], VALID)
                    update(first["id"], VALID)
                    inactive = status(first["id"], False, gestor)
                    assert inactive in request("GET", "/api/exercicios", client=instrutor)
                    assert request("GET", path, client=instrutor) == inactive
                    assert update(first["id"], VALID | {"descricao": "Editado inativo"})["ativo"] is False
                    request("POST", "/api/exercicios", VALID, 409)
                    status(first["id"], False)
                    status(first["id"], True, gestor)
                    status(first["id"], True)
                    update(first["id"], VALID)

                    routes = [("GET", "/api/exercicios", None), ("GET", path, None),
                              ("POST", "/api/exercicios", VALID | {"nome": "Negado"}),
                              ("PUT", path, VALID), ("PUT", path + "/status", {"ativo": False})]
                    forged = urllib.request.build_opener()
                    forged.addheaders = [("Cookie", "JSESSIONID=TH43-invalid")]
                    for client, code in [(anonymous, 401), (forged, 401), (login(103), 403), (login(104), 403)]:
                        for method, endpoint, body in routes:
                            request(method, endpoint, body, code, client)
                            request(method, endpoint, b"{", code, client)
                    for method, endpoint, body in routes[2:]:
                        request(method, endpoint, body, 403, instrutor)
                        request(method, endpoint, b"{", 403, instrutor)

                    for client, local, foreign, foreign_tenant in [(admin, first, other, 2), (admin_b, other, first, 1)]:
                        foreign_path = f'/api/exercicios/{foreign["id"]}'
                        assert all(value["academia_id"] == local["academia_id"] for value in request("GET", "/api/exercicios", client=client))
                        assert foreign["id"] not in [value["id"] for value in request("GET", "/api/exercicios", client=client)]
                        missing = request("GET", "/api/exercicios/999999999", expected=404, client=client)
                        assert request("GET", foreign_path, expected=404, client=client) == missing
                        request("PUT", foreign_path, VALID, 404, client)
                        request("PUT", foreign_path + "/status", {"ativo": False}, 404, client)
                        local_path = f'/api/exercicios/{local["id"]}'
                        scoped_routes = [("GET", "/api/exercicios", None), ("GET", local_path, None),
                                         ("POST", "/api/exercicios", VALID), ("PUT", local_path, VALID),
                                         ("PUT", local_path + "/status", {"ativo": False})]
                        for suffix in ("?academia_id=1", "?academiaId=2", "?acad%65mia_id=2",
                                       "?academia_id=1&academia_id=2", "?other=1", "?x"):
                            for method, endpoint, body in scoped_routes:
                                request(method, endpoint + suffix, body, 400, client)
                        for key in ("academia_id", "academiaId"):
                            for method, endpoint, body in scoped_routes:
                                request(method, endpoint, (body or {}) | {key: foreign_tenant}, 400, client)

                    for client, tenant in ((admin, 1), (admin_b, 2)):
                        values = request("GET", "/api/exercicios", client=client, content_type=None)
                        assert [value["id"] for value in values] == [row[0] for row in sql("SELECT id FROM exercicio WHERE academia_id=? ORDER BY id", (tenant,))]
                        for value in values:
                            persisted(value)

                    invalid_documents = [None, b"", b"{", b"null", [], "text", 1, True, {},
                        b'{"nome":"X","grupo_muscular":"Peitoral",}',
                        b'{/*comment*/"nome":"X","grupo_muscular":"Peitoral"}',
                        b'{"nome":"X","grupo_muscular":"Peitoral"} {}']
                    protected = ("id", "academia_id", "academiaId", "ativo", "criado_em", "criadoEm", "unknown", "categoria")
                    for method, endpoint in (("POST", "/api/exercicios"), ("PUT", path)):
                        for body in invalid_documents:
                            request(method, endpoint, body, 400)
                        for key in protected:
                            request(method, endpoint, VALID | {key: 1}, 400)
                        for key in ("nome", "grupo_muscular"):
                            request(method, endpoint, {name: value for name, value in VALID.items() if name != key}, 400)
                            for value in (None, 1, 1.0, True, [], {}):
                                request(method, endpoint, VALID | {key: value}, 400)
                        for value in (0, False, [], {}):
                            request(method, endpoint, VALID | {"descricao": value}, 400)
                        for name in ("", " ", "\t", "\r", "\n", "\f", "\v", " \t\r\n\f\v"):
                            request(method, endpoint, VALID | {"nome": name}, 400)
                        for group in ("", "peitoral", "PEITORAL", " Peitoral", "Peitoral ", "Perna", "Cardio", "Biceps", "Bíceps\n"):
                            request(method, endpoint, VALID | {"grupo_muscular": group}, 400)
                        for content_type in (None, "text/plain", "application/x-www-form-urlencoded", "application/jsonp"):
                            request(method, endpoint, VALID, 400, content_type=content_type)
                        for raw in (b'{"nome":"X","nome":"Y","grupo_muscular":"Peitoral"}',
                                    b'{"nome":"X","grupo_muscular":"Cardio","grupo_muscular":"Peitoral"}',
                                    b'{"nome":"X","grupo_muscular":"Peitoral","descricao":null,"descricao":""}',
                                    b'{"nome":"X","no\\u006de":"Y","grupo_muscular":"Peitoral"}'):
                            request(method, endpoint, raw, 400)
                    update(first["id"], VALID)
                    assert request("PUT", path, json.dumps(VALID).encode(), content_type="application/json; charset=utf-8")["nome"] == VALID["nome"]
                    create(VALID | {"nome": "Charset"})
                    request("POST", "/api/exercicios", VALID | {"nome": "Charset explícito"}, 201,
                            content_type="application/json; charset=utf-8")

                    for body in invalid_documents:
                        request("PUT", path + "/status", body, 400)
                    for value in (0, 1, 1.0, "true", "false", None, [], {}):
                        request("PUT", path + "/status", {"ativo": value}, 400)
                    for key in (*protected, "nome", "descricao", "grupo_muscular"):
                        if key != "ativo":
                            request("PUT", path + "/status", {"ativo": False, key: 1}, 400)
                    for raw in (b'{"ativo":true,"ativo":false}', b'{"ativo":false,"ativo":true}',
                                b'{"ativo":true,}', b'{/*comment*/"ativo":true}', b'{"ativo":true} {}'):
                        request("PUT", path + "/status", raw, 400)
                    for content_type in (None, "text/plain", "application/jsonp"):
                        request("PUT", path + "/status", {"ativo": True}, 400, content_type=content_type)
                    assert request("PUT", path + "/status", {"ativo": True},
                                   content_type="application/json; charset=utf-8")["ativo"] is True
                    for endpoint in ("/api/exercicios", path):
                        request("GET", endpoint, {}, 400)
                        request("GET", endpoint, b" ", 400)
                    for invalid_id in ("0", "-1", "text", "true", "1.0", "1e2", "1x", "+1", "%201", "1%20", str(MAXIMUM + 1)):
                        endpoint = "/api/exercicios/" + invalid_id
                        request("GET", endpoint, expected=400)
                        request("PUT", endpoint, VALID, 400)
                        request("PUT", endpoint + "/status", {"ativo": False}, 400)
                    for identity in (LARGE, MAXIMUM):
                        endpoint = f"/api/exercicios/{identity}"
                        request("GET", endpoint, expected=404)
                        request("PUT", endpoint, VALID, 404)
                        request("PUT", endpoint + "/status", {"ativo": False}, 404)

                    for table, key, value, restored, denied in (
                        ("academia", "id", 1, 1, 401), ("usuario", "id", 100, 1, 401),
                        ("perfil", "id", roles["Administrador"], 1, 403)):
                        revoked = login(100)
                        sql(f"UPDATE {table} SET ativo=0 WHERE {key}=?", (value,))
                        try:
                            for method, endpoint, body in routes:
                                request(method, endpoint, body, denied, revoked)
                        finally:
                            sql(f"UPDATE {table} SET ativo=? WHERE {key}=?", (restored, value))
                        request("GET", path, expected=200 if denied == 403 else 401, client=revoked)
                    admin = login(100)
                    create(VALID | {"nome": "Após revogação"})

                    race_clients = [login(100), login(101)]
                    barrier = threading.Barrier(2)

                    def concurrent_create(index):
                        barrier.wait(timeout=10)
                        req = urllib.request.Request(base + "/api/exercicios", method="POST",
                            data=json.dumps(VALID | {"nome": "Concorrente"}).encode(), headers={"Content-Type": "application/json"})
                        try:
                            response = race_clients[index].open(req, timeout=20)
                        except urllib.error.HTTPError as error:
                            response = error
                        with response:
                            content = response.read()
                            safe(content, response.code >= 400)
                            assert response.headers.get("Cache-Control") == "no-store"
                            return response.code, json.loads(content)

                    with ThreadPoolExecutor(max_workers=2) as pool:
                        results = list(pool.map(concurrent_create, range(2)))
                    assert sorted(code for code, _ in results) == [201, 409]
                    checked += len(results)
                    persisted(next(value for code, value in results if code == 201))
                    assert sql("SELECT COUNT(*) FROM exercicio WHERE academia_id=1 AND nome='Concorrente'") == [(1,)]

                    # A disappearing tenant tests FK mapping and rollback through the actual runtime pool.
                    sql(f"CREATE TRIGGER lose_academia BEFORE INSERT ON exercicio WHEN NEW.nome='TH43 FK loss' "
                        f"BEGIN DELETE FROM usuario WHERE academia_id={LARGE}; DELETE FROM academia WHERE id={LARGE}; END")
                    request("POST", "/api/exercicios", VALID | {"nome": "TH43 FK loss"}, 409, admin_large)
                    assert sql("SELECT id FROM academia WHERE id=?", (LARGE,)) == [(LARGE,)]
                    assert sql("SELECT id FROM usuario WHERE id=120") == [(120,)]
                    sql("DROP TRIGGER lose_academia")
                    maximum = create(VALID | {"nome": "Limites"}, admin_large, LARGE)

                    sql("INSERT INTO exercicio(academia_id,nome,grupo_muscular) VALUES(3,'FK','Peitoral')")
                    assert sql("SELECT descricao,ativo,length(criado_em) FROM exercicio WHERE academia_id=3") == [(None, 1, 19)]
                    with closing(sqlite3.connect(database)) as db:
                        db.execute("PRAGMA foreign_keys=ON")
                        assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
                        original = db.execute("SELECT * FROM exercicio ORDER BY id").fetchall()
                        for statement in (
                            "INSERT INTO exercicio(academia_id,nome,grupo_muscular) VALUES(999999,'FK','Peitoral')",
                            "INSERT INTO exercicio(academia_id,nome,grupo_muscular) VALUES(3,'FK','Peitoral')",
                            "DELETE FROM academia WHERE id=3", "UPDATE academia SET id=999999 WHERE id=3",
                            "UPDATE exercicio SET ativo=2 WHERE academia_id=3",
                            "UPDATE exercicio SET ativo=NULL WHERE academia_id=3",
                            "UPDATE exercicio SET nome=NULL WHERE academia_id=3",
                            "UPDATE exercicio SET academia_id=NULL WHERE academia_id=3",
                            "UPDATE exercicio SET grupo_muscular=NULL WHERE academia_id=3",
                            "UPDATE exercicio SET grupo_muscular='Cardio' WHERE academia_id=3",
                            "UPDATE exercicio SET grupo_muscular='peitoral' WHERE academia_id=3",
                            "UPDATE exercicio SET grupo_muscular=' Peitoral' WHERE academia_id=3",
                            "INSERT INTO exercicio(academia_id,nome,grupo_muscular) VALUES(3,'Inválido','Cardio')",
                        ):
                            try:
                                db.execute(statement)
                            except sqlite3.IntegrityError:
                                db.rollback()
                            else:
                                raise AssertionError("Invalid direct persistence accepted: " + statement)
                            assert db.execute("SELECT * FROM exercicio ORDER BY id").fetchall() == original
                        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

                    # Corruption stays in this fixture and must not become a public boolean silently.
                    with closing(sqlite3.connect(database)) as db:
                        db.execute("PRAGMA ignore_check_constraints=ON")
                        db.execute("UPDATE exercicio SET ativo=2 WHERE id=?", (first["id"],))
                        db.commit()
                    try:
                        request("GET", path, expected=500)
                        request("GET", "/api/exercicios", expected=500)
                        assert request("GET", "/api/exercicios", client=admin_b)
                    finally:
                        sql("UPDATE exercicio SET ativo=1 WHERE id=?", (first["id"],))

                    # Finish all creations before advancing the AUTOINCREMENT sequence to INT64_MAX.
                    for exact in (LARGE, MAXIMUM):
                        sql("UPDATE exercicio SET id=? WHERE id=?", (exact, maximum["id"]))
                        maximum["id"] = exact
                        assert request("GET", f"/api/exercicios/{exact}", client=admin_large)["id"] == exact
                        update(exact, VALID | {"nome": "Limite editado"}, admin_large)
                        status(exact, False, admin_large)
                        status(exact, True, admin_large)

                    previous_rows = snapshot()
                    sql("ALTER TABLE exercicio RENAME TO exercicio_unavailable")
                    try:
                        for method, endpoint, body in routes:
                            request(method, endpoint, body, 500)
                    finally:
                        sql("ALTER TABLE exercicio_unavailable RENAME TO exercicio")
                    assert snapshot() == previous_rows
                    assert previous == {table: sql(f"SELECT * FROM {table} ORDER BY id") for table in tables}
                    assert sql("PRAGMA foreign_key_check") == []
                    request("GET", "/api/health")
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
    print(f"TH-43 passed: {checked} HTTP checks; incremental migration, 11 UTF-8 groups, CRUD/status, "
          "role matrix, bidirectional tenant isolation, duplicate JSON rejection, int64, concurrent UNIQUE, "
          "FK/CHECK/RESTRICT/defaults, safe errors and isolated SQLite. Development DB unchanged.")
    print("TH-43 list query plan:", [row[3] for row in query_plan])


if __name__ == "__main__":
    run()
