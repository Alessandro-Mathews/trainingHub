CREATE TABLE treino (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    academia_id INTEGER NOT NULL,
    nome TEXT NOT NULL,
    descricao TEXT,
    responsavel_instrutor_id INTEGER,
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (academia_id) REFERENCES academia(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (responsavel_instrutor_id) REFERENCES instrutor(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

CREATE INDEX idx_treino_academia_id ON treino(academia_id);
CREATE INDEX idx_treino_responsavel_instrutor_id ON treino(responsavel_instrutor_id);
