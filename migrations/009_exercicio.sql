CREATE TABLE exercicio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    academia_id INTEGER NOT NULL,
    nome TEXT NOT NULL,
    descricao TEXT,
    grupo_muscular TEXT NOT NULL CHECK (
        grupo_muscular IN (
            'Peitoral', 'Costas', 'Ombros', 'Bíceps', 'Tríceps', 'Antebraços',
            'Abdômen', 'Quadríceps', 'Posteriores de coxa', 'Glúteos', 'Panturrilhas'
        )
    ),
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (academia_id, nome),
    FOREIGN KEY (academia_id) REFERENCES academia(id)
        ON DELETE RESTRICT
        ON UPDATE RESTRICT
);
