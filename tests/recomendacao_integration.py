"""TH-52 a TH-57: motor de recomendacao pela API real, com SQLite isolado."""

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
LARGE = 2**53 + 1
GRUPOS = ["Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
          "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"]
FIELDS = {"aluno_id", "parametros", "grupos_restritos", "exercicios_incompativeis",
          "combinacoes_avaliadas", "aviso", "motivo", "recomendacao"}
ITEM_FIELDS = {"exercicio_id", "nome", "grupo_muscular", "series", "repeticoes", "descanso_segundos", "ordem"}
SECRET = "SEGREDO-TH57-descricao"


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

        with tempfile.TemporaryDirectory(prefix="th57-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "recomendacao.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    result = db.execute(statement, values).fetchall()
                    db.commit()
                    return result

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    db.executescript(migration.read_text(encoding="utf-8"))
                db.execute("INSERT INTO perfil(nome) VALUES('TH57 desconhecido')")
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)", [(1, "A"), (2, "B"), (LARGE, "Grande")])
                for identity, role, academy in [(100, "Administrador", 1), (101, "Gestor", 1),
                        (102, "Instrutor", 1), (103, "Aluno", 1), (104, "Aluno", 1), (105, "Instrutor", 1),
                        (106, "TH57 desconhecido", 1), (107, "Instrutor", 1), (108, "Aluno", 1),
                        (110, "Administrador", 2), (112, "Instrutor", 2), (113, "Aluno", 2),
                        (120, "Administrador", LARGE), (121, "Aluno", LARGE)]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,'TH57',?,?)",
                               (identity, academy, roles[role], f"u{identity}@example.test", encoded))
                db.executemany("INSERT INTO instrutor(id,usuario_id) VALUES(?,?)", [(501, 102), (502, 105), (601, 112)])
                db.executemany("INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(?,?,?)",
                               [(503, 103, 501), (504, 104, 502), (508, 108, 501), (703, 113, 601), (LARGE, 121, None)])
                exercises = [(1000 + 10 * g + n, 1, f"Exercicio {g}-{n}", grupo, 1)
                             for g, grupo in enumerate(GRUPOS) for n in (1, 2)]
                exercises += [(1999, 1, "Ombros inativo", "Ombros", 0), (2001, 2, "Externo", "Peitoral", 1),
                              (LARGE, LARGE, "Grande", "Costas", 1)]
                db.executemany("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular,ativo) VALUES(?,?,?,?,?)", exercises)
                db.commit()
            local = {row[0]: row[1] for row in sql("SELECT id,grupo_muscular FROM exercicio WHERE academia_id=1 AND ativo=1")}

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

            def state():
                return {table: sql(f"SELECT * FROM {table} ORDER BY id")
                        for table in ("treino", "treino_exercicio", "aluno_treino", "restricao_aluno", "exercicio")}

            def request(method, endpoint, body=None, expected=200, actor=None, content_type="application/json"):
                nonlocal checked
                raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode() if body is not None else None
                req = urllib.request.Request(base + endpoint, method=method, data=raw,
                    headers={} if content_type is None else {"Content-Type": content_type})
                try:
                    response = (actor or anonymous).open(req, timeout=20)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, endpoint, response.code, expected, content)
                    safe(content, response.code >= 400)
                    assert "application/json" in response.headers.get("Content-Type", "")
                    if "/recomendacao-treino" in endpoint:
                        assert response.headers.get("Cache-Control") == "no-store"
                    value = json.loads(content)
                    if expected >= 400:
                        assert set(value) in ({"erro"}, {"message"}), value
                    checked += 1
                    return value

            def login(identity, academy=1):
                actor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                value = request("POST", "/api/auth/login", {"academia_id": academy,
                    "email": f"u{identity}@example.test", "senha": PASSWORD}, actor=actor)
                assert value["userId"] == identity and value["academiaId"] == academy
                return actor

            def path(aluno):
                return f"/api/alunos/{aluno}/recomendacao-treino"

            def recommend(aluno, body, actor, expected=200, content_type="application/json"):
                previous = state()
                value = request("POST", path(aluno), body, expected, actor, content_type)
                assert state() == previous, "Recommendation must not write"
                # The TH-47 description is only returned by the restriction API itself, never here.
                assert SECRET not in json.dumps(value, ensure_ascii=False), "Restriction description exposed"
                if expected == 200:
                    check(value, aluno, body)
                return value

            def check(value, aluno, body):
                assert set(value) == FIELDS
                assert value["aluno_id"] == aluno and type(value["aluno_id"]) is int
                assert value["parametros"] == {"dias_por_semana": body["dias_por_semana"],
                    "exercicios_por_dia": body["exercicios_por_dia"], "grupos_alvo": body.get("grupos_alvo", GRUPOS)}
                assert "nao significa que os exercicios sejam seguros" in value["aviso"]
                assert value["grupos_restritos"] == [g for g in GRUPOS if g in value["grupos_restritos"]]
                recommendation = value["recomendacao"]
                if recommendation is None:
                    assert value["motivo"] in ("SEM_EXERCICIOS_COMPATIVEIS", "GRUPOS_INSUFICIENTES")
                    return
                assert value["motivo"] is None and value["combinacoes_avaliadas"] > 0
                assert set(recommendation) == {"pontuacao", "criterios", "dias"}
                assert set(recommendation["criterios"]) == {"cobertura", "preenchimento", "equilibrio", "sinergia", "recuperacao"}
                assert recommendation["pontuacao"] == sum(recommendation["criterios"].values())
                assert [d["dia"] for d in recommendation["dias"]] == list(range(1, body["dias_por_semana"] + 1))
                seen_groups, seen_exercises = [], []
                for day in recommendation["dias"]:
                    assert set(day) == {"dia", "grupos", "exercicios"}
                    assert 1 <= len(day["exercicios"]) <= body["exercicios_por_dia"]
                    seen_groups += day["grupos"]
                    for position, item in enumerate(day["exercicios"], 1):
                        assert set(item) == ITEM_FIELDS
                        assert item["ordem"] == day["dia"] * 100 + position and item["ordem"] >= 101
                        assert (item["series"], item["repeticoes"], item["descanso_segundos"]) == (3, 12, 60)
                        assert item["grupo_muscular"] in day["grupos"]
                        assert item["grupo_muscular"] not in value["grupos_restritos"]
                        seen_exercises.append(item["exercicio_id"])
                assert len(seen_groups) == len(set(seen_groups)), "Each group in a single day"
                assert len(seen_exercises) == len(set(seen_exercises)), "No exercise repeated"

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
                                raise RuntimeError("Isolated TH-57 server failed to start")
                            time.sleep(.1)
                    else:
                        raise RuntimeError("Isolated TH-57 server startup timed out")

                    admin, gestor, instructor, instructor_two = (login(i) for i in (100, 101, 102, 105))
                    student, unknown, no_specialization = (login(i) for i in (103, 106, 107))
                    admin_b, instructor_b = login(110, 2), login(112, 2)
                    admin_large = login(120, LARGE)
                    body = {"dias_por_semana": 3, "exercicios_por_dia": 4}

                    # Authentication and role precede body validation.
                    recommend(503, body, anonymous, 401)
                    recommend(503, b"{", anonymous, 401)
                    for actor in (student, unknown):
                        recommend(503, body, actor, 403)
                        recommend(503, b"{", actor, 403)
                    recommend(503, body, no_specialization, 403)

                    # Without restrictions: all eleven groups, live active exercises only.
                    free = recommend(503, body, admin)
                    assert free["grupos_restritos"] == [] and free["exercicios_incompativeis"] == 0
                    assert free["combinacoes_avaliadas"] == 5775
                    items = [i for d in free["recomendacao"]["dias"] for i in d["exercicios"]]
                    assert all(local.get(i["exercicio_id"]) == i["grupo_muscular"] for i in items)
                    assert 1999 not in [i["exercicio_id"] for i in items]

                    # Restriction created through the TH-47 API excludes its group.
                    request("POST", "/api/alunos/503/restricoes",
                            {"categoria": "lesao", "grupo_muscular": "Ombros", "descricao": SECRET}, 201, admin)
                    restricted = recommend(503, body, admin)
                    assert restricted["grupos_restritos"] == ["Ombros"] and restricted["exercicios_incompativeis"] == 2
                    assert restricted["combinacoes_avaliadas"] == 2100
                    assert all(i["grupo_muscular"] != "Ombros"
                               for d in restricted["recomendacao"]["dias"] for i in d["exercicios"])
                    assert recommend(503, body, admin) == restricted, "Deterministic"
                    assert recommend(503, body, gestor) == restricted
                    assert recommend(503, body, instructor) == restricted, "Linked instructor sees the same result"

                    # Explicit target groups and the two reasons without a recommendation.
                    target = {"dias_por_semana": 2, "exercicios_por_dia": 3, "grupos_alvo": ["Peitoral", "Costas", "Tríceps"]}
                    chosen = recommend(503, target, admin)
                    assert {g for d in chosen["recomendacao"]["dias"] for g in d["grupos"]} == {"Peitoral", "Costas", "Tríceps"}
                    blocked = recommend(503, {"dias_por_semana": 1, "exercicios_por_dia": 3, "grupos_alvo": ["Ombros"]}, admin)
                    assert blocked["recomendacao"] is None and blocked["motivo"] == "SEM_EXERCICIOS_COMPATIVEIS"
                    few = recommend(503, {"dias_por_semana": 3, "exercicios_por_dia": 3, "grupos_alvo": ["Peitoral", "Costas"]}, admin)
                    assert few["recomendacao"] is None and few["motivo"] == "GRUPOS_INSUFICIENTES"
                    # Boundaries.
                    recommend(503, {"dias_por_semana": 1, "exercicios_por_dia": 1}, admin)
                    worst = recommend(504, {"dias_por_semana": 5, "exercicios_por_dia": 10}, admin)
                    assert worst["combinacoes_avaliadas"] == 17325
                    recommend(504, {"dias_por_semana": 6, "exercicios_por_dia": 10}, admin)

                    # Instructor link, tenant and existence: one indistinguishable 404.
                    recommend(504, body, instructor, 404)
                    recommend(504, body, instructor_two)
                    recommend(503, body, instructor_two, 404)
                    for aluno, actor in [(703, admin), (703, instructor), (503, admin_b), (503, instructor_b),
                                         (999999, admin), (2**63 - 1, admin), (LARGE, admin)]:
                        recommend(aluno, body, actor, 404)
                    recommend(703, body, admin_b)
                    large = recommend(LARGE, {"dias_por_semana": 1, "exercicios_por_dia": 2}, admin_large)
                    assert large["aluno_id"] == LARGE
                    assert large["recomendacao"]["dias"][0]["exercicios"][0]["exercicio_id"] == LARGE

                    # Ineligible student: 400 after access is confirmed.
                    sql("UPDATE usuario SET ativo=0 WHERE id=108")
                    recommend(508, body, admin, 400)
                    recommend(508, body, instructor, 400)
                    recommend(508, body, instructor_two, 404)

                    # Strict HTTP contract.
                    for invalid in [b"", b"{", b"[]", b"null", b'{"dias_por_semana":3,"exercicios_por_dia":4}{}',
                                    b'{"dias_por_semana":3,"dias_por_semana":3,"exercicios_por_dia":4}',
                                    b'{"dias_por_semana":3,"exercicios_por_dia":4,}',
                                    b'{"dias_por_semana":3,"exercicios_por_dia":4} // x']:
                        recommend(503, invalid, admin, 400)
                    for invalid in [{}, {"dias_por_semana": 3}, {"exercicios_por_dia": 4},
                                    {**body, "extra": 1}, {**body, "grupos_alvo": None},
                                    {"dias_por_semana": "3", "exercicios_por_dia": 4},
                                    {"dias_por_semana": 3.0, "exercicios_por_dia": 4},
                                    {"dias_por_semana": True, "exercicios_por_dia": 4},
                                    {"dias_por_semana": 0, "exercicios_por_dia": 4},
                                    {"dias_por_semana": 7, "exercicios_por_dia": 4},
                                    {"dias_por_semana": 3, "exercicios_por_dia": 0},
                                    {"dias_por_semana": 3, "exercicios_por_dia": 11},
                                    {"dias_por_semana": 2**63, "exercicios_por_dia": 4},
                                    {"dias_por_semana": -(2**63) - 1, "exercicios_por_dia": 4},
                                    {**body, "grupos_alvo": []}, {**body, "grupos_alvo": "Peitoral"},
                                    {**body, "grupos_alvo": ["Peitoral", "Peitoral"]},
                                    {**body, "grupos_alvo": ["peitoral"]}, {**body, "grupos_alvo": ["Biceps"]},
                                    {**body, "grupos_alvo": ["Peitoral ", "Costas"]}, {**body, "grupos_alvo": [1]},
                                    {**body, "grupos_alvo": GRUPOS + ["Peitoral"]}]:
                        recommend(503, invalid, admin, 400)
                    recommend(503, body, admin, 400, "text/plain")
                    recommend(503, body, admin, 400, None)
                    request("POST", path(503) + "?x=1", body, 400, admin)
                    for text in ("0", "-1", "abc", "1.0", "+1", "9223372036854775808", "503x"):
                        request("POST", path(text), body, 400, admin)
                    # The same bad body for another tenant still answers 400, not existence.
                    recommend(703, b"{", admin, 400)

                    # Controlled database failure: safe 500.
                    sql("ALTER TABLE exercicio RENAME TO exercicio_indisponivel")
                    try:
                        request("POST", path(503), body, 500, admin)
                    finally:
                        sql("ALTER TABLE exercicio_indisponivel RENAME TO exercicio")
                    request("POST", path(503), body, 200, admin)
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
                    content = log.read()
                    safe(content)
                    assert SECRET.encode() not in content, "Restriction description logged"
    finally:
        after = hashlib.sha256(development.read_bytes()).digest() if development.exists() else None
        assert before == after, "Development database changed"
    print(f"TH-52..57 passed: {checked} HTTP checks; filter by active TH-47 restrictions, exhaustive balanced "
          "combinations, day distribution, integer score, deterministic selection, roles, instructor link, tenant 404, "
          "ineligible student, strict JSON, exact int64, no writes and isolated SQLite. Development DB unchanged.")


if __name__ == "__main__":
    run()
