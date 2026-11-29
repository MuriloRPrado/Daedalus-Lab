-- Tabela do chat de cada pesquisa (tela do Daedalus Lab). Rode uma vez no banco já existente.
CREATE TABLE IF NOT EXISTS chat_pesquisa (
    id_chat      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    id_projeto   INTEGER NOT NULL REFERENCES projeto (id_projeto),
    ds_papel     VARCHAR(20) NOT NULL CHECK (ds_papel IN ('usuario', 'assistente')),
    ds_mensagem  TEXT NOT NULL,
    dt_criacao   TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_chat_pesquisa_projeto ON chat_pesquisa (id_projeto, id_chat);
