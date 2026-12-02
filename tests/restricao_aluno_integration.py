"""TH-47: real HTTP student restrictions, privacy and isolated SQLite contracts."""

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
SECRET = "TH47-descricao-sigilosa"
LARGE = 2**53 + 1
MAXIMUM = 2**63 - 1
OLD = "2001-02-03 04:05:06"
FIELDS = {"id", "aluno_id", "categoria", "grupo_muscular", "descricao", "ativo", "criado_em", "atualizado_em"}
REDUCED = {"id", "categoria", "grupo_muscular"}
CATEGORIES = ["lesao", "condicao", "limitacao", "outra"]
GROUPS = ["Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços", "Abdômen",
          "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"]
# Reference for TH-53: same group, active restriction and equal tenants. EXISTS never repeats an exercise.
INCOMPATIBLE = ("SELECT x.nome FROM exercicio x WHERE x.academia_id=? AND EXISTS (SELECT 1 FROM restricao_aluno r "
                "JOIN aluno al ON al.id=r.aluno_id JOIN usuario u ON u.id=al.usuario_id WHERE r.aluno_id=? "
                "AND r.ativo=1 AND r.grupo_muscular=x.grupo_muscular AND u.academia_id=x.academia_id) ORDER BY x.id")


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
                assert SECRET.encode() not in content, "Description exposed"
                assert not any(token in content.lower() for token in
                    (b"select ", b"insert ", b"update ", b"sqlite", b"constraint", b"schema", b"traceback", b".db", b"c:\\")), "Internal detail exposed"

        with tempfile.TemporaryDirectory(prefix="th47-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "restricao_aluno.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    result = db.execute(statement, values).fetchall()
                    db.commit()
                    return result

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    if migration.name < "013_restricao_aluno.sql":
                        db.executescript(migration.read_text(encoding="utf-8"))
                db.execute("UPDATE perfil SET id=id+?", (2**40,))
                db.execute("INSERT INTO perfil(nome) VALUES('TH47 desconhecido')")
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)", [(1, "A"), (2, "B"), (LARGE, "Grande")])
                for identity, role, academy in [(100, "Administrador", 1), (101, "Gestor", 1),
                        (102, "Instrutor", 1), (105, "Instrutor", 1), (107, "Instrutor", 1),
                        (103, "Aluno", 1), (104, "Aluno", 1), (108, "Aluno", 1), (109, "Aluno", 1),
                        (106, "TH47 desconhecido", 1), (110, "Administrador", 2), (111, "Gestor", 2),
                        (112, "Instrutor", 2), (113, "Aluno", 2), (LARGE, "Administrador", LARGE),
                        (LARGE + 1, "Aluno", LARGE), (MAXIMUM, "Aluno", LARGE), (LARGE + 2, "Instrutor", LARGE)]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,'TH47',?,?)",
                               (identity, academy, roles[role], f"u{identity}@example.test", encoded))
                db.executemany("INSERT INTO instrutor(id,usuario_id) VALUES(?,?)",
                               [(501, 102), (502, 105), (601, 112), (MAXIMUM, LARGE + 2)])
                db.executemany("INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(?,?,?)",
                               [(503, 103, 501), (504, 104, 502), (508, 108, 501), (509, 109, None), (703, 113, 601),
                                (LARGE, LARGE + 1, MAXIMUM), (MAXIMUM, MAXIMUM, MAXIMUM)])
                db.execute("INSERT INTO plano(academia_id,nome,valor_centavos,duracao_dias) VALUES(1,'Anterior',1000,30)")
                db.execute("INSERT INTO matricula(academia_id,aluno_id,plano_id,nome_plano_contratado,"
                           "valor_contratado_centavos,duracao_contratada_dias,data_inicio,data_fim,cancelado_em) "
                           "VALUES(1,503,1,'Anterior',1000,30,'2026-01-01 00:00:00','2026-01-31 00:00:00','2026-01-15 00:00:00')")
                db.execute("INSERT INTO treino(id,academia_id,nome) VALUES(31,1,'Anterior')")
                db.executemany("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES(?,?,?,?)",
                               [(71, 1, "Supino", "Peitoral"), (72, 1, "Crucifixo", "Peitoral"),
                                (73, 1, "Remada", "Costas"), (81, 2, "Supino B", "Peitoral")])
                db.execute("INSERT INTO treino_exercicio(treino_id,exercicio_id,series,repeticoes,ordem) VALUES(31,71,3,12,1)")
                db.execute("INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(503,31)")
                db.commit()
                tables = [row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
                previous = {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                assert len(tables) == 11 and all(previous.values()), "Every earlier table must have a record"
                db.executescript((ROOT / "migrations/013_restricao_aluno.sql").read_text(encoding="utf-8"))
                assert previous == {table: db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall() for table in tables}
                assert db.execute("SELECT * FROM restricao_aluno").fetchall() == []
                assert db.execute("PRAGMA foreign_key_check").fetchall() == []

            assert {row[2:7] for row in sql("PRAGMA foreign_key_list(restricao_aluno)")} == {
                ("aluno", "aluno_id", "id", "RESTRICT", "RESTRICT"),
                ("usuario", "criado_por_usuario_id", "id", "RESTRICT", "RESTRICT"),
                ("usuario", "atualizado_por_usuario_id", "id", "RESTRICT", "RESTRICT")}
            assert any("COVERING INDEX idx_restricao_aluno_filtro (aluno_id=? AND ativo=? AND grupo_muscular=?)" in row[3]
                       for row in sql("EXPLAIN QUERY PLAN " + INCOMPATIBLE, (1, 503))), "TH-53 reference must use the index"

            # Direct SQL isolates constraints that the API never lets a client reach.
            columns = ("aluno_id", "categoria", "grupo_muscular", "descricao", "ativo",
                       "criado_por_usuario_id", "atualizado_por_usuario_id", "criado_em", "atualizado_em")
            valid = dict(zip(columns, (509, "lesao", "Costas", None, 1, 108, 109, OLD, OLD)))
            insert = f"INSERT INTO restricao_aluno({','.join(columns)}) VALUES({','.join('?' * len(columns))})"
            invalid_rows = [{name: None} for name in columns if name != "descricao"] + [
                {"aluno_id": 999999}, {"criado_por_usuario_id": 999999}, {"atualizado_por_usuario_id": 999999},
                {"categoria": "Lesao"}, {"grupo_muscular": "costas"}, {"ativo": 2}] + [
                {"descricao": text} for text in ("", " \t\n\v\f\r", "x" * 1001, "é" * 1001, "\0a", "a\0b", "a\0", b"blob")]
            for change in invalid_rows:
                try:
                    sql(insert, tuple({**valid, **change}[name] for name in columns))
                except sqlite3.IntegrityError:
                    pass
                else:
                    raise AssertionError(f"Invalid direct restriction accepted: {change}")
            for text in (None, "x", "é" * 1000, "\U0001F600" * 1000):
                sql(insert, tuple({**valid, "descricao": text}[name] for name in columns))
            for statement in ("DELETE FROM aluno WHERE id=509", "UPDATE aluno SET id=999 WHERE id=509",
                              "DELETE FROM usuario WHERE id=108", "UPDATE usuario SET id=999 WHERE id=108",
                              "DELETE FROM usuario WHERE id=109", "UPDATE usuario SET id=999 WHERE id=109"):
                try:
                    sql(statement)
                except sqlite3.IntegrityError:
                    pass
                else:
                    raise AssertionError("RESTRICT not enforced: " + statement)
            # The creator and the last editor are protected independently of other references.
            sql("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(900,1,?,'x','u900@example.test','x')",
                (roles["Gestor"],))
            for column in ("criado_por_usuario_id", "atualizado_por_usuario_id"):
                sql("DELETE FROM restricao_aluno")
                sql(insert, tuple({**valid, column: 900}[name] for name in columns))
                for statement in ("DELETE FROM usuario WHERE id=900", "UPDATE usuario SET id=901 WHERE id=900"):
                    try:
                        sql(statement)
                    except sqlite3.IntegrityError:
                        pass
                    else:
                        raise AssertionError(f"{column} is not RESTRICT")
            sql("DELETE FROM restricao_aluno")
            sql("DELETE FROM usuario WHERE id=900")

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

            def path(aluno, identity=None, status=False):
                return f"/api/alunos/{aluno}/restricoes" + (f"/{identity}" if identity is not None else "") + (
                    "/status" if status else "")

            def snapshot():
                try:
                    return sql("SELECT * FROM restricao_aluno ORDER BY id")
                except sqlite3.OperationalError:
                    # Only the controlled missing-table error fixture lacks this snapshot.
                    return None

            def send(method, endpoint, body=None, actor=None, content_type="application/json"):
                raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode() if body is not None else None
                req = urllib.request.Request(base + endpoint, method=method, data=raw,
                    headers={} if content_type is None else {"Content-Type": content_type})
                try:
                    response = (actor or admin).open(req, timeout=20)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    return response.code, response.headers, response.read()

            def request(method, endpoint, body=None, expected=200, actor=None, content_type="application/json"):
                nonlocal checked
                original = snapshot() if expected >= 400 or method == "GET" else None
                code, headers, content = send(method, endpoint, body, actor, content_type)
                assert code == expected, (method, endpoint, code, expected, content[:300])
                safe(content, code >= 400)
                assert "application/json" in headers.get("Content-Type", "")
                if "/restricoes" in endpoint:
                    assert headers.get("Cache-Control") == "no-store"
                value = json.loads(content)
                if expected >= 400:
                    assert set(value) in ({"erro"}, {"message"})
                if original is not None:
                    assert snapshot() == original, "Read/rejected request changed restrictions"
                checked += 1
                return value

            def login(identity, academy=1):
                actor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                value = request("POST", "/api/auth/login", {"academia_id": academy,
                    "email": f"u{identity}@example.test", "senha": PASSWORD}, actor=actor)
                assert value["userId"] == identity and value["academiaId"] == academy
                return actor

            def data(category="lesao", group="Ombros", **extra):
                return {"categoria": category, "grupo_muscular": group, **extra}

            def persisted(aluno):
                return [dict(zip(("id", "aluno_id", "categoria", "grupo_muscular", "descricao", "ativo", "criado_em",
                                  "atualizado_em"), (*row[:5], bool(row[5]), *row[6:])))
                        for row in sql("SELECT id,aluno_id,categoria,grupo_muscular,descricao,ativo,criado_em,atualizado_em "
                                       "FROM restricao_aluno WHERE aluno_id=? ORDER BY id", (aluno,))]

            def check(value, aluno):
                assert set(value) == FIELDS and type(value["id"]) is int and type(value["ativo"]) is bool
                assert value in persisted(aluno), (value, persisted(aluno))
                return value

            def create(aluno, body, actor=None):
                value = check(request("POST", path(aluno), body, 201, actor), aluno)
                assert value["aluno_id"] == aluno and value["ativo"] is True
                assert {key: value[key] for key in ("categoria", "grupo_muscular", "descricao")} == {"descricao": None, **body}
                return value

            def edit(aluno, identity, body, actor=None):
                value = check(request("PUT", path(aluno, identity), body, actor=actor), aluno)
                assert value["id"] == identity
                assert {key: value[key] for key in ("categoria", "grupo_muscular", "descricao")} == {"descricao": None, **body}
                return value

            def toggle(aluno, identity, active, actor=None):
                value = check(request("PUT", path(aluno, identity, True), {"ativo": active}, actor=actor), aluno)
                assert value["id"] == identity and value["ativo"] is active
                return value

            def complete(aluno, actor=None):
                value = request("GET", path(aluno), actor=actor, content_type=None)
                assert value == persisted(aluno)
                return value

            def reduced(aluno, actor):
                value = request("GET", path(aluno), actor=actor, content_type=None)
                assert all(set(item) == REDUCED for item in value), "Instructor received extra fields"
                assert value == [{key: item[key] for key in REDUCED} for item in persisted(aluno) if item["ativo"]]
                assert SECRET not in json.dumps(value, ensure_ascii=False)
                return value

            def audit(identity):
                return sql("SELECT criado_por_usuario_id,atualizado_por_usuario_id,criado_em,atualizado_em "
                           "FROM restricao_aluno WHERE id=?", (identity,))[0]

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
                                raise RuntimeError("Isolated TH-47 server failed to start")
                            time.sleep(.1)
                    else:
                        raise RuntimeError("Isolated TH-47 server startup timed out")

                    admin, gestor, instructor, instructor_two, no_specialization = (login(i) for i in (100, 101, 102, 105, 107))
                    student, unknown = (login(i) for i in (103, 106))
                    admin_b, gestor_b, instructor_b = (login(i, 2) for i in (110, 111, 112))
                    admin_large, instructor_large = login(LARGE, LARGE), login(LARGE + 2, LARGE)

                    # Complete lifecycle through the API for both administrative roles.
                    assert complete(503) == [] and reduced(503, instructor) == []
                    for client, actor_id, other, other_id in ((admin, 100, gestor, 101), (gestor, 101, admin, 100)):
                        value = create(503, data(descricao=SECRET), client)
                        identity = value["id"]
                        assert audit(identity)[:2] == (actor_id, actor_id)
                        sql("UPDATE restricao_aluno SET criado_em=?,atualizado_em=? WHERE id=?", (OLD, OLD, identity))
                        # Repeating the same data or status is not a change.
                        edit(503, identity, data(descricao=SECRET), other)
                        toggle(503, identity, True, other)
                        assert audit(identity) == (actor_id, actor_id, OLD, OLD)
                        edit(503, identity, data("condicao", "Costas", descricao="Novo " + SECRET), other)
                        assert audit(identity)[:3] == (actor_id, other_id, OLD) and audit(identity)[3] != OLD
                        # Complete PUT: omission clears the description, as explicit null does.
                        assert edit(503, identity, data())["descricao"] is None
                        edit(503, identity, data(descricao="  preservado sem trim  "))
                        edit(503, identity, data(descricao=None))
                        edit(503, identity, data(descricao=SECRET))
                        assert identity in [item["id"] for item in reduced(503, instructor)]
                        sql("UPDATE restricao_aluno SET atualizado_em=? WHERE id=?", (OLD, identity))
                        toggle(503, identity, False, client)
                        assert audit(identity)[1] == actor_id and audit(identity)[3] != OLD
                        toggle(503, identity, False, client)
                        assert edit(503, identity, data("outra", "Glúteos"), client)["ativo"] is False
                        assert identity in [item["id"] for item in complete(503, client)]
                        assert identity not in [item["id"] for item in reduced(503, instructor)]
                        toggle(503, identity, True, client)
                        assert identity in [item["id"] for item in reduced(503, instructor)]
                        toggle(503, identity, False, client)
                    assert len(complete(503)) == 2 and reduced(503, instructor) == [], "All inactive is not 404"
                    main = create(503, data(descricao=SECRET))["id"]
                    for category in CATEGORIES:
                        for group in GROUPS if category == "lesao" else ["Costas"]:
                            toggle(508, create(508, data(category, group))["id"], False)
                            edit(503, main, data(category, group))
                    edit(503, main, data(descricao=SECRET))

                    # Instructor access follows the current link, changed here through the API.
                    for aluno in (504, 509, 703, 999999):
                        request("GET", path(aluno), expected=404, actor=instructor)
                    request("GET", path(503), expected=404, actor=instructor_two)
                    request("PUT", "/api/alunos/503/instrutor", {"instrutor_id": 502})
                    request("GET", path(503), expected=404, actor=instructor)
                    assert [item["id"] for item in reduced(503, instructor_two)] == [main]
                    request("PUT", "/api/alunos/503/instrutor", {"instrutor_id": 501})
                    assert [item["id"] for item in reduced(503, instructor)] == [main]
                    request("GET", path(503), expected=403, actor=no_specialization)

                    # Role denial precedes path, query and body validation on every route.
                    reads = [("GET", path(503), None)]
                    writes = [("POST", path(503), data()), ("PUT", path(503, main), data()),
                              ("PUT", path(503, main, True), {"ativo": False})]
                    for client, routes in ((student, reads + writes), (unknown, reads + writes),
                                           (instructor, writes), (instructor_two, writes), (no_specialization, writes)):
                        for method, endpoint, body in routes:
                            request(method, endpoint, body, 403, client)
                            request(method, endpoint.replace("503", "invalid") + "?x=1", b"{", 403, client)
                    forged = urllib.request.build_opener()
                    forged.addheaders = [("Cookie", "JSESSIONID=TH47-invalid")]
                    for client in (anonymous, forged):
                        for method, endpoint, body in reads + writes:
                            request(method, endpoint, body, 401, client)
                            request(method, endpoint.replace("503", "invalid") + "?x=1", b"{", 401, client)

                    # Tenants are isolated in both directions; foreign and missing are indistinguishable.
                    foreign = create(703, data(descricao=SECRET), admin_b)["id"]
                    peer = create(504, data())["id"]
                    assert [item["id"] for item in complete(703, gestor_b)] == [foreign]
                    assert [item["id"] for item in reduced(703, instructor_b)] == [foreign]
                    request("GET", path(503), expected=404, actor=instructor_b)
                    for client, local, local_id, other, other_id in ((admin, 503, main, 703, foreign),
                            (gestor, 503, main, 703, foreign), (admin_b, 703, foreign, 503, main),
                            (gestor_b, 703, foreign, 503, main)):
                        missing = request("GET", path(999999), expected=404, actor=client)
                        assert request("GET", path(other), expected=404, actor=client) == missing
                        assert request("POST", path(other), data(), 404, client) == missing
                        assert request("POST", path(999999), data(), 404, client) == missing
                        for aluno, identity in ((other, other_id), (local, other_id), (other, local_id),
                                                (local, 999999), (999999, local_id)):
                            assert request("PUT", path(aluno, identity), data(), 404, client) == missing
                            assert request("PUT", path(aluno, identity, True), {"ativo": False}, 404, client) == missing
                    for aluno, identity in ((503, peer), (504, main)):
                        request("PUT", path(aluno, identity), data("outra", "Costas"), 404)
                        request("PUT", path(aluno, identity, True), {"ativo": False}, 404)

                    # An ineligible student blocks creation only; reads and corrections remain.
                    for mutation, values, restore, restored in [
                            ("UPDATE usuario SET ativo=0 WHERE id=103", (), "UPDATE usuario SET ativo=1 WHERE id=103", ()),
                            ("UPDATE usuario SET perfil_id=? WHERE id=103", (roles["Gestor"],),
                             "UPDATE usuario SET perfil_id=? WHERE id=103", (roles["Aluno"],)),
                            ("UPDATE perfil SET ativo=0 WHERE id=?", (roles["Aluno"],),
                             "UPDATE perfil SET ativo=1 WHERE id=?", (roles["Aluno"],))]:
                        sql(mutation, values)
                        try:
                            for client in (admin, gestor):
                                request("POST", path(503), data(), 400, client)
                                complete(503, client)
                                edit(503, main, data("outra", "Costas", descricao=SECRET), client)
                                toggle(503, main, False, client)
                                toggle(503, main, True, client)
                            assert [item["id"] for item in reduced(503, instructor)] == [main]
                        finally:
                            sql(restore, restored)
                    edit(503, main, data(descricao=SECRET))

                    # Strict JSON, body, content type, query and path contracts.
                    documents = [None, b"", b"{", b"null", [], "text", 1, True, {}, b"[" * 5000 + b"]" * 5000]
                    raw_data = json.dumps(data()).encode()
                    invalid_data = documents + [raw_data + b"{}", b"/*x*/" + raw_data, raw_data[:-1] + b",}",
                        b'{"categoria":"lesao","categoria":"outra","grupo_muscular":"Costas"}',
                        b'{"categoria":"lesao","\\u0063ategoria":"outra","grupo_muscular":"Costas"}',
                        {"categoria": "lesao"}, {"grupo_muscular": "Costas"}, {"descricao": "x"}]
                    invalid_data += [data(category=value) for value in (None, 1, True, [], {}, "", "Lesao", " lesao", "lesao\0")]
                    invalid_data += [data(group=value) for value in (None, 1, True, [], {}, "", "costas", "Costas ", ["Costas"], "Costas\0")]
                    invalid_data += [data(descricao=value) for value in (1, True, [], {}, "", " ", " \t\r\n\f\v",
                        "x" * 1001, "é" * 1001, "\U0001F600" * 1001, SECRET + "\0", "\0" + SECRET, " \0x", "a\0b")]
                    invalid_data += [{**data(), key: 1} for key in ("id", "aluno_id", "academia_id", "academiaId", "ativo",
                        "criado_por_usuario_id", "atualizado_por_usuario_id", "criado_em", "atualizado_em", "unknown")]
                    # Stray continuation, overlong, truncated, surrogate and out-of-range UTF-8 sequences.
                    for sequence in (b"\x80", b"\xc0\xaf", b"\xc1\xbf", b"\xc3", b"\xc3a", b"\xe0\x80\x80", b"\xe2\x82",
                                     b"\xed\xa0\x80", b"\xf0\x80\x80\x80", b"\xf0\x9f\x98", b"\xf4\x90\x80\x80", b"\xf5\x80\x80\x80", b"\xff"):
                        invalid_data.append(b'{"categoria":"lesao","grupo_muscular":"Costas","descricao":"a' + sequence + b'"}')
                    for escape in (b"\\ud800", b"\\udc00"):
                        invalid_data.append(b'{"categoria":"lesao","grupo_muscular":"Costas","descricao":"' + escape + b'"}')
                    for body in invalid_data:
                        request("POST", path(503), body, 400)
                        request("PUT", path(503, main), body, 400)
                    for body in documents + [{"ativo": value} for value in (None, 0, 1, "true", [], {})] + [
                            {"ativo": True, "descricao": "x"}, b'{"ativo":true,"ativo":false}',
                            b'{"ativo":true,"\\u0061tivo":false}', b'{"ativo":false}{}']:
                        request("PUT", path(503, main, True), body, 400)
                    for method, endpoint, body in writes:
                        for content_type in (None, "text/plain", "application/jsonfoo", "application/json-patch+json",
                                             "text/plain; x=application/json", "application/x-www-form-urlencoded"):
                            request(method, endpoint, body, 400, content_type=content_type)
                        request(method, endpoint, body, 201 if method == "POST" else 200,
                                content_type="application/json; charset=utf-8")
                    toggle(503, main, True)
                    for method, endpoint, body in reads + writes:
                        for query in ("?x", "?x=1", "?academia_id=2", "?ativo=true", "?aluno_id=504"):
                            request(method, endpoint + query, body, 400)
                    for body in ({}, [], b"null", b" ", b"{"):
                        request("GET", path(503), body, 400, content_type=None)
                        request("GET", path(503), body, 400, instructor, content_type=None)
                    for invalid in ("0", "-1", "+1", "1.0", "1e2", "%201", "1%20", "1x", "text", str(MAXIMUM + 1)):
                        for client in (admin, instructor):
                            request("GET", path(invalid), expected=400, actor=client)
                        request("POST", path(invalid), data(), 400)
                        for aluno, identity in ((invalid, main), (503, invalid)):
                            request("PUT", path(aluno, identity), data(), 400)
                            request("PUT", path(aluno, identity, True), {"ativo": True}, 400)

                    # Removed or absent routes never reach restriction data.
                    original = snapshot()
                    for method, endpoint in (("DELETE", path(503, main)), ("DELETE", path(503)), ("GET", path(503, main)),
                                             ("PATCH", path(503, main)), ("GET", "/api/me/restricoes")):
                        code, _, content = send(method, endpoint, content_type=None)
                        assert code == 404, (method, endpoint, code)
                        safe(content, True)
                        checked += 1
                    assert snapshot() == original

                    # The limit counts Unicode code points, as in SQLite, for creation and update.
                    for text in ("x" * 1000, "é" * 1000, "€" * 1000, "\U0001F600" * 1000, "\U0010FFFF\uD7FF\uE000"):
                        toggle(508, create(508, data(descricao=text))["id"], False)
                        edit(503, main, data(descricao=text))
                    edit(503, main, data(descricao=SECRET))

                    # Sessions are revalidated by the existing infrastructure.
                    for table, identity, denied in (("academia", 1, 401), ("usuario", 100, 401),
                                                    ("perfil", roles["Administrador"], 403)):
                        revoked = login(100)
                        sql(f"UPDATE {table} SET ativo=0 WHERE id=?", (identity,))
                        try:
                            for method, endpoint, body in reads + writes:
                                request(method, endpoint, body, denied, revoked)
                        finally:
                            sql(f"UPDATE {table} SET ativo=1 WHERE id=?", (identity,))
                    admin = login(100)

                    # Identical concurrent creations are separate records; duplicates are allowed.
                    clients = [login(100), login(101)]

                    def together(*operations):
                        barrier = threading.Barrier(len(operations))

                        def start(operation):
                            barrier.wait(timeout=10)
                            return operation()
                        with ThreadPoolExecutor(max_workers=len(operations)) as pool:
                            return list(pool.map(start, operations))

                    created = together(*(lambda client=client: request("POST", path(509), data(), 201, client) for client in clients))
                    assert len({item["id"] for item in created}) == 2 and len(complete(509)) == 2
                    # Data and status change different columns, so neither write undoes the other.
                    for attempt in range(10):
                        toggle(503, main, True)
                        body = data("outra", "Costas", descricao=f"{SECRET} {attempt}")
                        together(lambda: request("PUT", path(503, main), body, actor=clients[0]),
                                 lambda: request("PUT", path(503, main, True), {"ativo": False}, actor=clients[1]))
                        current = next(item for item in complete(503) if item["id"] == main)
                        assert current["ativo"] is False and current["descricao"] == body["descricao"]

                    # The model alone supports TH-53: group, activity, tenant and duplicates.
                    for item in complete(509):
                        toggle(509, item["id"], False)
                    assert sql(INCOMPATIBLE, (1, 509)) == []
                    pair = [create(509, data(group="Peitoral"))["id"] for _ in range(2)]
                    assert sql(INCOMPATIBLE, (1, 509)) == [("Supino",), ("Crucifixo",)]
                    assert sql(INCOMPATIBLE, (2, 509)) == []
                    toggle(509, pair[0], False)
                    assert sql(INCOMPATIBLE, (1, 509)) == [("Supino",), ("Crucifixo",)]
                    edit(509, pair[1], data(group="Costas"))
                    assert sql(INCOMPATIBLE, (1, 509)) == [("Remada",)]
                    toggle(509, pair[1], False)
                    assert sql(INCOMPATIBLE, (1, 509)) == []

                    # An INSERT without a row after a valid pre-read is a conflict, not a missing student.
                    sql("CREATE TRIGGER lost_condition BEFORE INSERT ON restricao_aluno BEGIN SELECT RAISE(IGNORE); END")
                    request("POST", path(503), data(descricao=SECRET), 409)
                    sql("DROP TRIGGER lost_condition")
                    # A failed FK is also an expected conflict; other persistence failures stay 500.
                    sql("CREATE TRIGGER unexpected_abort BEFORE INSERT ON restricao_aluno "
                        "BEGIN SELECT RAISE(ABORT,'controlled failure'); END")
                    request("POST", path(503), data(descricao=SECRET), 500)
                    sql("DROP TRIGGER unexpected_abort")
                    sql("CREATE TRIGGER unexpected_check AFTER UPDATE ON restricao_aluno WHEN NEW.ativo=1 OR NEW.ativo=0 "
                        "BEGIN UPDATE restricao_aluno SET ativo=2 WHERE id=NEW.id; END")
                    request("PUT", path(503, main), data(descricao=SECRET), 500)
                    request("PUT", path(503, main, True), {"ativo": True}, 500)
                    sql("DROP TRIGGER unexpected_check")
                    for event, calls in (("INSERT", [("POST", path(503), data(descricao=SECRET))]),
                                         ("UPDATE", [("PUT", path(503, main), data(descricao=SECRET)),
                                                     ("PUT", path(503, main, True), {"ativo": True})])):
                        sql(f"CREATE TRIGGER lost_fk AFTER {event} ON restricao_aluno WHEN NEW.criado_por_usuario_id<>999999 "
                            "BEGIN UPDATE restricao_aluno SET criado_por_usuario_id=999999 WHERE id=NEW.id; END")
                        for method, endpoint, body in calls:
                            request(method, endpoint, body, 409)
                        sql("DROP TRIGGER lost_fk")
                    with closing(sqlite3.connect(database)) as db:
                        db.execute("PRAGMA ignore_check_constraints=ON")
                        db.execute("UPDATE restricao_aluno SET ativo=2 WHERE id=?", (main,))
                        db.commit()
                    request("GET", path(503), expected=500)
                    sql("UPDATE restricao_aluno SET ativo=1 WHERE id=?", (main,))
                    original = snapshot()
                    sql("ALTER TABLE restricao_aluno RENAME TO restricao_aluno_unavailable")
                    try:
                        for method, endpoint, body in reads + writes:
                            request(method, endpoint, body, 500)
                        request("GET", path(503), expected=500, actor=instructor)
                    finally:
                        sql("ALTER TABLE restricao_aluno_unavailable RENAME TO restricao_aluno")
                    assert snapshot() == original

                    # Exact int64 for student, actor, instructor and restriction. INT64_MAX comes
                    # last because AUTOINCREMENT cannot allocate another ID after it.
                    for exact in (LARGE, MAXIMUM):
                        identity = create(exact, data(descricao=SECRET), admin_large)["id"]
                        assert audit(identity)[:2] == (LARGE, LARGE)
                        sql("UPDATE restricao_aluno SET id=? WHERE id=?", (exact, identity))
                        edit(exact, exact, data("outra", "Costas", descricao=SECRET), admin_large)
                        toggle(exact, exact, False, admin_large)
                        assert reduced(exact, instructor_large) == []
                        toggle(exact, exact, True, admin_large)
                        assert complete(exact, admin_large)[0]["id"] == exact
                        assert reduced(exact, instructor_large)[0]["id"] == exact
                        request("PUT", path(exact, exact - 1), data(), 404, admin_large)
                        request("PUT", path(exact - 1, exact), data(), 404, admin_large)
                        request("GET", path(exact - 1), expected=404, actor=admin_large)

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
                    content = log.read()
                    safe(content)
                    assert SECRET.encode() not in content, "Description written to the log"
    finally:
        after = hashlib.sha256(development.read_bytes()).digest() if development.exists() else None
        assert before == after, "Development database changed"
    print(f"TH-47 passed: {checked} HTTP checks; incremental 001-013, lifecycle/status, change-only audit, all roles, "
          "instructor link and reduced active projection, bidirectional tenant isolation, student eligibility, strict "
          "JSON/UTF-8, code point limit, exact int64, concurrency, TH-53 reference, safe errors/logs and isolated "
          "SQLite. Development DB unchanged.")


if __name__ == "__main__":
    run()
