CREATE TABLE restricao_aluno (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    aluno_id INTEGER NOT NULL,
    categoria TEXT NOT NULL CHECK (categoria IN ('lesao', 'condicao', 'limitacao', 'outra')),
    grupo_muscular TEXT NOT NULL CHECK (
        grupo_muscular IN (
            'Peitoral', 'Costas', 'Ombros', 'Bíceps', 'Tríceps', 'Antebraços',
            'Abdômen', 'Quadríceps', 'Posteriores de coxa', 'Glúteos', 'Panturrilhas'
        )
    ),
    descricao TEXT CHECK (descricao IS NULL OR (
        typeof(descricao) = 'text' AND instr(descricao, char(0)) = 0
        AND length(descricao) <= 1000
        AND length(trim(descricao, char(9, 10, 11, 12, 13, 32))) > 0
    )),
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    criado_por_usuario_id INTEGER NOT NULL,
    atualizado_por_usuario_id INTEGER NOT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (aluno_id) REFERENCES aluno(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (criado_por_usuario_id) REFERENCES usuario(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (atualizado_por_usuario_id) REFERENCES usuario(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

CREATE INDEX idx_restricao_aluno_filtro ON restricao_aluno(aluno_id, ativo, grupo_muscular);
