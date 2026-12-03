"""TH-60: cenarios do motor de recomendacao pela rota de preview (TH-57), conferidos
por um oraculo Python independente, com servidor real e SQLite isolado.

O oraculo reimplementa as regras publicadas da TH-52 a TH-57 (filtro por restricao
ativa, particoes equilibradas em ordem canonica, distribuicao gulosa por dias,
pontuacao inteira e selecao do primeiro maior total). Para cada cenario ele avalia
todas as combinacoes e confere que a API devolveu exatamente a melhor.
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
LARGE = 2**53 + 1
GRUPOS = ["Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
          "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"]
# Familias da TH-56: Empurrar=0, Puxar=1, Pernas=2, Core=3 (Core nao conta).
FAMILIA = [0, 1, 0, 1, 0, 1, 3, 2, 2, 2, 2]
PESOS = {"cobertura": 10, "preenchimento": 5, "equilibrio": 3, "sinergia": 4, "recuperacao": 8}
# Exercicios ativos da academia 1 por grupo. Antebracos fica sem nenhum ativo e os
# IDs sao inseridos em ordem decrescente, para conferir a ordenacao por ID do motor.
QUANTIDADES = [3, 2, 1, 2, 1, 0, 1, 3, 1, 2, 1]


def familias(grupos):
    return {FAMILIA[g] for g in grupos if FAMILIA[g] != 3}


def em_comum(a, b):
    return len(familias(a) & familias(b))


def particoes(grupos, dias):
    """Particoes equilibradas na mesma ordem canonica (restricted growth string)."""
    menor, maiores = len(grupos) // dias, len(grupos) % dias
    blocos, resultado, grandes = [], [], [0]

    def proximo(posicao):
        if posicao == len(grupos):
            if len(blocos) == dias:
                resultado.append([list(bloco) for bloco in blocos])
            return
        restantes = len(grupos) - posicao - 1
        for bloco in blocos:
            cresce = len(bloco) == menor
            if len(bloco) > menor or (cresce and grandes[0] == maiores) or restantes < dias - len(blocos):
                continue
            grandes[0] += cresce
            bloco.append(grupos[posicao])
            proximo(posicao + 1)
            bloco.pop()
            grandes[0] -= cresce
        if len(blocos) < dias:
            blocos.append([grupos[posicao]])
            proximo(posicao + 1)
            blocos.pop()

    proximo(0)
    return resultado


def distribuir(combinacao, por_grupo, por_dia):
    usado, atual, dias = [False] * len(combinacao), 0, []
    for posicao in range(len(combinacao)):
        if posicao:
            anterior, melhor = atual, None
            for bloco in range(len(combinacao)):
                comum = None if usado[bloco] else em_comum(combinacao[anterior], combinacao[bloco])
                if comum is not None and (melhor is None or comum < melhor):
                    melhor, atual = comum, bloco
        usado[atual] = True
        grupos, proximos, exercicios, restou = combinacao[atual], [0] * len(combinacao[atual]), [], True
        while len(exercicios) < por_dia and restou:
            restou = False
            for indice, grupo in enumerate(grupos):
                if len(exercicios) >= por_dia:
                    break
                if proximos[indice] < len(por_grupo[grupo]):
                    exercicios.append(por_grupo[grupo][proximos[indice]])
                    proximos[indice] += 1
                    restou = True
        dias.append((grupos, exercicios))
    return dias


def pontuar(dias, grupo_de):
    tamanhos = [len(exercicios) for _, exercicios in dias]
    pares = sum(1 for grupos, _ in dias for a in range(len(grupos)) for b in range(a + 1, len(grupos))
                if FAMILIA[grupos[a]] != 3 and FAMILIA[grupos[a]] == FAMILIA[grupos[b]])
    return {"cobertura": PESOS["cobertura"] * len({grupo_de[e] for _, ex in dias for e in ex}),
            "preenchimento": PESOS["preenchimento"] * sum(tamanhos),
            "equilibrio": -PESOS["equilibrio"] * (max(tamanhos) - min(tamanhos)),
            "sinergia": PESOS["sinergia"] * pares,
            "recuperacao": -PESOS["recuperacao"] * sum(em_comum(dias[i - 1][0], dias[i][0]) for i in range(1, len(dias)))}


def oraculo(exercicios, dias, por_dia, alvo, restritos):
    """exercicios: [(id, indice do grupo)] ativos da academia. Retorna (esperado, totais, vencedor)."""
    grupo_de = dict(exercicios)
    por_grupo = {g: sorted(i for i, gg in exercicios if gg == g and g in alvo and g not in restritos)
                 for g in range(len(GRUPOS))}
    disponiveis = [g for g in range(len(GRUPOS)) if por_grupo[g]]
    esperado = {"grupos_restritos": [GRUPOS[g] for g in sorted(restritos)],
                "exercicios_incompativeis": sum(1 for _, g in exercicios if g in restritos)}
    if not disponiveis or len(disponiveis) < dias:
        motivo = "SEM_EXERCICIOS_COMPATIVEIS" if not disponiveis else "GRUPOS_INSUFICIENTES"
        return {**esperado, "combinacoes_avaliadas": 0, "motivo": motivo, "recomendacao": None}, [], None
    totais, melhor, vencedor = [], None, None
    for indice, combinacao in enumerate(particoes(disponiveis, dias)):
        distribuicao = distribuir(combinacao, por_grupo, por_dia)
        criterios = pontuar(distribuicao, grupo_de)
        totais.append(sum(criterios.values()))
        if melhor is None or totais[-1] > sum(melhor[1].values()):  # so estritamente maior substitui
            melhor, vencedor = (distribuicao, criterios), indice
    distribuicao, criterios = melhor
    recomendacao = {"pontuacao": sum(criterios.values()), "criterios": criterios,
                    "dias": [{"dia": n, "grupos": [GRUPOS[g] for g in grupos], "exercicios": exercicios}
                             for n, (grupos, exercicios) in enumerate(distribuicao, 1)]}
    return {**esperado, "combinacoes_avaliadas": len(totais), "motivo": None, "recomendacao": recomendacao}, totais, vencedor


def run():
    development = ROOT / "data/traininghub.db"
    before = hashlib.sha256(development.read_bytes()).digest() if development.exists() else None
    env = dict(os.environ)
    env["PATH"] = str(ROOT / "build") + os.pathsep + env["PATH"]
    checked = 0
    scenarios = {"total": 0, "comparados": 0, "vencedor_nao_primeiro": 0, "empate_no_topo": 0, "sem_resultado": 0}
    try:
        encoded = subprocess.check_output([str(ROOT / "build/security-tests/security_tests.exe"),
                                           "--fixture-hash"], env=env, text=True).strip()

        def safe(content):
            assert not any(secret in content for secret in
                (PASSWORD.encode(), encoded.encode(), b'"senha_hash"', b"$argon2id$")), "Secret exposed"

        with tempfile.TemporaryDirectory(prefix="th60-", dir=ROOT / "build") as temporary:
            directory = Path(temporary)
            database = directory / "cenarios.db"

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    result = db.execute(statement, values).fetchall()
                    db.commit()
                    return result

            exercicios = []  # (id, indice do grupo) ativos da academia 1, a entrada do oraculo
            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / "migrations").glob("*.sql")):
                    db.executescript(migration.read_text(encoding="utf-8"))
                roles = dict(db.execute("SELECT nome,id FROM perfil"))
                db.executemany("INSERT INTO academia(id,nome) VALUES(?,?)", [(1, "A"), (2, "B")])
                for identity, role, academy in [(100, "Administrador", 1), (102, "Instrutor", 1),
                        (103, "Aluno", 1), (104, "Aluno", 1), (110, "Administrador", 2)]:
                    db.execute("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,'TH60',?,?)",
                               (identity, academy, roles[role], f"u{identity}@example.test", encoded))
                db.execute("INSERT INTO instrutor(id,usuario_id) VALUES(501,102)")
                db.executemany("INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(?,?,?)", [(503, 103, 501), (504, 104, 501)])
                for grupo, quantidade in enumerate(QUANTIDADES):
                    for n in range(quantidade):
                        identity = 1000 + 10 * grupo + (9 - n)
                        db.execute("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES(?,1,?,?)",
                                   (identity, f"Exercicio {identity}", GRUPOS[grupo]))
                        exercicios.append((identity, grupo))
                db.execute("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES(?,1,'Grande','Panturrilhas')", (LARGE,))
                exercicios.append((LARGE, GRUPOS.index("Panturrilhas")))
                # Inativos da academia 1 e ativos da academia 2 nunca entram no motor.
                db.executemany("INSERT INTO exercicio(id,academia_id,nome,grupo_muscular,ativo) VALUES(?,?,?,?,?)",
                               [(1500, 1, "Peitoral inativo", "Peitoral", 0), (1505, 1, "Antebracos inativo", "Antebraços", 0),
                                (2000, 2, "Externo Peitoral", "Peitoral", 1), (2005, 2, "Externo Antebracos", "Antebraços", 1)])
                db.commit()
            assert sorted(exercicios) == sorted(sql("SELECT id, CASE grupo_muscular " + " ".join(
                f"WHEN '{g}' THEN {i}" for i, g in enumerate(GRUPOS)) + " END FROM exercicio WHERE academia_id=1 AND ativo=1"))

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
                    response = (actor or anonymous).open(req, timeout=60)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, endpoint, response.code, expected, content)
                    safe(content)
                    checked += 1
                    return json.loads(content)

            def login(identity, academy=1):
                actor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                value = request("POST", "/api/auth/login", {"academia_id": academy,
                    "email": f"u{identity}@example.test", "senha": PASSWORD}, actor=actor)
                assert value["userId"] == identity
                return actor

            def preview(actor, aluno, dias, por_dia, alvo=None, restritos=()):
                """Chama a preview, confere com o oraculo e devolve a resposta e os totais avaliados."""
                body = {"dias_por_semana": dias, "exercicios_por_dia": por_dia}
                if alvo is not None:
                    body["grupos_alvo"] = alvo
                value = request("POST", f"/api/alunos/{aluno}/recomendacao-treino", body, actor=actor)
                indices = {GRUPOS.index(g) for g in (alvo or GRUPOS)}
                esperado, totais, vencedor = oraculo(exercicios, dias, por_dia, indices, {GRUPOS.index(g) for g in restritos})
                recebido = {key: value[key] for key in esperado}
                if recebido["recomendacao"] is not None:
                    recebido["recomendacao"] = {**recebido["recomendacao"], "dias": [
                        {"dia": d["dia"], "grupos": d["grupos"], "exercicios": [i["exercicio_id"] for i in d["exercicios"]]}
                        for d in recebido["recomendacao"]["dias"]]}
                assert recebido == esperado, (body, restritos, recebido, esperado)
                assert value["parametros"] == {"dias_por_semana": dias, "exercicios_por_dia": por_dia,
                                               "grupos_alvo": alvo or GRUPOS}
                scenarios["total"] += 1
                if totais:
                    assert value["recomendacao"]["pontuacao"] == max(totais), "A melhor pontuacao vence"
                    if min(totais) < max(totais):
                        scenarios["comparados"] += 1
                    if vencedor > 0:
                        scenarios["vencedor_nao_primeiro"] += 1
                    if totais.count(max(totais)) > 1:
                        scenarios["empate_no_topo"] += 1
                else:
                    scenarios["sem_resultado"] += 1
                return value, totais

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
                                raise RuntimeError("Isolated TH-60 server failed to start")
                            time.sleep(.1)
                    else:
                        raise RuntimeError("Isolated TH-60 server startup timed out")
                    admin, instructor = login(100), login(102)

                    # 1. Aluno sem restricoes, todas as quantidades de dias (1 a 6) e de exercicios.
                    for dias in range(1, 7):
                        for por_dia in (1, 2, 4, 10):
                            value, _ = preview(admin, 503, dias, por_dia)
                            assert value["grupos_restritos"] == [] and value["exercicios_incompativeis"] == 0
                            assert len(value["recomendacao"]["dias"]) == dias
                    # Antebracos so tem exercicio inativo (e um de outra academia): nunca aparece.
                    full, _ = preview(admin, 503, 5, 10)
                    assert "Antebraços" not in [g for d in full["recomendacao"]["dias"] for g in d["grupos"]]
                    assert LARGE in [i["exercicio_id"] for d in full["recomendacao"]["dias"] for i in d["exercicios"]]

                    # 2. Aluno com restricoes criadas pela API da TH-47; o instrutor vinculado ve o mesmo.
                    peitoral = request("POST", "/api/alunos/503/restricoes", {"categoria": "lesao", "grupo_muscular": "Peitoral"}, 201, admin)
                    request("POST", "/api/alunos/503/restricoes", {"categoria": "condicao", "grupo_muscular": "Quadríceps"}, 201, admin)
                    restritos = ("Peitoral", "Quadríceps")
                    for dias in range(1, 7):
                        for por_dia in (2, 4):
                            value, _ = preview(instructor, 503, dias, por_dia, restritos=restritos)
                            assert value["exercicios_incompativeis"] == 6
                            assert not {"Peitoral", "Quadríceps"} & {g for d in value["recomendacao"]["dias"] for g in d["grupos"]}
                    # Mesmo pedido, aluno sem restricao: resultado diferente e pontuacao maior (mais cobertura).
                    livre, _ = preview(instructor, 504, 3, 4)
                    restrito, _ = preview(instructor, 503, 3, 4, restritos=restritos)
                    assert livre["recomendacao"]["criterios"]["cobertura"] > restrito["recomendacao"]["criterios"]["cobertura"]
                    assert livre["recomendacao"]["pontuacao"] > restrito["recomendacao"]["pontuacao"]
                    # Restricao inativada deixa de filtrar.
                    request("PUT", f"/api/alunos/503/restricoes/{peitoral['id']}/status", {"ativo": False}, 200, admin)
                    restritos = ("Quadríceps",)
                    preview(admin, 503, 3, 4, restritos=restritos)
                    # Grupo-alvo totalmente restrito: nenhuma combinacao possivel.
                    nenhum, _ = preview(admin, 503, 1, 3, ["Quadríceps"], restritos)
                    assert nenhum["motivo"] == "SEM_EXERCICIOS_COMPATIVEIS" and nenhum["combinacoes_avaliadas"] == 0

                    # 3. Diferentes objetivos (grupos-alvo) e a ordem informada nao muda o resultado.
                    objetivos = [["Peitoral", "Ombros", "Tríceps"], ["Costas", "Bíceps", "Antebraços"],
                                 ["Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"],
                                 ["Abdômen", "Peitoral", "Costas", "Quadríceps", "Glúteos"],
                                 ["Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Abdômen"]]
                    for alvo in objetivos:
                        disponiveis = len([g for g in alvo if QUANTIDADES[GRUPOS.index(g)]])
                        for dias in range(1, disponiveis + 1):
                            preview(admin, 504, dias, 3, alvo)
                            invertido, _ = preview(admin, 504, dias, 3, list(reversed(alvo)))
                            assert invertido["recomendacao"] == preview(admin, 504, dias, 3, alvo)[0]["recomendacao"]
                    push, _ = preview(admin, 504, 1, 3, objetivos[0])
                    legs, _ = preview(admin, 504, 1, 3, objetivos[2])
                    assert {i["grupo_muscular"] for i in push["recomendacao"]["dias"][0]["exercicios"]} <= set(objetivos[0])
                    assert {i["grupo_muscular"] for i in legs["recomendacao"]["dias"][0]["exercicios"]} <= set(objetivos[2])

                    # 4. Exercicios insuficientes: dias incompletos, ou menos grupos com exercicio que dias.
                    poucos, _ = preview(admin, 504, 1, 10, ["Ombros", "Tríceps", "Abdômen"])
                    assert len(poucos["recomendacao"]["dias"][0]["exercicios"]) == 3
                    assert poucos["recomendacao"]["criterios"]["preenchimento"] == 15
                    desiguais, _ = preview(admin, 504, 2, 3, ["Peitoral", "Ombros"])
                    assert sorted(len(d["exercicios"]) for d in desiguais["recomendacao"]["dias"]) == [1, 3]
                    assert desiguais["recomendacao"]["criterios"]["equilibrio"] == -6
                    for alvo, dias in ((["Peitoral", "Costas"], 3), (["Antebraços", "Peitoral"], 2), (GRUPOS[:5], 6)):
                        insuficiente, _ = preview(admin, 504, dias, 3, alvo)
                        assert insuficiente["motivo"] == "GRUPOS_INSUFICIENTES" and insuficiente["recomendacao"] is None

                    # 5. Nenhuma combinacao possivel: so ha grupo sem exercicio ativo na academia.
                    vazio, _ = preview(admin, 504, 1, 3, ["Antebraços"])
                    assert vazio["motivo"] == "SEM_EXERCICIOS_COMPATIVEIS" and vazio["exercicios_incompativeis"] == 0

                    # 6 e 7. Comparacao de scores e selecao da melhor: o oraculo avaliou todas as
                    # combinacoes de cada cenario. Exige cenarios em que a comparacao decide de fato.
                    assert scenarios["comparados"] >= 20, scenarios
                    assert scenarios["vencedor_nao_primeiro"] >= 5, scenarios
                    assert scenarios["empate_no_topo"] >= 1, scenarios

                    # Mesma entrada, mesmo resultado; preview nunca grava.
                    first = preview(admin, 504, 4, 4)[0]
                    assert all(preview(actor, 504, 4, 4)[0] == first for actor in (admin, instructor))
                    assert sql("SELECT COUNT(*) FROM recomendacao") == [(0,)]
                    assert sql("SELECT COUNT(*) FROM treino") == [(0,)]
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
    print(f"TH-60 passed: {checked} HTTP checks, {scenarios['total']} scenarios matched an independent Python oracle "
          f"({scenarios['comparados']} with different candidate scores, {scenarios['vencedor_nao_primeiro']} won by a "
          f"later combination, {scenarios['empate_no_topo']} with a tie at the top, {scenarios['sem_resultado']} without "
          "result); 1-6 days, with/without/inactivated restrictions, target groups, insufficient exercises, no possible "
          "combination, determinism and no writes. Development DB unchanged.")


if __name__ == "__main__":
    run()
