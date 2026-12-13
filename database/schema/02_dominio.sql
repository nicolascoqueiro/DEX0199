-- =====================================================================
-- 02 - Dominio: tipos de item, itens fisicos e usuarios
-- =====================================================================

-- Tipos de item (categoria). Dois modos de controle:
--   controla_quantidade = 0 -> cada unidade e um item_fisico com tag NFC/QR propria
--   controla_quantidade = 1 -> controle por quantidade (ex.: caixa de resistores),
--                              identificada pelo "codigo" (QR/NFC colado na caixa)
CREATE TABLE item_tipo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT UNIQUE NOT NULL,
    nome TEXT NOT NULL CHECK (trim(nome) <> ''),
    codigo TEXT COLLATE NOCASE CHECK (codigo IS NULL OR trim(codigo) <> ''),
    controla_quantidade INTEGER NOT NULL DEFAULT 0 CHECK (controla_quantidade IN (0,1)),
    permite_casa INTEGER NOT NULL DEFAULT 1 CHECK (permite_casa IN (0,1)),
    qntd_total INTEGER NOT NULL DEFAULT 0 CHECK (qntd_total >= 0),
    qntd_disponivel INTEGER NOT NULL DEFAULT 0 CHECK (qntd_disponivel >= 0),
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    atualizado_em TEXT NOT NULL,
    -- v4: taxonomia e metadados da Rede Mais Ciencia
    grupo_ge TEXT CHECK (grupo_ge IS NULL OR grupo_ge IN
        ('GE1','GE2','GE3','GE4','GE5','GE6','GE7','GE8','GE9')),
    natureza TEXT NOT NULL DEFAULT 'permanente'
        CHECK (natureza IN ('permanente','consumivel','kit')),
    especificacao TEXT,                   -- nome tecnico completo (painel); "nome" fica curto p/ CYD
    url_referencia TEXT,                  -- guia pedagogico (ex.: pt.wikiversity.org/wiki/...)
    valor_unitario_centavos INTEGER CHECK (valor_unitario_centavos IS NULL OR valor_unitario_centavos >= 0),
    UNIQUE (escola_id, codigo),
    CHECK (qntd_disponivel <= qntd_total),
    CHECK (controla_quantidade = 0 OR (codigo IS NOT NULL AND trim(codigo) <> ''))
);

-- Itens fisicos individualmente rastreaveis (tag NFC e/ou QR unico)
CREATE TABLE item_fisico (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT UNIQUE NOT NULL,
    item_tipo_id INTEGER NOT NULL REFERENCES item_tipo(id),
    rotulo TEXT NOT NULL CHECK (trim(rotulo) <> ''),  -- ex.: "Arduino Uno #3"
    tag_nfc TEXT UNIQUE COLLATE NOCASE CHECK (tag_nfc IS NULL OR trim(tag_nfc) <> ''),
    qr_code TEXT UNIQUE COLLATE NOCASE CHECK (qr_code IS NULL OR trim(qr_code) <> ''),
    estado TEXT NOT NULL DEFAULT 'disponivel'
        CHECK (estado IN ('disponivel','emprestado','manutencao','perdido','removido','removido_pendente')),
    observacao TEXT,
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    criado_em TEXT NOT NULL,
    atualizado_em TEXT NOT NULL,
    -- v4: patrimonio e hierarquia Kit/Caixa -> conteudo
    numero_patrimonio TEXT UNIQUE COLLATE NOCASE
        CHECK (numero_patrimonio IS NULL OR trim(numero_patrimonio) <> ''),
    container_id INTEGER REFERENCES item_fisico(id),  -- caixa/kit onde o item e guardado
    CHECK (tag_nfc IS NOT NULL OR qr_code IS NOT NULL),
    CHECK (container_id IS NULL OR container_id <> id)
);

-- Usuarios (docentes, monitores e administradores) - alunos nao possuem cracha proprio
CREATE TABLE usuario (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT UNIQUE NOT NULL,
    nome TEXT NOT NULL CHECK (trim(nome) <> ''),
    tipo TEXT NOT NULL CHECK (tipo IN ('docente','monitor','admin')),
    tag_nfc TEXT UNIQUE NOT NULL COLLATE NOCASE CHECK (trim(tag_nfc) <> ''),
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    criado_em TEXT NOT NULL,
    -- v4: 1 = usuario itinerante da rede (ex.: bolsista UnB) aceito em qualquer escola;
    --     escola_id continua indicando a escola de origem/lotacao.
    rede INTEGER NOT NULL DEFAULT 0 CHECK (rede IN (0,1))
);
