CREATE TABLE aluno_treino (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    aluno_id INTEGER NOT NULL,
    treino_id INTEGER NOT NULL,
    atribuido_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (aluno_id) REFERENCES aluno(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (treino_id) REFERENCES treino(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    UNIQUE (aluno_id)
);

CREATE INDEX idx_aluno_treino_treino_id ON aluno_treino(treino_id);
