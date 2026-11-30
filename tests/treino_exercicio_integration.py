"""TH-45: real HTTP composition, strict contracts and isolated SQLite persistence."""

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
IA, IB, FOREIGN = (2**40 + value for value in (11, 12, 21))
COLUMNS = ("id", "treino_id", "exercicio_id", "series", "repeticoes", "descanso_segundos", "ordem", "criado_em")
FIELDS = set(COLUMNS)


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

        with tempfile.TemporaryDirectory(prefix="th45-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "treino_exercicio.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    rows = db.execute(statement, values).fetchall()
                    db.commit()
                    return rows

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    if migration.name < "011_treino_exercicio.sql":
                        db.executescript(migration.read_text(encoding="utf-8"))
                db.execute("UPDATE perfil SET id=id+?", (2**40,))
                db.execute("INSERT INTO perfil(nome) VALUES('TH45 desconhecido')")
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)", [(1, "A"), (2, "B"), (LARGE, "Grande")])
                for identity, role, tenant in [(100, "Administrador", 1), (101, "Gestor", 1),
                        (102, "Instrutor", 1), (103, "Aluno", 1), (104, "TH45 desconhecido", 1),
                        (105, "Instrutor", 1), (106, "Instrutor", 1),
                        (110, "Administrador", 2), (111, "Gestor", 2), (112, "Instrutor", 2),
                        (120, "Administrador", LARGE)]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,'TH45',?,?)",
                               (identity, tenant, roles[role], f"u{identity}@example.test", encoded))
                db.executemany("INSERT INTO instrutor(id,usuario_id) VALUES(?,?)", [(IA, 102), (IB, 105), (FOREIGN, 112)])
                db.execute("INSERT INTO aluno(usuario_id,instrutor_id) VALUES(103,?)", (IA,))
                db.execute("INSERT INTO plano(academia_id,nome,valor_centavos,duracao_dias) VALUES(1,'Anterior',1000,30)")
                db.execute("INSERT INTO matricula(academia_id,aluno_id,plano_id,nome_plano_contratado,"
                           "valor_contratado_centavos,duracao_contratada_dias,data_inicio,data_fim,cancelado_em) "
                           "VALUES(1,1,1,'Anterior',1000,30,'2026-01-01 00:00:00','2026-01-31 00:00:00','2026-01-15 00:00:00')")
                db.execute("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES(1,1,'Anterior','Peitoral')")
                db.execute("INSERT INTO treino(id,academia_id,nome,responsavel_instrutor_id) VALUES(31,1,'Anterior',?)", (IA,))
                db.commit()
                tables = ("academia", "perfil", "usuario", "aluno", "instrutor", "plano", "matricula", "exercicio", "treino")
                previous = {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                db.executescript((ROOT / "migrations/011_treino_exercicio.sql").read_text(encoding="utf-8"))
                assert previous == {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                assert db.execute("SELECT * FROM treino_exercicio").fetchall() == []
                assert db.execute("PRAGMA foreign_key_check").fetchall() == []
                db.execute("INSERT INTO sqlite_sequence(name,seq) VALUES('treino_exercicio',?)", (2**40,))
                db.commit()
            assert [row[1] for row in sql("PRAGMA table_info(treino_exercicio)")] == list(COLUMNS)
            assert {row[2:7] for row in sql("PRAGMA foreign_key_list(treino_exercicio)")} == {
                ("treino", "treino_id", "id", "RESTRICT", "RESTRICT"),
                ("exercicio", "exercicio_id", "id", "RESTRICT", "RESTRICT")}

            serial = 0

            def exercise(tenant=1, active=True):
                nonlocal serial
                serial += 1
                return sql("INSERT INTO exercicio(academia_id,nome,grupo_muscular,ativo) VALUES(?,?,'Peitoral',?) RETURNING id",
                           (tenant, f"TH45 exercise {serial}", int(active)))[0][0]

            def training(tenant=1, owner=None):
                nonlocal serial
                serial += 1
                return sql("INSERT INTO treino(academia_id,nome,responsavel_instrutor_id) VALUES(?,?,?) RETURNING id",
                           (tenant, f"TH45 training {serial}", owner))[0][0]

            def snapshot():
                try:
                    return sql("SELECT * FROM treino_exercicio ORDER BY id")
                except sqlite3.OperationalError:
                    # The controlled missing-table test is the only unavailable snapshot.
                    return None

            # Constraints must reject invalid writes independently of the HTTP and Service layers.
            constraint_training = training()
            constraint_exercise = exercise()
            sql("INSERT INTO treino_exercicio(treino_id,exercicio_id,series,repeticoes,ordem) VALUES(?,?,3,12,1)",
                (constraint_training, constraint_exercise))
            with closing(sqlite3.connect(database)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                original = db.execute("SELECT * FROM treino_exercicio ORDER BY id").fetchall()
                invalid = [
                    ("INSERT INTO treino_exercicio(treino_id,exercicio_id,series,repeticoes,ordem) VALUES(999999,?,3,12,1)", (constraint_exercise,)),
                    ("INSERT INTO treino_exercicio(treino_id,exercicio_id,series,repeticoes,ordem) VALUES(?,999999,3,12,2)", (constraint_training,)),
                    ("DELETE FROM treino WHERE id=?", (constraint_training,)),
                    ("UPDATE treino SET id=999999 WHERE id=?", (constraint_training,)),
                    ("DELETE FROM exercicio WHERE id=?", (constraint_exercise,)),
                    ("UPDATE exercicio SET id=999999 WHERE id=?", (constraint_exercise,)),
                ]
                for column in ("series", "repeticoes", "ordem"):
                    for value in (0, -1, None):
                        invalid.append((f"UPDATE treino_exercicio SET {column}=?", (value,)))
                invalid += [("UPDATE treino_exercicio SET descanso_segundos=-1", ()),
                            ("UPDATE treino_exercicio SET treino_id=NULL", ()),
                            ("UPDATE treino_exercicio SET exercicio_id=NULL", ()),
                            ("UPDATE treino_exercicio SET criado_em=NULL", ())]
                for statement, values in invalid:
                    try:
                        db.execute(statement, values)
                    except sqlite3.IntegrityError:
                        db.rollback()
                    else:
                        raise AssertionError("Invalid direct persistence accepted: " + statement)
                    assert db.execute("SELECT * FROM treino_exercicio ORDER BY id").fetchall() == original
                # Isolate each type CHECK on one valid row, without another UNIQUE/FK failure.
                for column in ("series", "repeticoes", "descanso_segundos", "ordem"):
                    for value in (1.5, "invalid"):
                        try:
                            db.execute(f"UPDATE treino_exercicio SET {column}=? WHERE id=?", (value, original[0][0]))
                        except sqlite3.IntegrityError as error:
                            assert error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_CHECK, (column, value, error)
                            db.rollback()
                        else:
                            raise AssertionError(f"Type CHECK accepted {column}={value!r}")
                        assert db.execute("SELECT * FROM treino_exercicio ORDER BY id").fetchall() == original
                for rest in (None, 0, 90):
                    db.execute("UPDATE treino_exercicio SET descanso_segundos=?", (rest,))
                    assert db.execute("SELECT descanso_segundos FROM treino_exercicio").fetchall() == [(rest,)]
                db.commit()
            sql("DELETE FROM treino_exercicio WHERE treino_id=?", (constraint_training,))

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

            def collection(t):
                return f"/api/treinos/{t}/exercicios"

            def endpoint(t, item):
                return collection(t) + f"/{item}"

            def data(ex, order=1, **changes):
                return {"exercicio_id": ex, "series": 3, "repeticoes": 12, "ordem": order} | changes

            def request(method, path, body=None, expected=200, client=None, content_type="application/json"):
                nonlocal checked
                original = snapshot() if expected >= 400 else None
                raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode() if body is not None else None
                headers = {} if content_type is None else {"Content-Type": content_type}
                req = urllib.request.Request(base + path, method=method, data=raw, headers=headers)
                try:
                    response = (client or admin).open(req, timeout=20)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, path, response.code, expected, content)
                    safe(content, response.code >= 400)
                    if path.startswith("/api/treinos"):
                        assert response.headers.get("Cache-Control") == "no-store"
                    if expected == 204:
                        assert content == b"", "DELETE 204 must have no representation"
                        checked += 1
                        return None
                    assert "application/json" in response.headers.get("Content-Type", "")
                    payload = json.loads(content)
                    safe(json.dumps(payload, ensure_ascii=False).encode(), response.code >= 400)
                    if response.code >= 400:
                        assert set(payload) in ({"erro"}, {"message"})
                        if original is not None:
                            assert snapshot() == original, "Rejected request changed composition"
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
                for key in ("id", "treino_id", "exercicio_id", "series", "repeticoes", "ordem"):
                    assert type(value[key]) is int and 0 < value[key] <= MAXIMUM
                assert value["descanso_segundos"] is None or (
                    type(value["descanso_segundos"]) is int and 0 <= value["descanso_segundos"] <= MAXIMUM)
                assert isinstance(value["criado_em"], str) and len(value["criado_em"]) == 19
                assert sql("SELECT " + ",".join(COLUMNS) + " FROM treino_exercicio WHERE id=?", (value["id"],)) == [
                    tuple(value[key] for key in COLUMNS)]

            def create(t, body, client=None, content_type="application/json"):
                value = request("POST", collection(t), body, 201, client, content_type)
                persisted(value)
                assert value["treino_id"] == t
                assert all(value[key] == body[key] for key in ("exercicio_id", "series", "repeticoes", "ordem"))
                assert value["descanso_segundos"] == body.get("descanso_segundos")
                assert value in request("GET", collection(t), client=client)
                return value

            def update(t, item, body, client=None, content_type="application/json"):
                original = sql("SELECT id,treino_id,criado_em FROM treino_exercicio WHERE id=?", (item,))
                value = request("PUT", endpoint(t, item), body, 200, client, content_type)
                persisted(value)
                assert all(value[key] == body[key] for key in ("exercicio_id", "series", "repeticoes", "ordem"))
                assert value["descanso_segundos"] == body.get("descanso_segundos")
                assert sql("SELECT id,treino_id,criado_em FROM treino_exercicio WHERE id=?", (item,)) == original
                assert value in request("GET", collection(t), client=client)
                return value

            def remove(t, item, client=None):
                parents = {table: sql(f"SELECT * FROM {table} ORDER BY id") for table in ("treino", "exercicio")}
                others = [row for row in snapshot() if row[0] != item]
                request("DELETE", endpoint(t, item), expected=204, client=client, content_type=None)
                assert snapshot() == others, "DELETE must remove only the addressed association without renumbering"
                assert parents == {table: sql(f"SELECT * FROM {table} ORDER BY id") for table in parents}
                assert item not in [value["id"] for value in request("GET", collection(t), client=client)]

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
                                raise RuntimeError("Isolated TH-45 server failed to start")
                            time.sleep(0.1)
                    else:
                        raise RuntimeError("Isolated TH-45 server startup timed out")

                    admin, gestor, instructor, instructor_two = (login(identity) for identity in (100, 101, 102, 105))
                    admin_b, gestor_b, instructor_b = (login(identity, 2) for identity in (110, 111, 112))
                    admin_large = login(120, LARGE)
                    own, other, unassigned = training(owner=IA), training(owner=IB), training()
                    external = training(2, FOREIGN)
                    x, y, external_exercise = exercise(), exercise(), exercise(2)
                    first = create(own, data(x, descanso_segundos=90))
                    path = endpoint(own, first["id"])

                    # Every allowed role has positive controls for every route, including GESTOR.
                    for client, owner in ((admin, IA), (gestor, IB), (instructor, IA), (instructor_two, IB)):
                        t = training(owner=owner)
                        ex = exercise()
                        assert request("GET", collection(t), client=client, content_type=None) == []
                        value = create(t, data(ex, descanso_segundos=90), client)
                        sql("UPDATE treino_exercicio SET criado_em='2001-02-03 04:05:06' WHERE id=?", (value["id"],))
                        edited = update(t, value["id"], data(ex, 5, series=7, repeticoes=17), client)
                        assert edited["criado_em"] == "2001-02-03 04:05:06" and edited["descanso_segundos"] is None
                        update(t, value["id"], data(ex, 5, descanso_segundos=None), client)
                        update(t, value["id"], data(ex, 5, descanso_segundos=0), client)
                        sql("UPDATE treino SET ativo=0 WHERE id=?", (t,))
                        assert request("GET", collection(t), client=client)
                        update(t, value["id"], data(ex, 5, descanso_segundos=1), client)
                        added = create(t, data(exercise(), 9), client)
                        remove(t, added["id"], client)
                        remove(t, value["id"], client)

                    other_item = create(other, data(y))
                    unassigned_item = create(unassigned, data(exercise()))
                    for client in (instructor, instructor_two):
                        for t in (own, other, unassigned):
                            assert request("GET", collection(t), client=client)
                    for client, targets in ((instructor, (other, unassigned)), (instructor_two, (own, unassigned))):
                        for t in targets:
                            value = request("GET", collection(t), client=client)[0]
                            request("POST", collection(t), data(exercise(), 20), 404, client)
                            request("PUT", endpoint(t, value["id"]), data(value["exercicio_id"], 20), 404, client)
                            request("DELETE", endpoint(t, value["id"]), expected=404, client=client)
                    for client in (admin, gestor):
                        for t in (other, unassigned):
                            value = create(t, data(exercise(), 30), client)
                            update(t, value["id"], data(value["exercicio_id"], 31), client)
                            remove(t, value["id"], client)

                    # Administrative composition changes retain an inactive historical responsible instructor.
                    for client in (admin, gestor):
                        t = training(owner=IA)
                        value = create(t, data(exercise(), descanso_segundos=90), client)
                        sql("UPDATE usuario SET ativo=0 WHERE id=102")
                        try:
                            assert sql("SELECT t.responsavel_instrutor_id,u.ativo FROM treino t "
                                       "JOIN instrutor i ON i.id=t.responsavel_instrutor_id "
                                       "JOIN usuario u ON u.id=i.usuario_id WHERE t.id=?", (t,)) == [(IA, 0)]
                            added = create(t, data(exercise(), 3), client)
                            update(t, value["id"], data(value["exercicio_id"], 5,
                                   series=7, repeticoes=19, descanso_segundos=0), client)
                            remove(t, value["id"], client)
                            remove(t, added["id"], client)
                            assert sql("SELECT responsavel_instrutor_id FROM treino WHERE id=?", (t,)) == [(IA,)]
                        finally:
                            sql("UPDATE usuario SET ativo=1 WHERE id=102")

                    # Historical inactivation never deletes an association or requires reassignment.
                    historical_training, historical_exercise = training(owner=IA), exercise()
                    historical = create(historical_training, data(historical_exercise))
                    request("PUT", f"/api/exercicios/{historical_exercise}/status", {"ativo": False})
                    assert historical in request("GET", collection(historical_training), client=instructor)
                    update(historical_training, historical["id"], data(historical_exercise, 7, series=9,
                           repeticoes=20, descanso_segundos=0), instructor)
                    new_exercise = exercise()
                    swapped = update(historical_training, historical["id"], data(new_exercise, 7), instructor)
                    assert swapped["id"] == historical["id"]
                    request("PUT", endpoint(historical_training, historical["id"]), data(historical_exercise, 7), 400, instructor)
                    request("POST", collection(historical_training), data(historical_exercise, 8), 400, instructor)
                    retained = create(historical_training, data(exercise(), 9), instructor)
                    sql("UPDATE exercicio SET ativo=0 WHERE id=?", (retained["exercicio_id"],))
                    remove(historical_training, retained["id"], instructor)
                    request("POST", collection(historical_training), data(retained["exercicio_id"], 9), 400, instructor)
                    for missing in (999999999, external_exercise):
                        request("POST", collection(own), data(missing, 22), 404)
                        request("PUT", path, data(missing, 22), 404)

                    # Identity and numeric fields stay independent of catalog text.
                    before_rename = sql("SELECT * FROM treino_exercicio WHERE id=?", (first["id"],))
                    request("PUT", f"/api/exercicios/{x}", {"nome": "TH45 renamed", "grupo_muscular": "Costas"})
                    assert sql("SELECT * FROM treino_exercicio WHERE id=?", (first["id"],)) == before_rename

                    # Distinguish wrong parent/item and tenant from a valid empty collection.
                    external_item = create(external, data(external_exercise), admin_b)
                    for client, local, foreign, foreign_item, foreign_ex in (
                            (admin, own, external, external_item, external_exercise),
                            (admin_b, external, own, first, x)):
                        assert request("GET", collection(training(1 if client is admin else 2)), client=client) == []
                        absent = request("GET", collection(999999999), expected=404, client=client)
                        assert request("GET", collection(foreign), expected=404, client=client) == absent
                        request("POST", collection(foreign), data(foreign_ex, 50), 404, client)
                        request("PUT", endpoint(foreign, foreign_item["id"]), data(foreign_ex), 404, client)
                        request("DELETE", endpoint(foreign, foreign_item["id"]), expected=404, client=client)
                        request("POST", collection(local), data(foreign_ex, 50), 404, client)
                        local_item = first if client is admin else external_item
                        request("PUT", endpoint(local, local_item["id"]), data(foreign_ex, 50), 404, client)
                        request("PUT", endpoint(local, foreign_item["id"]), data(local_item["exercicio_id"], 50), 404, client)
                        request("DELETE", endpoint(local, foreign_item["id"]), expected=404, client=client)
                    for item in (other_item["id"], unassigned_item["id"], 999999999):
                        request("PUT", endpoint(own, item), data(x), 404)
                        request("DELETE", endpoint(own, item), expected=404)
                    request("POST", collection(999999999), data(x), 404)
                    request("PUT", endpoint(999999999, first["id"]), data(x), 404)
                    request("DELETE", endpoint(999999999, first["id"]), expected=404)

                    # Ordering differs from insertion order. DELETE must preserve gaps and every other row.
                    ordered = training()
                    values = [create(ordered, data(exercise(), order)) for order in (10, 2, 5)]
                    assert [v["ordem"] for v in request("GET", collection(ordered))] == [2, 5, 10]
                    request("POST", collection(ordered), data(values[0]["exercicio_id"], 11), 409)
                    request("POST", collection(ordered), data(exercise(), 2), 409)
                    request("PUT", endpoint(ordered, values[0]["id"]), data(values[1]["exercicio_id"], 10), 409)
                    request("PUT", endpoint(ordered, values[0]["id"]), data(values[0]["exercicio_id"], 2), 409)
                    another = training()
                    repeated = create(another, data(values[0]["exercicio_id"], 10))
                    assert repeated["treino_id"] != ordered
                    gaps = training()
                    gap_items = [create(gaps, data(exercise(), order)) for order in (1, 2, 3)]
                    remove(gaps, gap_items[1]["id"])
                    assert [v["ordem"] for v in request("GET", collection(gaps))] == [1, 3]
                    request("DELETE", endpoint(gaps, gap_items[1]["id"]), expected=404)

                    routes = [("GET", collection(own), None), ("POST", collection(own), data(exercise(), 70)),
                              ("PUT", path, data(x)), ("DELETE", path, None)]
                    forged = urllib.request.build_opener()
                    forged.addheaders = [("Cookie", "JSESSIONID=TH45-invalid")]
                    for client, code in ((anonymous, 401), (forged, 401), (login(103), 403), (login(104), 403)):
                        for method, route, body in routes:
                            request(method, route, body, code, client)
                            request(method, route + "?unexpected=1", b"{", code, client)
                    missing_specialization = login(106)
                    for method, route, body in routes:
                        request(method, route, body, 403, missing_specialization)

                    valid = data(x, descanso_segundos=90)
                    invalid_documents = [None, b"", b"{", b"null", [], "text", 1, True, {},
                        b'{"exercicio_id":1,}', b'{/*comment*/"exercicio_id":1}', b'{} {}']
                    protected = ("id", "treino_id", "treinoId", "academia_id", "academiaId", "ativo", "criado_em",
                                 "nome", "descricao", "grupo_muscular", "carga", "unknown")
                    for method, route in (("POST", collection(own)), ("PUT", path)):
                        for body in invalid_documents:
                            request(method, route, body, 400)
                        for key in protected:
                            request(method, route, valid | {key: 1}, 400)
                        for key in ("exercicio_id", "series", "repeticoes", "ordem"):
                            request(method, route, {k: v for k, v in valid.items() if k != key}, 400)
                            for value in (None, 0, -1, 1.0, "1", True, False, [], {}, MAXIMUM + 1, 2**64):
                                request(method, route, valid | {key: value}, 400)
                        for value in (-1, 1.0, "0", "", True, False, [], {}, MAXIMUM + 1, 2**64):
                            request(method, route, valid | {"descanso_segundos": value}, 400)
                        for key in valid:
                            duplicate = json.dumps(valid)[:-1] + f',"{key}":1}}'
                            escaped = key.replace("e", "\\u0065", 1)
                            equivalent = json.dumps(valid)[:-1] + f',"{escaped}":1}}'
                            scientific = json.dumps(valid).replace(f'"{key}": {valid[key]}', f'"{key}": 1e2')
                            request(method, route, duplicate.encode(), 400)
                            request(method, route, equivalent.encode(), 400)
                            request(method, route, scientific.encode(), 400)
                        for raw in (json.dumps(valid)[:-1] + ",}", "/*comment*/" + json.dumps(valid), json.dumps(valid) + " {}"):
                            request(method, route, raw.encode(), 400)
                        for content_type in (None, "text/plain", "application/jsonp", "application/x-www-form-urlencoded"):
                            request(method, route, valid, 400, content_type=content_type)
                    charset = create(training(), data(exercise(), descanso_segundos=0), content_type="application/json; charset=utf-8")
                    update(charset["treino_id"], charset["id"], data(charset["exercicio_id"]),
                           content_type="application/json; charset=utf-8")
                    for method, route, body in routes:
                        for query in ("?academia_id=1", "?academiaId=2", "?acad%65mia_id=2", "?x", "?ordem=1&ordem=2"):
                            request(method, route + query, body, 400)
                    for method, route in (("GET", collection(own)), ("DELETE", path)):
                        for body in ({}, b" ", b"{}", b"{"):
                            request(method, route, body, 400, content_type=None)

                    invalid_paths = ("0", "-1", "+1", "1.0", "1e2", "%201", "1%20", "1x", "text", str(MAXIMUM + 1))
                    for invalid_id in invalid_paths:
                        request("GET", collection(invalid_id), expected=400)
                        request("POST", collection(invalid_id), valid, 400)
                        request("PUT", endpoint(invalid_id, first["id"]), valid, 400)
                        request("DELETE", endpoint(invalid_id, first["id"]), expected=400)
                        request("PUT", endpoint(own, invalid_id), valid, 400)
                        request("DELETE", endpoint(own, invalid_id), expected=400)

                    # Session validity is rechecked on all four routes after login.
                    for table, identity, denied in (("academia", 1, 401), ("usuario", 100, 401),
                                                    ("perfil", roles["Administrador"], 403)):
                        revoked = login(100)
                        sql(f"UPDATE {table} SET ativo=0 WHERE id=?", (identity,))
                        try:
                            for method, route, body in routes:
                                request(method, route, body, denied, revoked)
                        finally:
                            sql(f"UPDATE {table} SET ativo=1 WHERE id=?", (identity,))
                        request("GET", collection(own), expected=200 if denied == 403 else 401, client=revoked)
                    admin = login(100)
                    changed_profile = login(100)
                    sql("UPDATE usuario SET perfil_id=? WHERE id=100", (roles["Aluno"],))
                    try:
                        request("GET", collection(own), expected=401, client=changed_profile)
                    finally:
                        sql("UPDATE usuario SET perfil_id=? WHERE id=100", (roles["Administrador"],))

                    # Independent sessions race through the real server and actual UNIQUE constraints.
                    for same_exercise in (True, False):
                        race_training = training()
                        race_exercises = [exercise(), exercise()]
                        if same_exercise:
                            race_exercises[1] = race_exercises[0]
                        clients = [login(100), login(101)]
                        barrier = threading.Barrier(2)

                        def concurrent_create(index):
                            barrier.wait(timeout=10)
                            body = data(race_exercises[index], index + 1 if same_exercise else 1)
                            req = urllib.request.Request(base + collection(race_training), method="POST",
                                data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
                            try:
                                response = clients[index].open(req, timeout=20)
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
                        assert sql("SELECT COUNT(*) FROM treino_exercicio WHERE treino_id=?", (race_training,)) == [(1,)]

                    # An unexpected CHECK error must remain 500 rather than masquerading as conflict.
                    trigger_exercise = exercise()
                    sql("CREATE TRIGGER unexpected_check AFTER INSERT ON treino_exercicio "
                        "WHEN NEW.exercicio_id=" + str(trigger_exercise) + " BEGIN UPDATE treino_exercicio SET series=0 WHERE id=NEW.id; END")
                    request("POST", collection(own), data(trigger_exercise, 100), 500)
                    sql("DROP TRIGGER unexpected_check")

                    # Positive max-int64 quantities cannot pass through int32, float, or arbitrary caps.
                    giant_training, giant_exercise = training(LARGE), exercise(LARGE)
                    giant = create(giant_training, data(giant_exercise, MAXIMUM, series=MAXIMUM,
                                   repeticoes=MAXIMUM, descanso_segundos=MAXIMUM), admin_large)
                    update(giant_training, giant["id"], data(giant_exercise, LARGE, series=LARGE,
                           repeticoes=LARGE, descanso_segundos=LARGE), admin_large)
                    remove(giant_training, giant["id"], admin_large)

                    # All normal creations finish before advancing primary keys to INT64_MAX.
                    for exact in (LARGE, MAXIMUM):
                        large_training = exact
                        large_exercise = exact
                        sql("INSERT INTO treino(id,academia_id,nome) VALUES(?,?,?)", (large_training, LARGE, f"Large {exact}"))
                        sql("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES(?,?,?,'Peitoral')",
                            (large_exercise, LARGE, f"Large {exact}"))
                        assert request("GET", collection(large_training), client=admin_large) == []
                        value = create(large_training, data(large_exercise), admin_large)
                        sql("UPDATE treino_exercicio SET id=?,criado_em='2001-02-03 04:05:06' WHERE id=?", (exact, value["id"]))
                        assert request("GET", collection(large_training), client=admin_large)[0]["id"] == exact
                        update(large_training, exact, data(large_exercise, MAXIMUM), admin_large)
                        remove(large_training, exact, admin_large)
                        request("DELETE", endpoint(large_training, exact), expected=404, client=admin_large)
                    original = snapshot()
                    sql("ALTER TABLE treino_exercicio RENAME TO treino_exercicio_unavailable")
                    try:
                        for method, route, body in routes:
                            request(method, route, body, 500)
                    finally:
                        sql("ALTER TABLE treino_exercicio_unavailable RENAME TO treino_exercicio")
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
    print(f"TH-45 passed: {checked} HTTP checks; incremental 001-011, exact int64, all roles, "
          "tenant/ownership, historical inactive exercise, strict JSON/HTTP, concurrent UNIQUE, "
          "FK/RESTRICT/CHECK/defaults, stable timestamps, gaps, physical association DELETE and safe errors. Development DB unchanged.")


if __name__ == "__main__":
    run()
