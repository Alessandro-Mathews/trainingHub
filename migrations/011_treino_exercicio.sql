CREATE TABLE treino_exercicio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    treino_id INTEGER NOT NULL,
    exercicio_id INTEGER NOT NULL,
    series INTEGER NOT NULL CHECK (typeof(series) = 'integer' AND series > 0),
    repeticoes INTEGER NOT NULL CHECK (typeof(repeticoes) = 'integer' AND repeticoes > 0),
    descanso_segundos INTEGER CHECK (descanso_segundos IS NULL OR
        (typeof(descanso_segundos) = 'integer' AND descanso_segundos >= 0)),
    ordem INTEGER NOT NULL CHECK (typeof(ordem) = 'integer' AND ordem > 0),
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (treino_id, ordem),
    UNIQUE (treino_id, exercicio_id),
    FOREIGN KEY (treino_id) REFERENCES treino(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (exercicio_id) REFERENCES exercicio(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

CREATE INDEX idx_treino_exercicio_exercicio_id ON treino_exercicio(exercicio_id);
