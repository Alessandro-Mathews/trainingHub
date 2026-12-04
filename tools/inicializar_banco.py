"""Cria um banco novo do TrainingHub com a primeira academia e o primeiro ADMIN.

Uso:
    python tools/inicializar_banco.py --banco data/traininghub.db --argon2 C:\\caminho\\libargon2.dll \
        --academia "Academia Demo" --admin-nome "Ana Admin" --admin-email admin@exemplo.com

Passos:
1. Recusa se o arquivo do banco já existir: o script nunca altera um banco existente.
2. Aplica todas as migrations de --migrations (padrão: migrations/ ao lado do banco ou do
   repositório), em ordem de nome.
3. Cria a academia e o usuário com o perfil "Administrador".

A senha é pedida com getpass, duas vezes (ou lida da primeira linha da entrada padrão com
--senha-stdin), e nunca é impressa nem salva. O hash é Argon2id, gerado pela libargon2.dll
do pacote do TrainingHub com os mesmos parâmetros de src/security/PasswordHasher.cpp:
3 iterações, 64 MiB de memória, paralelismo 1, salt de 16 bytes e hash de 32 bytes.

Só usa a biblioteca padrão do Python. Ao terminar, mostra o ID da academia, que é o
"Código da academia" pedido no login.
"""

import argparse
import ctypes
import getpass
import os
import secrets
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Mesmos valores de src/security/PasswordHasher.cpp.
ITERACOES = 3
MEMORIA_KIB = 65536
PARALELISMO = 1
SALT_BYTES = 16
HASH_BYTES = 32
ARGON2_ID = 2
ARGON2_OK = 0
ESPACOS = ' \t\r\n\f\v'


class ErroInicializacao(Exception):
    """Erro que encerra o script com uma mensagem para o usuário."""


def carregar_argon2(caminho):
    dll = Path(caminho).resolve()
    if not dll.is_file():
        raise ErroInicializacao(f'Biblioteca Argon2 não encontrada: {dll}')
    if hasattr(os, 'add_dll_directory'):
        os.add_dll_directory(str(dll.parent))  # dependências ficam na mesma pasta do pacote
    try:
        lib = ctypes.CDLL(str(dll))
    except OSError as erro:
        raise ErroInicializacao(f'Não foi possível carregar {dll}: {erro}') from erro
    u32, size = ctypes.c_uint32, ctypes.c_size_t
    lib.argon2_encodedlen.argtypes = [u32, u32, u32, u32, u32, ctypes.c_int]
    lib.argon2_encodedlen.restype = size
    lib.argon2id_hash_encoded.argtypes = [u32, u32, u32, ctypes.c_void_p, size, ctypes.c_void_p, size, size,
                                          ctypes.c_char_p, size]
    lib.argon2id_hash_encoded.restype = ctypes.c_int
    lib.argon2id_verify.argtypes = [ctypes.c_char_p, ctypes.c_void_p, size]
    lib.argon2id_verify.restype = ctypes.c_int
    return lib


def gerar_hash(lib, senha):
    dados = senha.encode('utf-8')
    salt = secrets.token_bytes(SALT_BYTES)
    saida = ctypes.create_string_buffer(
        lib.argon2_encodedlen(ITERACOES, MEMORIA_KIB, PARALELISMO, SALT_BYTES, HASH_BYTES, ARGON2_ID))
    resultado = lib.argon2id_hash_encoded(ITERACOES, MEMORIA_KIB, PARALELISMO, dados, len(dados), salt, len(salt),
                                          HASH_BYTES, saida, len(saida))
    if resultado != ARGON2_OK:
        raise ErroInicializacao(f'Falha ao gerar o hash da senha (código Argon2 {resultado}).')
    codificado = saida.value
    if lib.argon2id_verify(codificado, dados, len(dados)) != ARGON2_OK:
        raise ErroInicializacao('O hash gerado não foi confirmado pela biblioteca Argon2.')
    return codificado.decode('ascii')


def ler_senha(da_entrada):
    if da_entrada:
        senha = sys.stdin.readline().rstrip('\r\n')
    else:
        senha = getpass.getpass('Senha do ADMIN: ')
        if getpass.getpass('Repita a senha: ') != senha:
            raise ErroInicializacao('As senhas não conferem.')
    if not senha:
        raise ErroInicializacao('A senha não pode ser vazia.')
    if '\0' in senha:
        raise ErroInicializacao('A senha não pode conter o caractere nulo.')
    return senha


def email_valido(email):
    # Mesma regra de validEmail em src/services/UsuarioService.cpp.
    arroba = email.find('@')
    return (0 < arroba < len(email) - 1 and email.count('@') == 1
            and not any(c in email for c in ESPACOS) and '\0' not in email)


def texto(valor, campo):
    if not valor.strip(ESPACOS) or '\0' in valor:
        raise ErroInicializacao(f'{campo} não pode ser vazio.')
    return valor


def migrations_padrao(banco):
    for candidato in (banco.parent.parent / 'migrations', banco.parent / 'migrations', ROOT / 'migrations'):
        if candidato.is_dir() and any(candidato.glob('*.sql')):
            return candidato
    raise ErroInicializacao('Pasta de migrations não encontrada; informe --migrations.')


def criar_banco(banco, migrations, academia, admin_nome, admin_email, senha_hash):
    arquivos = sorted(migrations.glob('*.sql'))
    if not arquivos:
        raise ErroInicializacao(f'Nenhuma migration em {migrations}.')
    banco.parent.mkdir(parents=True, exist_ok=True)
    try:
        # 'x' cria o arquivo de forma exclusiva: falha se ele surgir entre a checagem e a criação.
        with open(banco, 'x'):
            pass
    except FileExistsError as erro:
        raise ErroInicializacao(f'O banco já existe e não será alterado: {banco}') from erro
    try:
        with closing(sqlite3.connect(banco)) as db:
            for arquivo in arquivos:
                db.executescript(arquivo.read_text(encoding='utf-8'))
            db.execute('PRAGMA foreign_keys = ON')
            with db:
                perfil = db.execute("SELECT id FROM perfil WHERE nome = 'Administrador' AND ativo = 1").fetchone()
                if perfil is None:
                    raise ErroInicializacao('Perfil "Administrador" ausente: confira as migrations.')
                academia_id = db.execute('INSERT INTO academia (nome) VALUES (?)', (academia,)).lastrowid
                usuario_id = db.execute(
                    'INSERT INTO usuario (academia_id, perfil_id, nome, email, senha_hash) VALUES (?, ?, ?, ?, ?)',
                    (academia_id, perfil[0], admin_nome, admin_email, senha_hash)).lastrowid
            problemas = db.execute('PRAGMA foreign_key_check').fetchall()
            integridade = db.execute('PRAGMA integrity_check').fetchone()[0]
            if problemas or integridade != 'ok':
                raise ErroInicializacao(f'Banco inconsistente após a criação: {problemas or integridade}')
        return academia_id, usuario_id, [arquivo.name for arquivo in arquivos]
    except BaseException:
        banco.unlink(missing_ok=True)  # não deixa um banco pela metade
        raise


def main():
    parser = argparse.ArgumentParser(description='Cria um banco novo do TrainingHub com a primeira academia e o primeiro ADMIN.')
    parser.add_argument('--banco', default='data/traininghub.db', help='arquivo do banco a criar (padrão: %(default)s)')
    parser.add_argument('--migrations', help='pasta das migrations (padrão: procurada a partir do banco ou do repositório)')
    parser.add_argument('--argon2', required=True, help='caminho da libargon2.dll do pacote do TrainingHub')
    parser.add_argument('--academia', required=True, help='nome da academia')
    parser.add_argument('--admin-nome', required=True, help='nome do primeiro ADMIN')
    parser.add_argument('--admin-email', required=True, help='e-mail (login) do primeiro ADMIN')
    parser.add_argument('--senha-stdin', action='store_true', help='lê a senha da primeira linha da entrada padrão')
    args = parser.parse_args()

    try:
        banco = Path(args.banco).resolve()
        if banco.exists():
            raise ErroInicializacao(f'O banco já existe e não será alterado: {banco}')
        academia = texto(args.academia, 'O nome da academia')
        admin_nome = texto(args.admin_nome, 'O nome do ADMIN')
        if not email_valido(args.admin_email):
            raise ErroInicializacao('E-mail do ADMIN inválido.')
        migrations = Path(args.migrations).resolve() if args.migrations else migrations_padrao(banco)
        lib = carregar_argon2(args.argon2)
        senha_hash = gerar_hash(lib, ler_senha(args.senha_stdin))
        academia_id, usuario_id, aplicadas = criar_banco(banco, migrations, academia, admin_nome, args.admin_email,
                                                         senha_hash)
    except ErroInicializacao as erro:
        print(f'Erro: {erro}', file=sys.stderr)
        return 1
    print(f'Banco criado: {banco}')
    print(f'Migrations aplicadas ({len(aplicadas)}): {aplicadas[0]} … {aplicadas[-1]}')
    print(f'Academia {academia_id}: {academia}')
    print(f'ADMIN {usuario_id}: {admin_nome} <{args.admin_email}>')
    print(f'No login, use o código da academia {academia_id}, o e-mail e a senha informados.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
