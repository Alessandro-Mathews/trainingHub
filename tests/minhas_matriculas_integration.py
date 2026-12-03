"""TH-41: authenticated own enrollment history through real HTTP and disposable SQLite."""

from contextlib import closing
from datetime import datetime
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
PASSWORD = 'TH24-test-password'
MAXIMUM = 2**63 - 1
LARGE_USER = 9007199254740993
LARGE_ACADEMY = MAXIMUM - 1
SELF = '/api/me/matriculas'
FIELDS = {'id', 'academia_id', 'aluno_id', 'plano_id', 'nome_plano_contratado',
          'valor_contratado_centavos', 'duracao_contratada_dias', 'data_inicio',
          'data_fim', 'criado_em', 'cancelado_em', 'situacao'}
NUMBERS = ('id', 'academia_id', 'aluno_id', 'plano_id',
           'valor_contratado_centavos', 'duracao_contratada_dias')


def run():
    development = ROOT / 'data/traininghub.db'
    existed = development.exists()
    if existed:
        before = hashlib.sha256(development.read_bytes()).digest()
    env = dict(os.environ)
    env['PATH'] = str(ROOT / 'build') + os.pathsep + env['PATH']
    checked = 0
    try:
        encoded = subprocess.check_output(
            [str(ROOT / 'build/security-tests/security_tests.exe'), '--fixture-hash'],
            env=env, text=True).strip()
        with tempfile.TemporaryDirectory(prefix='th41-self-', dir=ROOT / 'build') as temporary:
            directory = Path(temporary)
            database = directory / 'minhas-matriculas.db'

            def sql(statement, values=()):
                with closing(sqlite3.connect(database, timeout=10)) as db:
                    result = db.execute(statement, values).fetchall()
                    db.commit()
                    return result

            with closing(sqlite3.connect(database)) as db:
                for migration in sorted((ROOT / 'migrations').glob('*.sql')):
                    db.executescript(migration.read_text(encoding='utf-8'))
                db.execute('UPDATE perfil SET id=id+?', (2**40,))
                db.execute("INSERT INTO perfil(nome) VALUES('TH41 desconhecido')")
                roles = dict(db.execute('SELECT nome,id FROM perfil'))
                db.executemany('INSERT INTO academia(id,nome) VALUES(?,?)',
                               [(1, 'A'), (2, 'B'), (LARGE_ACADEMY, 'Int64')])
                actors = [(100, 'Administrador', 1), (101, 'Gestor', 1),
                          (102, 'Instrutor', 1), (103, 'Aluno', 1),
                          (104, 'Aluno', 1), (105, 'Aluno', 1), (106, 'Aluno', 1),
                          (107, 'TH41 desconhecido', 1), (203, 'Aluno', 2),
                          (LARGE_USER, 'Aluno', LARGE_ACADEMY)]
                for identity, role, academy in actors:
                    db.execute('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) '
                               'VALUES(?,?,?,\'TH41\',?,?)',
                               (identity, academy, roles[role], f'u{identity}@example.test', encoded))
                db.executemany('INSERT INTO aluno(id,usuario_id) VALUES(?,?)',
                               [(503, 103), (504, 104), (506, 106), (703, 203), (MAXIMUM, LARGE_USER)])
                db.executemany('INSERT INTO plano(id,academia_id,nome,valor_centavos,duracao_dias) '
                               'VALUES(?,?,?,?,?)', [(601, 1, 'Plano atual', 9990, 30),
                                                   (801, 2, 'Plano externo', 2000, 10),
                                                   (MAXIMUM, LARGE_ACADEMY, 'Plano int64', MAXIMUM, 1)])
                db.commit()

            active_start, active_end, expired_start, expired_end = sql(
                "SELECT datetime('now'),datetime('now','+30 days'),"
                "datetime('now','-3 days'),datetime('now','-2 days')")[0]

            def seed(identity, academy=1, aluno=503, plano=601, name='Plano contratado',
                     cents=12345, days=30, start=active_start, end=active_end, cancelled=None):
                sql('INSERT INTO matricula(id,academia_id,aluno_id,plano_id,nome_plano_contratado,'
                    'valor_contratado_centavos,duracao_contratada_dias,data_inicio,data_fim,criado_em,cancelado_em) '
                    'VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (identity, academy, aluno, plano, name, cents, days, start, end, start, cancelled))

            # Insert out of order; legitimate duplicate Aluno/Plano contracts remain separate.
            attack = '<img src=x onerror=alert(1)><script>alert(1)</script> Plano contratado'
            seed(31, name=attack)
            seed(9, cents=0, days=1, end=sql("SELECT datetime(?,'+1 day')", (active_start,))[0][0])
            seed(15, start=expired_start, end=expired_end)
            seed(22, cancelled=active_start)
            seed(41, aluno=504, name='Colega da mesma academia')
            seed(51, academy=2, aluno=703, plano=801, name='Outro tenant')
            # These rows satisfy simple FKs but violate tenant relationships; never expose them.
            seed(901, academy=2, plano=801, name='Tenant inconsistente')
            seed(902, plano=801, name='Plano de outro tenant')
            extremes = [9007199254740991, 9007199254740992, 9007199254740993,
                        9223372036854775806, 9223372036854775807]
            for index, identity in enumerate(extremes):
                seed(identity, LARGE_ACADEMY, MAXIMUM, MAXIMUM,
                     name='Snapshot int64', cents=0 if index == 0 else identity,
                     days=1 if index == 0 else identity,
                     start='2020-01-01 00:00:00', end='9999-12-31 23:59:59')

            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
            config['listeners'] = [{'address': '127.0.0.1', 'port': port}]
            config['db_clients'][0]['filename'] = database.as_posix()
            config['app']['document_root'] = (ROOT / 'public').as_posix()
            (directory / 'config.json').write_text(json.dumps(config), encoding='utf-8')
            base = f'http://127.0.0.1:{port}'
            anonymous = urllib.request.build_opener()

            def snapshot():
                try:
                    return sql('SELECT * FROM matricula ORDER BY id')
                except sqlite3.OperationalError:
                    return None

            def request(method, path, body=None, expected=200, actor=None):
                nonlocal checked
                previous = snapshot()
                data = body if isinstance(body, bytes) else json.dumps(body).encode() if body is not None else None
                req = urllib.request.Request(base + path, method=method, data=data,
                                             headers={'Content-Type': 'application/json'} if data is not None else {})
                try:
                    response = (actor or anonymous).open(req, timeout=20)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    content = response.read()
                    assert response.code == expected, (method, path, response.code, expected, content)
                    assert 'application/json' in response.headers.get('Content-Type', '')
                    assert response.headers.get('Cache-Control') == 'no-store' or path == '/api/health'
                    assert not any(secret in content for secret in
                                   (PASSWORD.encode(), encoded.encode(), b'senha_hash', b'$argon2'))
                    if expected >= 400:
                        assert not any(secret in content.lower() for secret in
                                       (b'select ', b'sqlite', b'constraint', b'schema', b'traceback', b'.db', b'c:\\'))
                    value = json.loads(content)
                    if expected >= 400:
                        assert set(value) in ({'erro'}, {'message'})
                    if previous is not None:
                        assert snapshot() == previous, 'Read/auth/error request changed enrollment history'
                    checked += 1
                    return value

            def login(identity, academy=1, role='ALUNO'):
                actor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                value = request('POST', '/api/auth/login',
                                {'academia_id': academy, 'email': f'u{identity}@example.test', 'senha': PASSWORD},
                                actor=actor)
                assert set(value) == {'userId', 'academiaId', 'perfilId'}, 'Login contract changed'
                assert value['userId'] == identity and value['academiaId'] == academy
                if role == 'UNKNOWN':
                    request('GET', '/api/auth/me', expected=403, actor=actor)
                else:
                    context = request('GET', '/api/auth/me', actor=actor)
                    assert set(context) == {'userId', 'academiaId', 'perfilId', 'role', 'instrutorId'}
                    assert {key: context[key] for key in value} == value
                    assert context['role'] == role
                return actor

            def history(actor, academy, aluno):
                values = request('GET', SELF, actor=actor)
                assert isinstance(values, list)
                assert [value['id'] for value in values] == sorted(value['id'] for value in values)
                assert len({value['id'] for value in values}) == len(values)
                for value in values:
                    assert set(value) == FIELDS
                    assert all(type(value[field]) is int for field in NUMBERS)
                    assert value['academia_id'] == academy and value['aluno_id'] == aluno
                    assert value['valor_contratado_centavos'] >= 0 and value['duracao_contratada_dias'] > 0
                    assert value['situacao'] in ('ATIVA', 'INATIVA', 'CANCELADA')
                    for field in ('data_inicio', 'data_fim', 'criado_em'):
                        assert datetime.strptime(value[field], '%Y-%m-%d %H:%M:%S').strftime('%Y-%m-%d %H:%M:%S') == value[field]
                    if value['cancelado_em'] is None:
                        assert value['situacao'] != 'CANCELADA'
                    else:
                        assert value['situacao'] == 'CANCELADA'
                        assert value['data_inicio'] <= value['cancelado_em'] < value['data_fim']
                return values

            with (directory / 'server.log').open('w+b') as log:
                server = subprocess.Popen([str(ROOT / 'build/traininghub.exe')], cwd=directory,
                                          env=env, stdout=log, stderr=log,
                                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                try:
                    for _ in range(100):
                        assert server.poll() is None, 'Server exited during startup'
                        try:
                            with anonymous.open(base + '/api/health', timeout=1):
                                break
                        except OSError:
                            time.sleep(.05)
                    else:
                        raise RuntimeError('TH-41 self server unavailable')

                    admin = login(100, role='ADMIN')
                    gestor = login(101, role='GESTOR')
                    instructor = login(102, role='INSTRUTOR')
                    own = login(103)
                    peer = login(104)
                    missing = login(105)
                    empty = login(106)
                    unknown = login(107, role='UNKNOWN')
                    foreign = login(203, 2)
                    maximum = login(LARGE_USER, LARGE_ACADEMY)
                    first = history(own, 1, 503)
                    assert [value['id'] for value in first] == [9, 15, 22, 31]
                    assert first[-1]['nome_plano_contratado'] == attack
                    assert [value['situacao'] for value in first] == ['ATIVA', 'INATIVA', 'CANCELADA', 'ATIVA']
                    assert sum(value['situacao'] == 'ATIVA' for value in first) == 2
                    assert {value['id'] for value in history(peer, 1, 504)} == {41}
                    assert {value['id'] for value in history(foreign, 2, 703)} == {51}
                    request('GET', SELF, expected=404, actor=missing)
                    assert history(empty, 1, 506) == []
                    extreme_values = history(maximum, LARGE_ACADEMY, MAXIMUM)
                    assert [value['id'] for value in extreme_values] == extremes
                    assert extreme_values[0]['valor_contratado_centavos'] == 0
                    assert extreme_values[-1]['valor_contratado_centavos'] == MAXIMUM
                    assert extreme_values[-1]['duracao_contratada_dias'] == MAXIMUM
                    assert all(value['plano_id'] == MAXIMUM for value in extreme_values)

                    for query in ('aluno_id=504', 'usuario_id=104', 'academia_id=2', 'id=41',
                                  'aluno_id=503&academia_id=1', 'x=', 'role=ADMIN'):
                        request('GET', SELF + '?' + query, expected=400, actor=own)
                    for body in ({}, {'aluno_id': 504}, {'usuario_id': 104}, {'academia_id': 2},
                                 [], b'null', b' ', b'{invalid'):
                        request('GET', SELF, body, 400, own)
                    for actor in (admin, gestor, instructor, unknown):
                        request('GET', SELF, expected=403, actor=actor)
                        request('GET', SELF + '?aluno_id=503', b'{invalid', 403, actor)
                    request('GET', SELF, expected=401)
                    forged = urllib.request.build_opener()
                    forged.addheaders = [('Cookie', 'JSESSIONID=TH41-forged-session')]
                    request('GET', SELF, expected=401, actor=forged)
                    for method, path, body in [('GET', '/api/matriculas', None),
                                              ('GET', '/api/matriculas/9', None),
                                              ('GET', '/api/alunos/503/matriculas', None),
                                              ('GET', '/api/alunos/504/matriculas', None),
                                              ('POST', '/api/matriculas', {'aluno_id': 503, 'plano_id': 601}),
                                              ('PUT', '/api/matriculas/9/cancelamento', None)]:
                        request(method, path, body, 403, own)
                    for path in ('/api/alunos', '/api/usuarios?academia_id=1', '/api/perfis', '/api/planos'):
                        request('GET', path, expected=403, actor=own)
                    # Student access does not depend on the mutable current catalog.
                    request('PUT', '/api/planos/601', {'nome': 'Plano atual editado', 'descricao': None,
                                                     'valor_centavos': 99999, 'duracao_dias': 45}, actor=admin)
                    request('PUT', '/api/planos/601/status', {'ativo': False}, actor=admin)
                    assert history(own, 1, 503) == first
                    sql('UPDATE plano SET academia_id=2 WHERE id=601')
                    assert history(own, 1, 503) == []
                    sql('UPDATE plano SET academia_id=1 WHERE id=601')
                    assert history(own, 1, 503) == first

                    # A missing/deleted own Aluno differs from an existing empty history.
                    sql('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) '
                        'VALUES(108,1,?,\'Removido\',\'u108@example.test\',?)', (roles['Aluno'], encoded))
                    sql('INSERT INTO aluno(id,usuario_id) VALUES(508,108)')
                    removed = login(108)
                    assert history(removed, 1, 508) == []
                    sql('DELETE FROM aluno WHERE id=508')
                    request('GET', SELF, expected=404, actor=removed)
                    sql('DELETE FROM usuario WHERE id=108')
                    request('GET', SELF, expected=401, actor=removed)
                    request('POST', '/api/auth/login',
                            {'academia_id': 1, 'email': 'u108@example.test', 'senha': PASSWORD},
                            401, removed)

                    # Protected requests revalidate current identity and canonical Role.
                    sql('UPDATE perfil SET ativo=0 WHERE id=?', (roles['Aluno'],))
                    request('GET', SELF, expected=403, actor=own)
                    sql('UPDATE perfil SET ativo=1 WHERE id=?', (roles['Aluno'],))
                    assert history(own, 1, 503) == first
                    sql("UPDATE perfil SET nome='aluno' WHERE id=?", (roles['Aluno'],))
                    request('GET', SELF, expected=403, actor=own)
                    request('GET', '/api/auth/me', expected=403, actor=own)
                    sql("UPDATE perfil SET nome='Aluno' WHERE id=?", (roles['Aluno'],))
                    sql("UPDATE perfil SET nome='TH41 parked Instructor' WHERE id=?", (roles['Instrutor'],))
                    sql("UPDATE perfil SET nome='Instrutor' WHERE id=?", (roles['Aluno'],))
                    assert request('GET', '/api/auth/me', actor=own)['role'] == 'INSTRUTOR'
                    request('GET', SELF, expected=403, actor=own)
                    sql("UPDATE perfil SET nome='Aluno' WHERE id=?", (roles['Aluno'],))
                    sql("UPDATE perfil SET nome='Instrutor' WHERE id=?", (roles['Instrutor'],))
                    assert request('GET', '/api/auth/me', actor=own)['role'] == 'ALUNO'

                    for statement, values, restore, original in [
                        ('UPDATE usuario SET ativo=? WHERE id=103', (0,), 'UPDATE usuario SET ativo=? WHERE id=103', (1,)),
                        ('UPDATE usuario SET perfil_id=? WHERE id=103', (roles['Instrutor'],), 'UPDATE usuario SET perfil_id=? WHERE id=103', (roles['Aluno'],)),
                        ('UPDATE usuario SET academia_id=? WHERE id=103', (2,), 'UPDATE usuario SET academia_id=? WHERE id=103', (1,)),
                        ('UPDATE academia SET ativo=? WHERE id=1', (0,), 'UPDATE academia SET ativo=? WHERE id=1', (1,))]:
                        sql(statement, values)
                        request('GET', SELF, expected=401, actor=own)
                        sql(restore, original)
                        request('GET', SELF, expected=401, actor=own)
                        own = login(103)
                        assert history(own, 1, 503) == first

                    previous = snapshot()
                    sql('ALTER TABLE matricula RENAME TO matricula_unavailable')
                    try:
                        request('GET', SELF, expected=500, actor=own)
                    finally:
                        sql('ALTER TABLE matricula_unavailable RENAME TO matricula')
                    assert snapshot() == previous
                    assert history(own, 1, 503) == first
                    assert sql('PRAGMA foreign_key_check') == []
                    request('POST', '/api/auth/logout', actor=own)
                    request('GET', SELF, expected=401, actor=own)
                    request('GET', '/api/health')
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
                    assert PASSWORD.encode() not in log.read()
    finally:
        if existed:
            assert development.exists(), 'Development database removed'
            assert hashlib.sha256(development.read_bytes()).digest() == before, 'Development database changed'
        else:
            assert not development.exists(), 'Development database created'
    print(f'TH-41 self-service backend: {checked} HTTP checks passed; own-only history, canonical roles, '
          'session revalidation, tenant consistency, snapshots, situations, exact int64 and isolated SQLite.', flush=True)
    print('TH-41 development database unchanged.' if existed else 'TH-41 development database remained absent.')


if __name__ == '__main__':
    run()
