CREATE TABLE recomendacao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    aluno_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'RASCUNHO' CHECK (status IN ('RASCUNHO', 'APROVADA', 'REJEITADA')),
    dias_por_semana INTEGER NOT NULL CHECK (
        typeof(dias_por_semana) = 'integer' AND dias_por_semana BETWEEN 1 AND 6
    ),
    exercicios_por_dia INTEGER NOT NULL CHECK (
        typeof(exercicios_por_dia) = 'integer' AND exercicios_por_dia BETWEEN 1 AND 10
    ),
    grupos_alvo TEXT NOT NULL CHECK (typeof(grupos_alvo) = 'text' AND length(grupos_alvo) > 0),
    pontuacao INTEGER NOT NULL CHECK (typeof(pontuacao) = 'integer'),
    combinacoes_avaliadas INTEGER NOT NULL CHECK (
        typeof(combinacoes_avaliadas) = 'integer' AND combinacoes_avaliadas >= 0
    ),
    criado_por_usuario_id INTEGER NOT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decidido_por_usuario_id INTEGER,
    decidido_em DATETIME,
    motivo_rejeicao TEXT CHECK (motivo_rejeicao IS NULL OR (
        typeof(motivo_rejeicao) = 'text' AND instr(motivo_rejeicao, char(0)) = 0
        AND length(motivo_rejeicao) <= 1000
        AND length(trim(motivo_rejeicao, char(9, 10, 11, 12, 13, 32))) > 0
    )),
    treino_id INTEGER UNIQUE,
    CHECK (
        (status = 'RASCUNHO' AND decidido_por_usuario_id IS NULL AND decidido_em IS NULL
            AND motivo_rejeicao IS NULL AND treino_id IS NULL)
        OR (status = 'APROVADA' AND decidido_por_usuario_id IS NOT NULL AND decidido_em IS NOT NULL
            AND motivo_rejeicao IS NULL AND treino_id IS NOT NULL)
        OR (status = 'REJEITADA' AND decidido_por_usuario_id IS NOT NULL AND decidido_em IS NOT NULL
            AND treino_id IS NULL)
    ),
    FOREIGN KEY (aluno_id) REFERENCES aluno(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (criado_por_usuario_id) REFERENCES usuario(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (decidido_por_usuario_id) REFERENCES usuario(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (treino_id) REFERENCES treino(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

CREATE INDEX idx_recomendacao_aluno_status ON recomendacao(aluno_id, status);

-- ordem = dia * 100 + posicao (TH-52): dia de 1 a 6, posicao de 1 a 99.
CREATE TABLE recomendacao_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recomendacao_id INTEGER NOT NULL,
    exercicio_id INTEGER NOT NULL,
    series INTEGER NOT NULL CHECK (typeof(series) = 'integer' AND series > 0),
    repeticoes INTEGER NOT NULL CHECK (typeof(repeticoes) = 'integer' AND repeticoes > 0),
    descanso_segundos INTEGER CHECK (descanso_segundos IS NULL OR
        (typeof(descanso_segundos) = 'integer' AND descanso_segundos >= 0)),
    ordem INTEGER NOT NULL CHECK (
        typeof(ordem) = 'integer' AND ordem / 100 BETWEEN 1 AND 6 AND ordem % 100 >= 1
    ),
    UNIQUE (recomendacao_id, ordem),
    UNIQUE (recomendacao_id, exercicio_id),
    FOREIGN KEY (recomendacao_id) REFERENCES recomendacao(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
    FOREIGN KEY (exercicio_id) REFERENCES exercicio(id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
);

CREATE INDEX idx_recomendacao_item_exercicio_id ON recomendacao_item(exercicio_id);
