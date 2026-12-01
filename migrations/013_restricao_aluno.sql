CREATE TABLE restricao_aluno (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    aluno_id INTEGER NOT NULL,
    categoria TEXT NOT NULL CHECK (categoria IN ('lesao', 'condicao', 'limitacao', 'outra')),
    descricao TEXT NOT NULL CHECK (length(trim(descricao)) BETWEEN 1 AND 1000),
    grupo_muscular TEXT CHECK (grupo_muscular IS NULL OR grupo_muscular IN (
        'Peitoral', 'Costas', 'Ombros', 'Bíceps', 'Tríceps', 'Antebraços',
        'Abdômen', 'Quadríceps', 'Posteriores de coxa', 'Glúteos', 'Panturrilhas'
    )),
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    atualizado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (aluno_id) REFERENCES aluno(id) ON DELETE RESTRICT ON UPDATE RESTRICT
);

CREATE INDEX idx_restricao_aluno_aluno_ativo ON restricao_aluno(aluno_id, ativo);
