"""TH-44: real HTTP, tenant/ownership rules and SQLite isolated from development data."""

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
IA, IB, TARGET, FOREIGN = (2**40 + value for value in (11, 12, 13, 21))
LARGE_INSTRUCTOR = LARGE + 9
FIELDS = {"id", "academia_id", "nome", "descricao", "responsavel_instrutor_id", "ativo", "criado_em"}
VALID = {"nome": "Treino A", "descricao": "Treino da academia."}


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

        with tempfile.TemporaryDirectory(prefix="th44-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "treino.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    rows = db.execute(statement, values).fetchall()
                    db.commit()
                    return rows

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    if migration.name < "010_treino.sql":
                        db.executescript(migration.read_text(encoding="utf-8"))
                db.execute("UPDATE perfil SET id=id+?", (2**40,))
                db.execute("INSERT INTO perfil(nome) VALUES('TH44 desconhecido')")
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)",
                               [(1, "A"), (2, "B"), (3, "FK isolada"), (LARGE, "Grande")])
                for identity, role, tenant in [(100, "Administrador", 1), (101, "Gestor", 1),
                        (102, "Instrutor", 1), (103, "Aluno", 1), (104, "TH44 desconhecido", 1),
                        (105, "Instrutor", 1), (106, "Instrutor", 1), (107, "Instrutor", 1),
                        (110, "Administrador", 2), (111, "Gestor", 2), (112, "Instrutor", 2),
                        (120, "Administrador", LARGE), (121, "Instrutor", LARGE), (123, "Instrutor", 1)]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,'TH44',?,?)",
                               (identity, tenant, roles[role], f"u{identity}@example.test", encoded))
                db.executemany("INSERT INTO instrutor(id,usuario_id) VALUES(?,?)",
                               [(IA, 102), (IB, 105), (TARGET, 107), (FOREIGN, 112), (LARGE_INSTRUCTOR, 121), (MAXIMUM, 123)])
                db.execute("INSERT INTO aluno(usuario_id,instrutor_id) VALUES(103,?)", (IA,))
                db.execute("INSERT INTO plano(academia_id,nome,valor_centavos,duracao_dias) VALUES(1,'Anterior',1000,30)")
                db.execute("INSERT INTO matricula(academia_id,aluno_id,plano_id,nome_plano_contratado,"
                           "valor_contratado_centavos,duracao_contratada_dias,data_inicio,data_fim,cancelado_em) "
                           "VALUES(1,1,1,'Anterior',1000,30,'2026-01-01 00:00:00','2026-01-31 00:00:00','2026-01-15 00:00:00')")
                db.execute("INSERT INTO exercicio(academia_id,nome,grupo_muscular) VALUES(1,'Anterior','Peitoral')")
                db.commit()
                tables = ("academia", "perfil", "usuario", "aluno", "instrutor", "plano", "matricula", "exercicio")
                previous = {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                db.executescript((ROOT / "migrations/010_treino.sql").read_text(encoding="utf-8"))
                assert previous == {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                assert db.execute("SELECT * FROM treino").fetchall() == []
                assert db.execute("PRAGMA foreign_key_check").fetchall() == []
                db.execute("INSERT INTO sqlite_sequence(name,seq) VALUES('treino',?)", (2**40,))
                db.commit()
            assert [column[1] for column in sql("PRAGMA table_info(treino)")] == [
                "id", "academia_id", "nome", "descricao", "responsavel_instrutor_id", "ativo", "criado_em"]
            assert {row[2:7] for row in sql("PRAGMA foreign_key_list(treino)")} == {
                ("academia", "academia_id", "id", "RESTRICT", "RESTRICT"),
                ("instrutor", "responsavel_instrutor_id", "id", "RESTRICT", "RESTRICT")}
            assert not any(row[2] for row in sql("PRAGMA index_list(treino)")), "Name must not be UNIQUE"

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
                    return sql("SELECT * FROM treino ORDER BY id")
                except sqlite3.OperationalError:
                    # Only controlled missing-table scenarios make this snapshot unavailable.
                    return None

            def request(method, path, body=None, expected=200, client=None, content_type="application/json"):
                nonlocal checked
                original = snapshot() if expected >= 400 else None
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
                    if path.startswith("/api/treinos"):
                        assert response.headers.get("Cache-Control") == "no-store"
                    if response.code >= 400:
                        assert set(payload) in ({"erro"}, {"message"})
                        if original is not None:
                            assert snapshot() == original, "Rejected request changed training records"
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
                owner = value["responsavel_instrutor_id"]
                assert owner is None or (type(owner) is int and owner > 0)
                assert type(value["ativo"]) is bool
                assert isinstance(value["criado_em"], str) and len(value["criado_em"]) == 19
                assert sql("SELECT id,academia_id,nome,descricao,responsavel_instrutor_id,ativo,criado_em "
                    "FROM treino WHERE id=?", (value["id"],)) == [(value["id"], value["academia_id"], value["nome"],
                    value["descricao"], owner, int(value["ativo"]), value["criado_em"])]

            def create(body=None, client=None, tenant=1, actor_instructor=None):
                body = VALID if body is None else body
                value = request("POST", "/api/treinos", body, 201, client)
                persisted(value)
                assert value["academia_id"] == tenant and value["ativo"] is True
                assert value["nome"] == body["nome"] and value["descricao"] == body.get("descricao")
                assert value["responsavel_instrutor_id"] == (actor_instructor or body.get("responsavel_instrutor_id"))
                assert request("GET", f'/api/treinos/{value["id"]}', client=client) == value
                return value

            def update(identity, body, client=None):
                original = sql("SELECT id,academia_id,ativo,criado_em FROM treino WHERE id=?", (identity,))
                value = request("PUT", f"/api/treinos/{identity}", body, client=client)
                persisted(value)
                assert value["id"] == identity and value["nome"] == body["nome"]
                assert value["descricao"] == body.get("descricao")
                assert value["responsavel_instrutor_id"] == body.get("responsavel_instrutor_id")
                assert sql("SELECT id,academia_id,ativo,criado_em FROM treino WHERE id=?", (identity,)) == original
                assert request("GET", f"/api/treinos/{identity}", client=client) == value
                return value

            def status(identity, active, client=None):
                original = sql("SELECT id,academia_id,nome,descricao,responsavel_instrutor_id,criado_em FROM treino WHERE id=?", (identity,))
                value = request("PUT", f"/api/treinos/{identity}/status", {"ativo": active}, client=client)
                persisted(value)
                assert value["id"] == identity and value["ativo"] is active
                assert sql("SELECT id,academia_id,nome,descricao,responsavel_instrutor_id,criado_em FROM treino WHERE id=?", (identity,)) == original
                assert request("GET", f"/api/treinos/{identity}", client=client) == value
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
                                raise RuntimeError("Isolated TH-44 server failed to start")
                            time.sleep(0.1)
                    else:
                        raise RuntimeError("Isolated TH-44 server startup timed out")

                    admin, gestor, instrutor, instrutor_two = (login(identity) for identity in (100, 101, 102, 105))
                    admin_b, gestor_b, instrutor_b = (login(identity, 2) for identity in (110, 111, 112))
                    admin_large = login(120, LARGE)
                    assert request("GET", "/api/treinos") == []
                    assert request("GET", "/api/treinos", client=gestor) == []
                    assert request("GET", "/api/treinos", client=instrutor) == []
                    first = create()
                    duplicate = create()
                    assert duplicate["id"] != first["id"]
                    assert sql("SELECT COUNT(*) FROM treino WHERE academia_id=1 AND nome=?", (VALID["nome"],)) == [(2,)]
                    path = f'/api/treinos/{first["id"]}'
                    other = create(client=admin_b, tenant=2)
                    other_owned = create(VALID | {"responsavel_instrutor_id": FOREIGN}, gestor_b, 2)
                    own = create(client=instrutor, actor_instructor=IA)
                    other_local = create(VALID | {"responsavel_instrutor_id": IB}, gestor)
                    own_two = create(VALID | {"responsavel_instrutor_id": IB}, instrutor_two, actor_instructor=IB)
                    create(VALID | {"responsavel_instrutor_id": None}, instrutor, actor_instructor=IA)
                    create(VALID | {"responsavel_instrutor_id": IA}, instrutor, actor_instructor=IA)
                    assert own["responsavel_instrutor_id"] == IA and IA != 102

                    # Positive controls cover all five routes for every allowed role, including GESTOR.
                    for client, owner in ((admin, IA), (gestor, IB), (instrutor, IA)):
                        value = create(VALID | {"responsavel_instrutor_id": owner}, client, actor_instructor=owner if client is instrutor else None)
                        payload = {"nome": "Atualizado pelo papel", "descricao": "Mudança observável", "responsavel_instrutor_id": owner}
                        edited = update(value["id"], payload, client)
                        assert edited in request("GET", "/api/treinos", client=client)
                        inactive = status(value["id"], False, client)
                        assert inactive in request("GET", "/api/treinos", client=client)
                        assert update(value["id"], payload | {"nome": "Editado inativo"}, client)["ativo"] is False
                        status(value["id"], False, client)
                        status(value["id"], True, client)
                        status(value["id"], True, client)
                    create({"nome": "Sem responsável pelo Gestor"}, gestor)
                    create(VALID | {"nome": "treino a"})
                    create(VALID | {"nome": " Treino A"})
                    for client in (admin, gestor, instrutor):
                        listed = request("GET", "/api/treinos", client=client, content_type=None)
                        expected_ids = [row[0] for row in sql("SELECT id FROM treino WHERE academia_id=1 ORDER BY id")]
                        assert [value["id"] for value in listed] == expected_ids
                        assert all(value["academia_id"] == 1 for value in listed)
                        assert all(item["id"] in expected_ids for item in (first, own, other_local))
                        assert other["id"] not in expected_ids
                        assert request("GET", f'/api/treinos/{other_local["id"]}', client=client) == other_local
                        assert request("GET", path, client=client) == first

                    # No API request may assume ownership of another Instructor's or unassigned record.
                    for client, owner, other_training in ((instrutor, IA, other_local), (instrutor_two, IB, own)):
                        for target in (other_training, first):
                            foreign_path = f'/api/treinos/{target["id"]}'
                            request("PUT", foreign_path, VALID | {"responsavel_instrutor_id": owner}, 404, client)
                            request("PUT", foreign_path + "/status", {"ativo": False}, 404, client)
                        own_path = f'/api/treinos/{own["id"] if owner == IA else own_two["id"]}'
                        for candidate in (None, IB if owner == IA else IA, FOREIGN):
                            request("PUT", own_path, VALID | {"responsavel_instrutor_id": candidate}, 403, client)
                        request("PUT", own_path, VALID, 403, client)
                        for candidate in (IB if owner == IA else IA, FOREIGN, MAXIMUM):
                            request("POST", "/api/treinos", VALID | {"responsavel_instrutor_id": candidate}, 403, client)

                    for client in (admin, gestor):
                        assigned = create(VALID | {"responsavel_instrutor_id": IA}, client)
                        update(assigned["id"], VALID | {"responsavel_instrutor_id": IB}, client)
                        update(assigned["id"], VALID | {"responsavel_instrutor_id": None}, client)
                        update(assigned["id"], VALID | {"responsavel_instrutor_id": IA}, client)
                        assert update(assigned["id"], VALID, client)["responsavel_instrutor_id"] is None
                    for description in (None, ""):
                        created = create(VALID | {"descricao": description, "responsavel_instrutor_id": None})
                        update(created["id"], VALID | {"descricao": description})
                    omitted = create({"nome": "Descrição omitida", "descricao": "Descrição anterior"})
                    assert update(omitted["id"], {"nome": "Descrição omitida"})["descricao"] is None

                    historical = create(VALID | {"responsavel_instrutor_id": TARGET})
                    history_path = f'/api/treinos/{historical["id"]}'
                    for mutation, restore, values in (
                        ("UPDATE usuario SET ativo=0 WHERE id=107", "UPDATE usuario SET ativo=1 WHERE id=107", ()),
                        ("UPDATE usuario SET perfil_id=? WHERE id=107", "UPDATE usuario SET perfil_id=? WHERE id=107", (roles["Aluno"],)),
                        ("UPDATE perfil SET ativo=0 WHERE id=?", "UPDATE perfil SET ativo=1 WHERE id=?", (roles["Instrutor"],)),
                    ):
                        sql(mutation, values)
                        try:
                            assert request("GET", history_path)["responsavel_instrutor_id"] == TARGET
                            for client in (admin, gestor):
                                update(historical["id"], VALID | {"nome": "Histórico preservado", "responsavel_instrutor_id": TARGET}, client)
                                request("POST", "/api/treinos", VALID | {"responsavel_instrutor_id": TARGET}, 400, client)
                                request("PUT", path, VALID | {"responsavel_instrutor_id": TARGET}, 400, client)
                            status(historical["id"], False, gestor)
                            status(historical["id"], True, gestor)
                        finally:
                            restore_values = (roles["Instrutor"],) if "perfil_id=?" in restore else values
                            sql(restore, restore_values)
                    update(historical["id"], VALID | {"responsavel_instrutor_id": None}, gestor)
                    update(historical["id"], VALID | {"responsavel_instrutor_id": TARGET}, gestor)
                    sql("UPDATE usuario SET academia_id=2 WHERE id=107")
                    try:
                        request("GET", history_path, expected=404)
                        request("PUT", history_path + "/status", {"ativo": False}, 404)
                        assert historical["id"] not in [value["id"] for value in request("GET", "/api/treinos")]
                    finally:
                        sql("UPDATE usuario SET academia_id=1 WHERE id=107")

                    routes = [("GET", "/api/treinos", None), ("GET", path, None),
                              ("POST", "/api/treinos", VALID), ("PUT", path, VALID),
                              ("PUT", path + "/status", {"ativo": False})]
                    forged = urllib.request.build_opener()
                    forged.addheaders = [("Cookie", "JSESSIONID=TH44-invalid")]
                    for client, code in ((anonymous, 401), (forged, 401), (login(103), 403), (login(104), 403)):
                        for method, endpoint, body in routes:
                            request(method, endpoint, body, code, client)
                            request(method, endpoint, b"{", code, client)
                    missing_specialization = login(106)
                    for method, endpoint, body in routes:
                        request(method, endpoint, body, 403, missing_specialization)

                    for client, local, external, external_owner in ((admin, first, other, FOREIGN), (admin_b, other, first, IA)):
                        external_path = f'/api/treinos/{external["id"]}'
                        absent = request("GET", "/api/treinos/999999999", expected=404, client=client)
                        assert request("GET", external_path, expected=404, client=client) == absent
                        request("PUT", external_path, VALID, 404, client)
                        request("PUT", external_path + "/status", {"ativo": False}, 404, client)
                        missing_owner = request("POST", "/api/treinos", VALID | {"responsavel_instrutor_id": 999999999}, 404, client)
                        assert request("POST", "/api/treinos", VALID | {"responsavel_instrutor_id": external_owner}, 404, client) == missing_owner
                        request("PUT", f'/api/treinos/{local["id"]}', VALID | {"responsavel_instrutor_id": external_owner}, 404, client)
                        for method, endpoint, body in (("GET", "/api/treinos", None), ("GET", f'/api/treinos/{local["id"]}', None),
                                ("POST", "/api/treinos", VALID), ("PUT", f'/api/treinos/{local["id"]}', VALID),
                                ("PUT", f'/api/treinos/{local["id"]}/status', {"ativo": True})):
                            for query in ("?academia_id=1", "?academiaId=2", "?acad%65mia_id=2", "?academia_id=1&academia_id=2", "?x", "?other=1"):
                                request(method, endpoint + query, body, 400, client)
                            for key in ("academia_id", "academiaId"):
                                request(method, endpoint, (body or {}) | {key: 2}, 400, client)
                    for client, tenant in ((admin_b, 2), (gestor_b, 2), (instrutor_b, 2)):
                        listed = request("GET", "/api/treinos", client=client)
                        assert {value["id"] for value in listed} == {other["id"], other_owned["id"]}
                        assert all(value["academia_id"] == tenant for value in listed)
                    request("PUT", path, VALID | {"responsavel_instrutor_id": FOREIGN}, 404, instrutor_b)
                    request("PUT", path + "/status", {"ativo": False}, 404, instrutor_b)

                    invalid_documents = [None, b"", b"{", b"null", [], "text", 1, True, {},
                        b'{"nome":"X",}', b'{/*comment*/"nome":"X"}', b'{"nome":"X"} {}']
                    protected = ("id", "academia_id", "academiaId", "ativo", "criado_em", "criadoEm", "unknown",
                                 "aluno_id", "exercicios", "grupo_muscular", "responsavel_id", "usuario_id", "criador_id")
                    for method, endpoint in (("POST", "/api/treinos"), ("PUT", path)):
                        for body in invalid_documents:
                            request(method, endpoint, body, 400)
                        for key in protected:
                            request(method, endpoint, VALID | {key: 1}, 400)
                        for value in (None, 1, 1.0, True, [], {}, "", " ", "\t", "\r", "\n", "\f", "\v", " \t\r\n\f\v"):
                            request(method, endpoint, VALID | {"nome": value}, 400)
                        for value in (1, True, [], {}):
                            request(method, endpoint, VALID | {"descricao": value}, 400)
                        for value in (0, -1, "1", 1.0, True, [], {}, MAXIMUM + 1, 2**64):
                            request(method, endpoint, VALID | {"responsavel_instrutor_id": value}, 400)
                        for raw in (b'{"nome":"X","nome":"Y"}', b'{"nome":"X","no\\u006de":"Y"}',
                                    b'{"nome":"X","descricao":null,"descricao":""}',
                                    b'{"nome":"X","responsavel_instrutor_id":null,"responsavel_instrutor_id":1}',
                                    b'{"nome":"X","responsavel_instrutor_id":1e2}'):
                            request(method, endpoint, raw, 400)
                        for content_type in (None, "text/plain", "application/jsonp", "application/x-www-form-urlencoded"):
                            request(method, endpoint, VALID, 400, content_type=content_type)
                    for body in invalid_documents:
                        request("PUT", path + "/status", body, 400)
                    for value in (0, 1, 1.0, "true", "false", None, [], {}):
                        request("PUT", path + "/status", {"ativo": value}, 400)
                    for key in (*protected, "nome", "descricao", "responsavel_instrutor_id"):
                        if key != "ativo":
                            request("PUT", path + "/status", {"ativo": False, key: 1}, 400)
                    for raw in (b'{"ativo":true,"ativo":false}', b'{"ativo":false,"ativo":true}',
                                b'{"ativo":true,}', b'{/*comment*/"ativo":true}', b'{"ativo":true} {}'):
                        request("PUT", path + "/status", raw, 400)
                    for content_type in (None, "text/plain", "application/jsonp"):
                        request("PUT", path + "/status", {"ativo": True}, 400, content_type=content_type)
                    for endpoint in ("/api/treinos", path):
                        request("GET", endpoint, {}, 400)
                        request("GET", endpoint, b" ", 400)
                    charset = request("POST", "/api/treinos", VALID, 201, content_type="application/json; charset=utf-8")
                    persisted(charset)
                    persisted(request("PUT", path, VALID, content_type="application/json; charset=utf-8"))
                    persisted(request("PUT", path + "/status", {"ativo": True}, content_type="application/json; charset=utf-8"))

                    for invalid_id in ("0", "-1", "+1", "1.0", "1e2", "%201", "1%20", "1x", "text", str(MAXIMUM + 1)):
                        endpoint = "/api/treinos/" + invalid_id
                        request("GET", endpoint, expected=400)
                        request("PUT", endpoint, VALID, 400)
                        request("PUT", endpoint + "/status", {"ativo": False}, 400)
                    for identity in (1, LARGE, MAXIMUM):
                        endpoint = f"/api/treinos/{identity}"
                        request("GET", endpoint, expected=404)
                        request("PUT", endpoint, VALID, 404)
                        request("PUT", endpoint + "/status", {"ativo": False}, 404)
                    request("POST", "/api/treinos", VALID | {"responsavel_instrutor_id": LARGE}, 404)
                    maximum_ref = create(VALID | {"responsavel_instrutor_id": MAXIMUM})
                    update(maximum_ref["id"], VALID | {"responsavel_instrutor_id": MAXIMUM})

                    for table, identity, denied in (("academia", 1, 401), ("usuario", 100, 401),
                                                    ("perfil", roles["Administrador"], 403)):
                        revoked = login(100)
                        sql(f"UPDATE {table} SET ativo=0 WHERE id=?", (identity,))
                        try:
                            for method, endpoint, body in routes:
                                request(method, endpoint, body, denied, revoked)
                        finally:
                            sql(f"UPDATE {table} SET ativo=1 WHERE id=?", (identity,))
                        request("GET", path, expected=200 if denied == 403 else 401, client=revoked)
                    admin = login(100)

                    # Equal names are valid even when independent clients create together.
                    clients = [login(100), login(101)]
                    barrier = threading.Barrier(2)

                    def concurrent_create(index):
                        barrier.wait(timeout=10)
                        req = urllib.request.Request(base + "/api/treinos", method="POST", data=json.dumps({"nome": "Concorrente"}).encode(),
                                                     headers={"Content-Type": "application/json"})
                        with clients[index].open(req, timeout=20) as response:
                            content = response.read()
                            safe(content)
                            assert response.code == 201 and response.headers.get("Cache-Control") == "no-store"
                            return json.loads(content)

                    with ThreadPoolExecutor(max_workers=2) as pool:
                        concurrent = list(pool.map(concurrent_create, range(2)))
                    checked += len(concurrent)
                    assert len({value["id"] for value in concurrent}) == 2
                    for value in concurrent:
                        persisted(value)
                    assert sql("SELECT COUNT(*) FROM treino WHERE academia_id=1 AND nome='Concorrente'") == [(2,)]

                    # Runtime FK loss rolls back parent deletions, without mutating production state.
                    sql(f"CREATE TRIGGER lose_academia BEFORE INSERT ON treino WHEN NEW.nome='TH44 FK loss' "
                        f"BEGIN DELETE FROM instrutor WHERE usuario_id=121; DELETE FROM usuario WHERE academia_id={LARGE}; "
                        f"DELETE FROM academia WHERE id={LARGE}; END")
                    request("POST", "/api/treinos", {"nome": "TH44 FK loss"}, 409, admin_large)
                    assert sql("SELECT id FROM academia WHERE id=?", (LARGE,)) == [(LARGE,)]
                    assert sql("SELECT id FROM instrutor WHERE id=?", (LARGE_INSTRUCTOR,)) == [(LARGE_INSTRUCTOR,)]
                    sql("DROP TRIGGER lose_academia")
                    large = create(VALID | {"responsavel_instrutor_id": LARGE_INSTRUCTOR}, admin_large, LARGE)
                    assert large["responsavel_instrutor_id"] > 2**53
                    sql("CREATE TRIGGER unexpected_check AFTER INSERT ON treino WHEN NEW.nome='TH44 CHECK' "
                        "BEGIN UPDATE treino SET ativo=2 WHERE id=NEW.id; END")
                    request("POST", "/api/treinos", {"nome": "TH44 CHECK"}, 500)
                    sql("DROP TRIGGER unexpected_check")

                    sql("INSERT INTO treino(academia_id,nome) VALUES(3,'FK')")
                    sql("INSERT INTO treino(academia_id,nome,responsavel_instrutor_id) VALUES(1,'FK instrutor',?)", (TARGET,))
                    assert sql("SELECT descricao,responsavel_instrutor_id,ativo,length(criado_em) FROM treino WHERE academia_id=3") == [(None, None, 1, 19)]
                    with closing(sqlite3.connect(database)) as db:
                        db.execute("PRAGMA foreign_keys=ON")
                        original = db.execute("SELECT * FROM treino ORDER BY id").fetchall()
                        for statement, values in (
                            ("INSERT INTO treino(academia_id,nome) VALUES(999999,'FK')", ()),
                            ("INSERT INTO treino(academia_id,nome,responsavel_instrutor_id) VALUES(3,'FK',999999)", ()),
                            ("DELETE FROM academia WHERE id=3", ()), ("UPDATE academia SET id=999999 WHERE id=3", ()),
                            ("DELETE FROM instrutor WHERE id=?", (TARGET,)), ("UPDATE instrutor SET id=999999 WHERE id=?", (TARGET,)),
                            ("UPDATE treino SET ativo=2 WHERE academia_id=3", ()),
                            ("UPDATE treino SET ativo=NULL WHERE academia_id=3", ()),
                            ("UPDATE treino SET nome=NULL WHERE academia_id=3", ()),
                            ("UPDATE treino SET academia_id=NULL WHERE academia_id=3", ()),
                        ):
                            try:
                                db.execute(statement, values)
                            except sqlite3.IntegrityError:
                                db.rollback()
                            else:
                                raise AssertionError("Invalid direct persistence accepted: " + statement)
                            assert db.execute("SELECT * FROM treino ORDER BY id").fetchall() == original
                        db.execute("INSERT INTO treino(academia_id,nome) VALUES(3,'FK')")
                        db.execute("INSERT INTO treino(academia_id,nome) VALUES(2,'FK')")
                        db.commit()
                        assert db.execute("SELECT COUNT(*) FROM treino WHERE nome='FK'").fetchone() == (3,)
                        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

                    # Corruption is confined to this fixture and must not normalize into a public boolean.
                    with closing(sqlite3.connect(database)) as db:
                        db.execute("PRAGMA ignore_check_constraints=ON")
                        db.execute("UPDATE treino SET ativo=2 WHERE id=?", (first["id"],))
                        db.commit()
                    try:
                        request("GET", path, expected=500)
                        request("GET", "/api/treinos", expected=500)
                        assert request("GET", "/api/treinos", client=admin_b)
                    finally:
                        sql("UPDATE treino SET ativo=1 WHERE id=?", (first["id"],))

                    # All successful creations finish before seeding maximum primary keys.
                    for exact in (LARGE, MAXIMUM):
                        sql("UPDATE treino SET id=? WHERE id=?", (exact, large["id"]))
                        large["id"] = exact
                        assert request("GET", f"/api/treinos/{exact}", client=admin_large)["id"] == exact
                        update(exact, VALID | {"responsavel_instrutor_id": LARGE_INSTRUCTOR}, admin_large)
                        status(exact, False, admin_large)
                        status(exact, True, admin_large)
                    original = snapshot()
                    sql("ALTER TABLE treino RENAME TO treino_unavailable")
                    try:
                        for method, endpoint, body in routes:
                            request(method, endpoint, body, 500)
                    finally:
                        sql("ALTER TABLE treino_unavailable RENAME TO treino")
                    assert snapshot() == original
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
    print(f"TH-44 passed: {checked} HTTP checks; incremental 001-010, exact int64, complete role matrix, "
          "Instructor resolution/ownership, historical responsibility, tenant isolation, duplicate names, "
          "strict contracts, FK/RESTRICT/CHECK/defaults and safe errors. Development DB unchanged.")


if __name__ == "__main__":
    run()
