"""TH-46: real HTTP assignment, self-service and isolated SQLite contracts."""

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
SELF = "/api/me/treino"
TREINO_FIELDS = {"id", "nome", "descricao", "ativo", "atribuido_em", "exercicios"}
ITEM_FIELDS = {"id", "exercicio_id", "nome", "descricao", "grupo_muscular", "ativo",
               "series", "repeticoes", "descanso_segundos", "ordem"}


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
                (PASSWORD.encode(), encoded.encode(), b'"senha_hash"', b'"senha"', b"$argon2id$")), "Credential exposed"
            if internal:
                assert not any(token in content.lower() for token in
                    (b"select ", b"insert ", b"update ", b"sqlite", b"constraint", b"schema", b"traceback", b".db", b"c:\\")), "Internal detail exposed"

        with tempfile.TemporaryDirectory(prefix="th46-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "aluno_treino.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    result = db.execute(statement, values).fetchall()
                    db.commit()
                    return result

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    if migration.name < "012_aluno_treino.sql":
                        db.executescript(migration.read_text(encoding="utf-8"))
                db.execute("UPDATE perfil SET id=id+?", (2**40,))
                db.execute("INSERT INTO perfil(nome) VALUES('TH46 desconhecido')")
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)", [(1, "A"), (2, "B"), (LARGE, "Grande")])
                for identity, role, academy in [(100, "Administrador", 1), (101, "Gestor", 1),
                        (102, "Instrutor", 1), (103, "Aluno", 1), (104, "Aluno", 1),
                        (105, "Instrutor", 1), (106, "TH46 desconhecido", 1), (107, "Instrutor", 1),
                        (108, "Aluno", 1), (109, "Aluno", 1), (110, "Administrador", 2),
                        (111, "Gestor", 2), (112, "Instrutor", 2), (113, "Aluno", 2),
                        (120, "Administrador", LARGE), (121, "Aluno", LARGE), (122, "Aluno", LARGE)]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,'TH46',?,?)",
                               (identity, academy, roles[role], f"u{identity}@example.test", encoded))
                db.executemany("INSERT INTO instrutor(id,usuario_id) VALUES(?,?)", [(501, 102), (502, 105), (601, 112)])
                db.executemany("INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(?,?,?)",
                               [(503, 103, 501), (504, 104, 502), (508, 108, 501), (509, 109, None), (703, 113, 601)])
                db.execute("INSERT INTO plano(academia_id,nome,valor_centavos,duracao_dias) VALUES(1,'Anterior',1000,30)")
                db.execute("INSERT INTO matricula(academia_id,aluno_id,plano_id,nome_plano_contratado,"
                           "valor_contratado_centavos,duracao_contratada_dias,data_inicio,data_fim,cancelado_em) "
                           "VALUES(1,503,1,'Anterior',1000,30,'2026-01-01 00:00:00','2026-01-31 00:00:00','2026-01-15 00:00:00')")
                db.executemany("INSERT INTO treino(id,academia_id,nome,descricao,responsavel_instrutor_id) VALUES(?,?,?,?,?)",
                               [(31, 1, "Treino A", None, 501), (32, 1, "Treino B", "Descrição B", 502),
                                (33, 1, "Treino vazio", None, None), (34, 1, "Outro próprio", "Troca", 501),
                                (41, 2, "Treino externo", None, 601)])
                db.executemany("INSERT INTO exercicio(id,academia_id,nome,descricao,grupo_muscular) VALUES(?,?,?,?,?)",
                               [(71, 1, "Primeiro", None, "Peitoral"), (72, 1, "Segundo", "Descrição", "Costas"),
                                (73, 1, "Terceiro", None, "Ombros"), (81, 2, "Externo", None, "Peitoral")])
                db.executemany("INSERT INTO treino_exercicio(id,treino_id,exercicio_id,series,repeticoes,descanso_segundos,ordem) "
                               "VALUES(?,?,?,?,?,?,?)", [(91, 31, 71, 3, 12, None, 10),
                                (92, 31, 72, 4, 8, 0, 2), (93, 31, 73, 5, 6, 90, 5), (94, 41, 81, 2, 15, 30, 1)])
                db.commit()
                tables = ("academia", "perfil", "usuario", "aluno", "instrutor", "plano", "matricula", "exercicio", "treino", "treino_exercicio")
                previous = {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                db.executescript((ROOT / "migrations/012_aluno_treino.sql").read_text(encoding="utf-8"))
                assert previous == {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                assert db.execute("SELECT * FROM aluno_treino").fetchall() == []
                assert db.execute("PRAGMA foreign_key_check").fetchall() == []
            assert [row[1] for row in sql("PRAGMA table_info(aluno_treino)")] == ["id", "aluno_id", "treino_id", "atribuido_em"]
            assert {row[2:7] for row in sql("PRAGMA foreign_key_list(aluno_treino)")} == {
                ("aluno", "aluno_id", "id", "RESTRICT", "RESTRICT"),
                ("treino", "treino_id", "id", "RESTRICT", "RESTRICT")}

            # Each rejection isolates the named FK/UNIQUE/NOT NULL with valid other values.
            sql("INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(509,33)")
            with closing(sqlite3.connect(database)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                original = db.execute("SELECT * FROM aluno_treino ORDER BY id").fetchall()
                for statement, values in [
                        ("INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(999999,31)", ()),
                        ("INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(508,999999)", ()),
                        ("INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(509,32)", ()),
                        ("DELETE FROM aluno WHERE id=509", ()), ("UPDATE aluno SET id=999999 WHERE id=509", ()),
                        ("DELETE FROM treino WHERE id=33", ()), ("UPDATE treino SET id=999999 WHERE id=33", ()),
                        ("UPDATE aluno_treino SET aluno_id=NULL", ()), ("UPDATE aluno_treino SET treino_id=NULL", ()),
                        ("UPDATE aluno_treino SET atribuido_em=NULL", ())]:
                    try:
                        db.execute(statement, values)
                    except sqlite3.IntegrityError:
                        db.rollback()
                    else:
                        raise AssertionError("Invalid direct assignment accepted: " + statement)
                    assert db.execute("SELECT * FROM aluno_treino ORDER BY id").fetchall() == original
                db.execute("INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(508,33)")
                assert db.execute("SELECT COUNT(*) FROM aluno_treino WHERE treino_id=33").fetchone() == (2,)
                db.commit()
            sql("DELETE FROM aluno_treino")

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

            def path(aluno):
                return f"/api/alunos/{aluno}/treino"

            def snapshot():
                try:
                    return sql("SELECT * FROM aluno_treino ORDER BY id")
                except sqlite3.OperationalError:
                    # Only the controlled missing-table error fixture lacks this snapshot.
                    return None

            def request(method, endpoint, body=None, expected=200, actor=None, content_type="application/json"):
                nonlocal checked
                original = snapshot() if expected >= 400 or method == "GET" else None
                raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode() if body is not None else None
                req = urllib.request.Request(base + endpoint, method=method, data=raw,
                    headers={} if content_type is None else {"Content-Type": content_type})
                try:
                    response = (actor or admin).open(req, timeout=20)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, endpoint, response.code, expected, content)
                    safe(content, response.code >= 400)
                    assert "application/json" in response.headers.get("Content-Type", "")
                    if endpoint == SELF or endpoint.startswith(SELF + "?") or endpoint.endswith("/treino") or "/treino?" in endpoint:
                        assert response.headers.get("Cache-Control") == "no-store"
                    value = json.loads(content)
                    safe(json.dumps(value, ensure_ascii=False).encode(), expected >= 400)
                    if expected >= 400:
                        assert set(value) in ({"erro"}, {"message"})
                    if original is not None:
                        assert snapshot() == original, "Read/rejected request changed current assignments"
                    checked += 1
                    return value

            def login(identity, academy=1):
                actor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                value = request("POST", "/api/auth/login", {"academia_id": academy,
                    "email": f"u{identity}@example.test", "senha": PASSWORD}, actor=actor)
                assert value["userId"] == identity and value["academiaId"] == academy
                return actor

            def projection(aluno):
                row = sql("SELECT t.id,t.nome,t.descricao,t.ativo,a.atribuido_em FROM aluno_treino a "
                          "JOIN treino t ON t.id=a.treino_id WHERE a.aluno_id=?", (aluno,))
                if not row:
                    return {"treino": None}
                identity, name, description, active, assigned = row[0]
                items = [{"id": r[0], "exercicio_id": r[1], "nome": r[2], "descricao": r[3],
                          "grupo_muscular": r[4], "ativo": bool(r[5]), "series": r[6], "repeticoes": r[7],
                          "descanso_segundos": r[8], "ordem": r[9]}
                         for r in sql("SELECT te.id,x.id,x.nome,x.descricao,x.grupo_muscular,x.ativo,te.series,te.repeticoes,"
                                      "te.descanso_segundos,te.ordem FROM treino_exercicio te JOIN exercicio x ON x.id=te.exercicio_id "
                                      "WHERE te.treino_id=? ORDER BY te.ordem,te.id", (identity,))]
                return {"treino": {"id": identity, "nome": name, "descricao": description, "ativo": bool(active),
                                   "atribuido_em": assigned, "exercicios": items}}

            def check_projection(value, aluno):
                assert value == projection(aluno), (value, projection(aluno))
                assert set(value) == {"treino"}
                if value["treino"] is not None:
                    treino = value["treino"]
                    assert set(treino) == TREINO_FIELDS
                    assert type(treino["id"]) is int and treino["id"] > 0
                    assert type(treino["ativo"]) is bool
                    assert len(treino["atribuido_em"]) == 19
                    for item in treino["exercicios"]:
                        assert set(item) == ITEM_FIELDS
                        assert type(item["ativo"]) is bool
                        for field in ("id", "exercicio_id", "series", "repeticoes", "ordem"):
                            assert type(item[field]) is int and item[field] > 0
                        assert item["descanso_segundos"] is None or type(item["descanso_segundos"]) is int
                return value

            def read(aluno, actor=None):
                return check_projection(request("GET", path(aluno), actor=actor, content_type=None), aluno)

            def self_read(aluno, actor):
                return check_projection(request("GET", SELF, actor=actor, content_type=None), aluno)

            def assign(aluno, treino, actor=None):
                parents = {table: sql(f"SELECT * FROM {table} ORDER BY id") for table in ("aluno", "treino", "exercicio", "treino_exercicio")}
                old = sql("SELECT id,treino_id,atribuido_em FROM aluno_treino WHERE aluno_id=?", (aluno,))
                value = check_projection(request("PUT", path(aluno), {"treino_id": treino}, actor=actor), aluno)
                current = sql("SELECT id,treino_id,atribuido_em FROM aluno_treino WHERE aluno_id=?", (aluno,))
                assert len(current) == 1 and current[0][1] == treino
                assert value["treino"]["id"] == treino
                if old:
                    assert current[0][0] == old[0][0], "Reassignment must preserve association identity"
                    if old[0][1] == treino:
                        assert current[0][2] == old[0][2], "Idempotent PUT must preserve assignment timestamp"
                assert parents == {table: sql(f"SELECT * FROM {table} ORDER BY id") for table in parents}
                assert read(aluno, actor) == value
                return value

            with (directory / "server.log").open("w+b") as log:
                server = subprocess.Popen([str(ROOT / "build/traininghub.exe")], cwd=directory, env=env,
                    stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                try:
                    for _ in range(100):
                        try:
                            request("GET", "/api/health", actor=anonymous)
                            break
                        except urllib.error.URLError:
                            if server.poll() is not None:
                                raise RuntimeError("Isolated TH-46 server failed to start")
                            time.sleep(.1)
                    else:
                        raise RuntimeError("Isolated TH-46 server startup timed out")

                    admin, gestor, instructor, instructor_two = (login(i) for i in (100, 101, 102, 105))
                    own, peer, empty = (login(i) for i in (103, 104, 108))
                    unknown, no_specialization = (login(i) for i in (106, 107))
                    # The missing specialization belongs to the large tenant, without borrowing a local Aluno ID.
                    missing_aluno = login(122, LARGE)
                    admin_b, gestor_b, instructor_b, student_b = (login(i, 2) for i in (110, 111, 112, 113))
                    admin_large = login(120, LARGE)
                    assert read(503) == {"treino": None}
                    assert self_read(503, own) == {"treino": None}
                    assert self_read(508, empty) == {"treino": None}
                    request("GET", SELF, expected=404, actor=missing_aluno)

                    for client in (admin, gestor):
                        initial = assign(503, 31, client)
                        assert initial["treino"]["descricao"] is None
                        assert [item["ordem"] for item in initial["treino"]["exercicios"]] == [2, 5, 10]
                        sql("UPDATE aluno_treino SET atribuido_em='2001-02-03 04:05:06' WHERE aluno_id=503")
                        repeated = assign(503, 31, client)
                        assert repeated["treino"]["atribuido_em"] == "2001-02-03 04:05:06"
                        switched = assign(503, 34, client)
                        assert switched["treino"]["atribuido_em"] != "2001-02-03 04:05:06"
                        assert switched["treino"]["atribuido_em"] == sql("SELECT atribuido_em FROM aluno_treino WHERE aluno_id=503")[0][0]
                        assert assign(503, 33, client)["treino"]["exercicios"] == []
                        assign(503, 31, client)
                    assert self_read(503, own) == read(503)
                    assign(504, 32, gestor)
                    assert self_read(504, peer)["treino"]["id"] == 32
                    assert self_read(503, own)["treino"]["id"] == 31
                    assert self_read(508, empty) == {"treino": None}

                    # Instructor read follows the current student link, not current workout ownership.
                    assign(503, 31, instructor)
                    for aluno in (504, 509):
                        request("GET", path(aluno), expected=404, actor=instructor)
                        request("PUT", path(aluno), {"treino_id": 31}, 404, instructor)
                    for treino in (32, 33):
                        request("PUT", path(503), {"treino_id": treino}, 404, instructor)
                    assert read(508, instructor) == {"treino": None}
                    sql("UPDATE treino SET responsavel_instrutor_id=502 WHERE id=31")
                    assert read(503, instructor)["treino"]["id"] == 31
                    request("PUT", path(503), {"treino_id": 31}, 404, instructor)
                    sql("UPDATE treino SET responsavel_instrutor_id=501 WHERE id=31")
                    sql("UPDATE aluno SET instrutor_id=502 WHERE id=503")
                    request("GET", path(503), expected=404, actor=instructor)
                    request("PUT", path(503), {"treino_id": 31}, 404, instructor)
                    assert read(503, instructor_two)["treino"]["id"] == 31
                    sql("UPDATE aluno SET instrutor_id=501 WHERE id=503")

                    # Administrative paths must not require the responsible user's current eligibility.
                    for client in (admin, gestor):
                        sql("UPDATE usuario SET ativo=0 WHERE id=102")
                        try:
                            assert read(503, client)["treino"]["id"] == 31
                            assign(503, 34, client)
                            assign(503, 31, client)
                        finally:
                            sql("UPDATE usuario SET ativo=1 WHERE id=102")

                    # Historical workout inactivity preserves reads and exact idempotence, never a new assignment.
                    sql("UPDATE treino SET ativo=0 WHERE id=31")
                    try:
                        for client in (admin, gestor, instructor):
                            sql("UPDATE aluno_treino SET atribuido_em='2001-02-03 04:05:06' WHERE aluno_id=503")
                            assert assign(503, 31, client)["treino"]["ativo"] is False
                            assert read(503, client)["treino"]["atribuido_em"] == "2001-02-03 04:05:06"
                        assert self_read(503, own)["treino"]["ativo"] is False
                        request("PUT", path(508), {"treino_id": 31}, 400)
                        request("PUT", path(504), {"treino_id": 31}, 400, gestor)
                    finally:
                        sql("UPDATE treino SET ativo=1 WHERE id=31")

                    # New assignment/switch rejects ineligible students; existing administrative reads remain.
                    for mutation, values, restore, restored in [
                            ("UPDATE usuario SET ativo=0 WHERE id=103", (), "UPDATE usuario SET ativo=1 WHERE id=103", ()),
                            ("UPDATE usuario SET perfil_id=? WHERE id=103", (roles["Instrutor"],),
                             "UPDATE usuario SET perfil_id=? WHERE id=103", (roles["Aluno"],)),
                            ("UPDATE perfil SET ativo=0 WHERE id=?", (roles["Aluno"],),
                             "UPDATE perfil SET ativo=1 WHERE id=?", (roles["Aluno"],))]:
                        sql(mutation, values)
                        try:
                            for client in (admin, gestor):
                                assert read(503, client)["treino"]["id"] == 31
                                request("PUT", path(503), {"treino_id": 34}, 400, client)
                        finally:
                            sql(restore, restored)
                    sql("UPDATE usuario SET ativo=0 WHERE id=109")
                    try:
                        request("PUT", path(509), {"treino_id": 33}, 400)
                    finally:
                        sql("UPDATE usuario SET ativo=1 WHERE id=109")

                    # Live projection updates both students sharing a workout; inactive exercises remain visible.
                    assign(508, 31)
                    sql("UPDATE treino SET nome='Treino atual editado',descricao='Descrição atual' WHERE id=31")
                    sql("UPDATE exercicio SET nome='Exercício atual',descricao='Catálogo atual',grupo_muscular='Costas',ativo=0 WHERE id=71")
                    sql("UPDATE treino_exercicio SET series=9,repeticoes=17,descanso_segundos=0,ordem=1 WHERE id=91")
                    for aluno, client in ((503, own), (508, empty)):
                        value = self_read(aluno, client)["treino"]
                        assert value["nome"] == "Treino atual editado" and value["descricao"] == "Descrição atual"
                        assert value["exercicios"][0] == {"id": 91, "exercicio_id": 71, "nome": "Exercício atual",
                            "descricao": "Catálogo atual", "grupo_muscular": "Costas", "ativo": False,
                            "series": 9, "repeticoes": 17, "descanso_segundos": 0, "ordem": 1}
                        assert [item["ordem"] for item in value["exercicios"]] == [1, 2, 5]

                    assign(703, 41, admin_b)
                    assert self_read(703, student_b)["treino"]["id"] == 41
                    for client, local, foreign, local_t, foreign_t in ((admin, 503, 703, 31, 41), (admin_b, 703, 503, 41, 31)):
                        missing = request("GET", path(999999), expected=404, actor=client)
                        assert request("GET", path(foreign), expected=404, actor=client) == missing
                        request("PUT", path(foreign), {"treino_id": local_t}, 404, client)
                        request("PUT", path(local), {"treino_id": foreign_t}, 404, client)
                        request("PUT", path(999999), {"treino_id": local_t}, 404, client)
                        request("PUT", path(local), {"treino_id": 999999}, 404, client)
                    for client in (gestor_b, instructor_b):
                        assert read(703, client)["treino"]["id"] == 41
                        assign(703, 41, client)
                    # The existing catalog API remains inaccessible to students.
                    request("GET", "/api/treinos/31/exercicios", expected=403, actor=own)

                    administrative = [("GET", path(503), None), ("PUT", path(503), {"treino_id": 31})]
                    for client in (own, peer, unknown):
                        for method, endpoint, body in administrative:
                            request(method, endpoint, body, 403, client)
                            request(method, endpoint + "?x=1", b"{", 403, client)
                    for client in (admin, gestor, instructor, instructor_two, unknown):
                        request("GET", SELF, expected=403, actor=client)
                        request("GET", SELF + "?aluno_id=503", b"{", 403, client)
                    for method, endpoint, body in administrative:
                        request(method, endpoint, body, 403, no_specialization)
                    forged = urllib.request.build_opener()
                    forged.addheaders = [("Cookie", "JSESSIONID=TH46-invalid")]
                    for client in (anonymous, forged):
                        for method, endpoint, body in administrative + [("GET", SELF, None)]:
                            request(method, endpoint, body, 401, client)
                            request(method, endpoint + "?x=1", b"{", 401, client)

                    invalid_documents = [None, b"", b"{", b"null", [], "text", 1, True, {},
                        b'{"treino_id":31,}', b'{/*comment*/"treino_id":31}', b'{"treino_id":31} {}',
                        b'{"treino_id":31,"treino_id":34}', b'{"treino_id":31,"tr\\u0065ino_id":34}',
                        b'{"treino_id":3.1e1}']
                    for body in invalid_documents:
                        request("PUT", path(503), body, 400)
                    for value in (None, 0, -1, 1.0, "31", True, False, [], {}, MAXIMUM + 1, 2**64):
                        request("PUT", path(503), {"treino_id": value}, 400)
                    for key in ("id", "aluno_id", "usuario_id", "academia_id", "academiaId", "instrutor_id", "atribuido_em", "ativo", "nome", "unknown"):
                        request("PUT", path(503), {"treino_id": 31, key: 1}, 400)
                    for content_type in (None, "text/plain", "application/jsonp", "application/x-www-form-urlencoded"):
                        request("PUT", path(503), {"treino_id": 31}, 400, content_type=content_type)
                    check_projection(request("PUT", path(503), {"treino_id": 31},
                                             content_type="application/json; charset=utf-8"), 503)
                    for method, endpoint, body, client in [("GET", path(503), None, admin),
                            ("PUT", path(503), {"treino_id": 31}, admin), ("GET", SELF, None, own)]:
                        for query in ("?aluno_id=504", "?usuario_id=104", "?academia_id=2", "?treino_id=41", "?x", "?aluno_id=503&aluno_id=504"):
                            request(method, endpoint + query, body, 400, client)
                    for endpoint, client in ((path(503), admin), (SELF, own)):
                        for body in ({}, [], b"null", b" ", b"{"):
                            request("GET", endpoint, body, 400, client, content_type=None)
                    for invalid in ("0", "-1", "+1", "1.0", "1e2", "%201", "1%20", "1x", "text", str(MAXIMUM + 1)):
                        request("GET", path(invalid), expected=400)
                        request("PUT", path(invalid), {"treino_id": 31}, 400)

                    # All three operations retain the infrastructure's session revalidation.
                    for table, identity, denied in (("academia", 1, 401), ("usuario", 100, 401),
                                                    ("perfil", roles["Administrador"], 403)):
                        revoked = login(100)
                        sql(f"UPDATE {table} SET ativo=0 WHERE id=?", (identity,))
                        try:
                            for method, endpoint, body in administrative:
                                request(method, endpoint, body, denied, revoked)
                        finally:
                            sql(f"UPDATE {table} SET ativo=1 WHERE id=?", (identity,))
                        request("GET", path(503), expected=200 if denied == 403 else 401, actor=revoked)
                    admin = login(100)
                    for table, identity, denied in (("usuario", 103, 401), ("perfil", roles["Aluno"], 403), ("academia", 1, 401)):
                        revoked = login(103)
                        sql(f"UPDATE {table} SET ativo=0 WHERE id=?", (identity,))
                        try:
                            request("GET", SELF, expected=denied, actor=revoked)
                        finally:
                            sql(f"UPDATE {table} SET ativo=1 WHERE id=?", (identity,))
                        request("GET", SELF, expected=200 if denied == 403 else 401, actor=revoked)
                    own = login(103)

                    # Concurrent valid writes keep a single current assignment, regardless of winner.
                    clients = [login(100), login(101)]
                    barrier = threading.Barrier(2)
                    def concurrent_assign(index):
                        barrier.wait(timeout=10)
                        return request("PUT", path(509), {"treino_id": (31, 34)[index]}, actor=clients[index])
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        results = list(pool.map(concurrent_assign, range(2)))
                    assert all(set(value) == {"treino"} and value["treino"]["id"] in (31, 34) for value in results)
                    assert sql("SELECT COUNT(*) FROM aluno_treino WHERE aluno_id=509") == [(1,)]
                    assert read(509)["treino"]["id"] in (31, 34)

                    # TH-51: the live projection follows changes made only through the module APIs
                    # (TH-43 catalog, TH-44 workout, TH-45 composition), without SQL writes.
                    created = request("POST", "/api/exercicios", {"nome": "TH51 Agachamento",
                        "grupo_muscular": "Quadríceps"}, 201)
                    second = request("POST", "/api/exercicios", {"nome": "TH51 Remada",
                        "descricao": "Catálogo API", "grupo_muscular": "Costas"}, 201, gestor)
                    workout = request("POST", "/api/treinos", {"nome": "TH51 Treino API"}, 201, instructor)
                    assert workout["responsavel_instrutor_id"] == 501 and workout["ativo"] is True
                    composition = f"/api/treinos/{workout['id']}/exercicios"
                    first_item = request("POST", composition, {"exercicio_id": created["id"], "series": 3,
                        "repeticoes": 10, "descanso_segundos": 60, "ordem": 1}, 201, instructor)
                    second_item = request("POST", composition, {"exercicio_id": second["id"], "series": 4,
                        "repeticoes": 8, "ordem": 2}, 201, instructor)
                    value = assign(508, workout["id"], instructor)["treino"]
                    assert [(i["exercicio_id"], i["ordem"]) for i in value["exercicios"]] == \
                        [(created["id"], 1), (second["id"], 2)]
                    assert self_read(508, empty) == read(508, instructor)

                    request("PUT", f"/api/treinos/{workout['id']}", {"nome": "TH51 Renomeado", "descricao": "Via API",
                        "responsavel_instrutor_id": 501}, actor=instructor)
                    request("PUT", f"{composition}/{first_item['id']}", {"exercicio_id": created["id"], "series": 5,
                        "repeticoes": 5, "ordem": 3}, actor=instructor)
                    request("PUT", f"/api/exercicios/{second['id']}/status", {"ativo": False}, actor=gestor)
                    value = self_read(508, empty)["treino"]
                    assert (value["nome"], value["descricao"], value["ativo"]) == ("TH51 Renomeado", "Via API", True)
                    assert [(i["exercicio_id"], i["ativo"], i["series"], i["descanso_segundos"], i["ordem"])
                            for i in value["exercicios"]] == [(second["id"], False, 4, None, 2), (created["id"], True, 5, None, 3)]
                    # The inactive exercise stays in the workout but cannot enter a new association (TH-45).
                    request("POST", composition, {"exercicio_id": second["id"], "series": 1, "repeticoes": 1,
                        "ordem": 9}, 400, instructor)

                    removal = urllib.request.Request(f"{base}{composition}/{second_item['id']}", method="DELETE")
                    with instructor.open(removal, timeout=20) as response:
                        assert response.code == 204 and response.read() == b""
                    checked += 1
                    assert [i["exercicio_id"] for i in self_read(508, empty)["treino"]["exercicios"]] == [created["id"]]

                    # Workout inactivated through its status API: readable and repeatable, never a new target.
                    request("PUT", f"/api/treinos/{workout['id']}/status", {"ativo": False}, actor=instructor)
                    assert self_read(508, empty)["treino"]["ativo"] is False
                    assert assign(508, workout["id"], instructor)["treino"]["ativo"] is False
                    request("PUT", path(503), {"treino_id": workout["id"]}, 400, instructor)
                    request("PUT", f"/api/treinos/{workout['id']}/status", {"ativo": True}, actor=instructor)
                    request("PUT", f"/api/exercicios/{second['id']}/status", {"ativo": True}, actor=gestor)
                    # Another tenant never sees the workout or the assignment created above.
                    request("GET", path(508), expected=404, actor=admin_b)
                    request("GET", f"/api/treinos/{workout['id']}", expected=404, actor=admin_b)
                    request("PUT", path(703), {"treino_id": workout["id"]}, 404, admin_b)

                    # An unexpected persistence failure must not become a generic 409.
                    sql("CREATE TRIGGER unexpected_not_null AFTER UPDATE ON aluno_treino "
                        "WHEN NEW.aluno_id=503 BEGIN UPDATE aluno_treino SET atribuido_em=NULL WHERE id=NEW.id; END")
                    request("PUT", path(503), {"treino_id": 34}, 500)
                    sql("DROP TRIGGER unexpected_not_null")

                    # Exact int64 covers Aluno/Usuario/Treino/item/Exercicio IDs and quantities.
                    for exact, user in ((LARGE, 121), (MAXIMUM, 122)):
                        sql("INSERT INTO aluno(id,usuario_id) VALUES(?,?)", (exact, user))
                        sql("INSERT INTO treino(id,academia_id,nome) VALUES(?,?,'Int64')", (exact, LARGE))
                        sql("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES(?,?,?,'Peitoral')",
                            (exact, LARGE, f"Int64 {exact}"))
                        sql("INSERT INTO treino_exercicio(id,treino_id,exercicio_id,series,repeticoes,descanso_segundos,ordem) VALUES(?,?,?,?,?,?,?)",
                            (exact, exact, exact, exact, exact, exact, exact))
                        large_student = login(user, LARGE)
                        value = assign(exact, exact, admin_large)["treino"]
                        assert value["id"] == exact and value["exercicios"][0]["id"] == exact
                        assert self_read(exact, large_student)["treino"] == value
                        sql("UPDATE aluno_treino SET id=?,atribuido_em='2001-02-03 04:05:06' WHERE aluno_id=?", (exact, exact))
                        assert assign(exact, exact, admin_large)["treino"]["atribuido_em"] == "2001-02-03 04:05:06"
                        assert sql("SELECT id FROM aluno_treino WHERE aluno_id=?", (exact,)) == [(exact,)]

                    original = snapshot()
                    sql("ALTER TABLE aluno_treino RENAME TO aluno_treino_unavailable")
                    try:
                        for method, endpoint, body in administrative:
                            request(method, endpoint, body, 500)
                        request("GET", SELF, expected=500, actor=own)
                    finally:
                        sql("ALTER TABLE aluno_treino_unavailable RENAME TO aluno_treino")
                    assert snapshot() == original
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
    print(f"TH-46 passed: {checked} HTTP checks; incremental 001-012, current assignment, all roles, "
          "student link/workout ownership, idempotence/timestamps, live ordered composition (also through the "
          "TH-43/44/45 APIs only, TH-51), exact int64, "
          "strict HTTP, UNIQUE/FK/RESTRICT, concurrent assignment and isolated SQLite. Development DB unchanged.")


if __name__ == "__main__":
    run()
