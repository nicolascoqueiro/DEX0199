-- =====================================================================
-- Kit Basico de Robotica e Eletronica (GE1) - Rede Mais Ciencia DF
-- Fonte: planilha "Conteudo detalhado do kit Basico" (julho/2026).
-- Aplicavel de forma isolada (--sem-demo --kit-ge1) OU junto com demo.sql.
-- Apenas dados tecnicos: nenhum dado pessoal. Valores em centavos (aprox., R$).
-- "nome" e curto para caber no display da CYD; detalhes em especificacao.
-- Itens por quantidade recebem codigo GE1-* (ou DEX-CX-*) para etiquetar o pote/caixa.
-- =====================================================================

-- Garante os 5 tipos compartilhados com demo.sql quando executado sem demo
INSERT OR IGNORE INTO item_tipo (uuid, nome, codigo, controla_quantidade, permite_casa,
                                 qntd_total, qntd_disponivel, atualizado_em) VALUES
    ('tipo-arduino-uno', 'Arduino Uno',        NULL,          0, 1,   0,   0, datetime('now','localtime')),
    ('tipo-protoboard',  'Protoboard 830 pts', NULL,          0, 1,   0,   0, datetime('now','localtime')),
    ('tipo-multimetro',  'Multimetro',         NULL,          0, 0,   0,   0, datetime('now','localtime')),
    ('tipo-jumpers',     'Jumpers (unid.)',    'DEX-CX-JUMP', 1, 1, 120, 120, datetime('now','localtime')),
    ('tipo-resistores',  'Resistores (unid.)', 'DEX-CX-RES',  1, 1, 300, 300, datetime('now','localtime'));

-- Completa metadados v4 nos tipos compartilhados (inclui ESP32 se demo.sql rodou)
UPDATE item_tipo SET grupo_ge = 'GE1', natureza = 'permanente',
    especificacao = 'Placa Arduino Uno R3 compativel - ATmega328',
    url_referencia = 'https://pt.wikiversity.org/wiki/Placa_Arduino_Uno_R3_ATmega328_SMD',
    valor_unitario_centavos = 3400
WHERE uuid = 'tipo-arduino-uno';
UPDATE item_tipo SET grupo_ge = 'GE1', natureza = 'permanente',
    especificacao = 'Protoboard 830 pontos com barramentos de alimentacao',
    url_referencia = 'https://pt.wikiversity.org/wiki/Protoboard_830_pontos',
    valor_unitario_centavos = 950
WHERE uuid = 'tipo-protoboard';
UPDATE item_tipo SET grupo_ge = 'GE1', natureza = 'permanente',
    especificacao = 'Multimetro digital DT830B com bipe de continuidade',
    url_referencia = 'https://pt.wikiversity.org/wiki/Mult%C3%ADmetro_digital_DT830B',
    valor_unitario_centavos = 2204
WHERE uuid = 'tipo-multimetro';
UPDATE item_tipo SET grupo_ge = 'GE2', natureza = 'permanente' WHERE uuid = 'tipo-esp32';
UPDATE item_tipo SET grupo_ge = 'GE1', natureza = 'consumivel',
    especificacao = 'Cabos jumper (macho-macho, macho-femea, femea-femea)',
    url_referencia = 'https://pt.wikiversity.org/wiki/Cabos_jumper',
    valor_unitario_centavos = 23
WHERE uuid = 'tipo-jumpers';
UPDATE item_tipo SET grupo_ge = 'GE1', natureza = 'consumivel',
    especificacao = 'Sortimento de resistores 0,25 W - 1% - 30 valores (10 ohm a 1 Mohm)',
    url_referencia = 'https://pt.wikiversity.org/wiki/Sortimento_de_resistores_de_precis%C3%A3o_30_valores',
    valor_unitario_centavos = 5
WHERE uuid = 'tipo-resistores';

-- O kit em si (natureza = 'kit', rastreado por item individual com tag NFC)
INSERT OR IGNORE INTO item_tipo (uuid, nome, codigo, controla_quantidade, permite_casa, qntd_total, qntd_disponivel,
                       atualizado_em, grupo_ge, natureza, especificacao, valor_unitario_centavos) VALUES
    ('tipo-kit-ge1', 'Kit Robotica GE1', NULL, 0, 0, 0, 0, datetime('now','localtime'), 'GE1', 'kit',
     'Kit Basico de Robotica e Eletronica (3 caixas) - Rede Mais Ciencia DF', 109077);

-- Componentes controlados por quantidade (potes das caixas 1, 2 e 3)
INSERT OR IGNORE INTO item_tipo (uuid, nome, codigo, controla_quantidade, permite_casa, qntd_total, qntd_disponivel,
                       atualizado_em, grupo_ge, natureza, especificacao, url_referencia, valor_unitario_centavos) VALUES
    ('ge1-buzzer-ativo',   'Buzzer ativo 5V',      'GE1-BZ-ATV',  1, 1,   7,   7, datetime('now','localtime'), 'GE1', 'consumivel', 'Buzzer ativo 5 V - 12 mm, bipe continuo (oscilador interno)', 'https://pt.wikiversity.org/wiki/Buzzer_ativo_5_V_12_mm', 48),
    ('ge1-buzzer-mod',     'Modulo buzzer pass.',  'GE1-BZ-MOD',  1, 1,   2,   2, datetime('now','localtime'), 'GE1', 'consumivel', 'Modulo buzzer passivo 5 V', 'https://pt.wikiversity.org/wiki/M%C3%B3dulo_buzzer_passivo_5_V', 499),
    ('ge1-buzzer-pass',    'Buzzer passivo 5V',    'GE1-BZ-PAS',  1, 1,   2,   2, datetime('now','localtime'), 'GE1', 'consumivel', 'Buzzer passivo 5 V', 'https://pt.wikiversity.org/wiki/Buzzer_passivo_5_V', 299),
    ('ge1-cap-100n',       'Capacitor 100nF',      'GE1-C-100N',  1, 1,  15,  15, datetime('now','localtime'), 'GE1', 'consumivel', 'Capacitor ceramico disco 100 nF (104) - 50 V', 'https://pt.wikiversity.org/wiki/Capacitor_cer%C3%A2mico_disco_100_nF_50_V', 19),
    ('ge1-cap-470u',       'Capacitor 470uF',      'GE1-C-470U',  1, 1,  15,  15, datetime('now','localtime'), 'GE1', 'consumivel', 'Capacitor eletrolitico 470 uF - 25 V', 'https://pt.wikiversity.org/wiki/Capacitor_eletrol%C3%ADtico_470_uF_25_V', 50),
    ('ge1-cap-10u',        'Capacitor 10uF',       'GE1-C-10U',   1, 1,  15,  15, datetime('now','localtime'), 'GE1', 'consumivel', 'Capacitor eletrolitico radial 10 uF - 50 V - 105 C', 'https://pt.wikiversity.org/wiki/Capacitor_eletrol%C3%ADtico_radial_10_uF_50_V_105_C', 27),
    ('ge1-cap-100u',       'Capacitor 100uF',      'GE1-C-100U',  1, 1,  15,  15, datetime('now','localtime'), 'GE1', 'consumivel', 'Capacitor eletrolitico radial 100 uF - 50 V - 85 C', 'https://pt.wikiversity.org/wiki/Capacitor_eletrol%C3%ADtico_radial_100_uF_50_V_85_C', 34),
    ('ge1-ne555',          'CI NE555',             'GE1-NE555',   1, 1,  10,  10, datetime('now','localtime'), 'GE1', 'consumivel', 'CI temporizador NE555 (= LM555 = CA555) - DIP-8', 'https://pt.wikiversity.org/wiki/CI_temporizador_NE555_DIP-8', 56),
    ('ge1-1n4007',         'Diodo 1N4007',         'GE1-1N4007',  1, 1,  30,  30, datetime('now','localtime'), 'GE1', 'consumivel', 'Diodo retificador 1N4007 - DO-41 - 1 A, 1000 V', 'https://pt.wikiversity.org/wiki/Diodo_retificador_1N4007', 9),
    ('ge1-led-rgb',        'LED RGB 5mm',          'GE1-LED-RGB', 1, 1,  10,  10, datetime('now','localtime'), 'GE1', 'consumivel', 'LED RGB 5 mm anodo comum - 4 pinos, difuso leitoso', 'https://pt.wikiversity.org/wiki/LED_RGB_5_mm_%C3%A2nodo_comum_difuso', 30),
    ('ge1-led-am',         'LED amarelo 5mm',      'GE1-LED-AM',  1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'LED amarelo 5 mm difuso', 'https://pt.wikiversity.org/wiki/LED_amarelo_5_mm_difuso', 8),
    ('ge1-led-az',         'LED azul 5mm',         'GE1-LED-AZ',  1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'LED azul 5 mm difuso', 'https://pt.wikiversity.org/wiki/LED_azul_5_mm_difuso', 8),
    ('ge1-led-br',         'LED branco 5mm',       'GE1-LED-BR',  1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'LED branco 5 mm alto brilho', 'https://pt.wikiversity.org/wiki/LED_branco_5_mm_alto_brilho', 8),
    ('ge1-led-vd',         'LED verde 5mm',        'GE1-LED-VD',  1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'LED verde 5 mm difuso', 'https://pt.wikiversity.org/wiki/LED_verde_5_mm_difuso', 3),
    ('ge1-led-vm',         'LED vermelho 5mm',     'GE1-LED-VM',  1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'LED vermelho 5 mm difuso', 'https://pt.wikiversity.org/wiki/LED_vermelho_5_mm_difuso', 3),
    ('ge1-push',           'Push button 6x6',      'GE1-PUSH',    1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'Chave tactil push button 6x6x5 mm - 4 pinos DIP', 'https://pt.wikiversity.org/wiki/Chave_t%C3%A1ctil_push_button_6x6x5_mm', 10),
    ('ge1-pot-10k',        'Potenciometro 10k',    'GE1-POT10K',  1, 1,  10,  10, datetime('now','localtime'), 'GE1', 'consumivel', 'Potenciometro linear rotativo 10 kohm - mini WH148, eixo L20', 'https://pt.wikiversity.org/wiki/Potenci%C3%B4metro_linear_10_kohm_WH148', 150),
    ('ge1-7805',           'Regulador 7805',       'GE1-7805',    1, 1,   4,   4, datetime('now','localtime'), 'GE1', 'consumivel', 'Regulador de tensao L7805CV - 5 V, 1 A - TO-220', 'https://pt.wikiversity.org/wiki/Regulador_de_tens%C3%A3o_L7805CV', 340),
    ('ge1-r-10k',          'Resistor 10k',         'GE1-R-10K',   1, 1,  15,  15, datetime('now','localtime'), 'GE1', 'consumivel', 'Resistor de carbono CR25 10 kohm - 0,25 W - 5%', 'https://pt.wikiversity.org/wiki/Resistor_de_carbono_CR25_10_kohm', 13),
    ('ge1-r-220',          'Resistor 220R',        'GE1-R-220',   1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'Resistor de carbono CR25 220 ohm - 0,25 W - 5%', 'https://pt.wikiversity.org/wiki/Resistor_de_carbono_CR25_220_ohm', 14),
    ('ge1-ldr',            'LDR GL5516',           'GE1-LDR',     1, 1,  10,  10, datetime('now','localtime'), 'GE1', 'consumivel', 'Fotorresistor LDR GL5516 - 5 mm', 'https://pt.wikiversity.org/wiki/Fotorresistor_LDR_GL5516', 50),
    ('ge1-hcsr04',         'Sensor HC-SR04',       'GE1-HCSR04',  1, 1,   4,   4, datetime('now','localtime'), 'GE1', 'consumivel', 'Sensor ultrassonico de distancia HC-SR04', 'https://pt.wikiversity.org/wiki/Sensor_ultrass%C3%B4nico_de_dist%C3%A2ncia_HC-SR04', 700),
    ('ge1-ntc-10k',        'Termistor NTC 10k',    'GE1-NTC10K',  1, 1,  20,  20, datetime('now','localtime'), 'GE1', 'consumivel', 'Termistor NTC 10 kohm MF52 - 3 mm', 'https://pt.wikiversity.org/wiki/Termistor_NTC_10_kohm_MF52', 67),
    ('ge1-bc547',          'Transistor BC547',     'GE1-BC547',   1, 1,  15,  15, datetime('now','localtime'), 'GE1', 'consumivel', 'Transistor bipolar NPN BC547 (BC547BBU) - TO-92', 'https://pt.wikiversity.org/wiki/Transistor_NPN_BC547', 24),
    ('ge1-bc557',          'Transistor BC557',     'GE1-BC557',   1, 1,  50,  50, datetime('now','localtime'), 'GE1', 'consumivel', 'Transistor bipolar PNP BC557 - TO-92', 'https://pt.wikiversity.org/wiki/Transistor_PNP_BC557', 14),
    ('ge1-trimpot',        'Trimpot 10k',          'GE1-TRIM10K', 1, 1,  10,  10, datetime('now','localtime'), 'GE1', 'consumivel', 'Trimpot multivoltas 10 kohm (103) - 3296W, 25 voltas', 'https://pt.wikiversity.org/wiki/Trimpot_multivoltas_10_kohm_3296W', 90),
    ('ge1-velcro',         'Abracadeira velcro',   'GE1-VELCRO',  1, 1,  30,  30, datetime('now','localtime'), 'GE1', 'consumivel', 'Abracadeira de velcro (fecho de contato) - nylon preto', 'https://pt.wikiversity.org/wiki/Abra%C3%A7adeira_de_velcro', 47),
    ('ge1-bat-9v',         'Bateria 9V',           'GE1-BAT9V',   1, 1,   4,   4, datetime('now','localtime'), 'GE1', 'consumivel', 'Bateria 9 V retangular 6F22', 'https://pt.wikiversity.org/wiki/Bateria_9_V_6F22', 242),
    ('ge1-pilha-aa',       'Pilha AA recarreg.',   'GE1-AA',      1, 1,  24,  24, datetime('now','localtime'), 'GE1', 'consumivel', 'Pilha recarregavel AA NiMH - 2700 mAh', 'https://pt.wikiversity.org/wiki/Pilha_recarreg%C3%A1vel_AA_NiMH', 957),
    ('ge1-clip-9v',        'Clip bateria 9V P4',   'GE1-CLIP9V',  1, 1,   4,   4, datetime('now','localtime'), 'GE1', 'consumivel', 'Clip de bateria 9 V com plugue P4', 'https://pt.wikiversity.org/wiki/Clip_de_bateria_9_V_com_plugue_P4', 296),
    ('ge1-nfc-ntag',       'Etiqueta NFC NTAG',    'GE1-NTAG',    1, 0,   4,   4, datetime('now','localtime'), 'GE1', 'consumivel', 'Etiqueta NFC NTAG regravavel - 13,56 MHz', 'https://pt.wikiversity.org/wiki/Etiqueta_NFC_NTAG_13.56_MHz', 72);

-- Ferramentas e acessorios rastreados individualmente (etiquetar com QR/NFC proprio)
INSERT OR IGNORE INTO item_tipo (uuid, nome, codigo, controla_quantidade, permite_casa, qntd_total, qntd_disponivel,
                       atualizado_em, grupo_ge, natureza, especificacao, url_referencia, valor_unitario_centavos) VALUES
    ('ge1-alicate-esd',    'Alicate corte ESD',    NULL, 0, 0, 0, 0, datetime('now','localtime'), 'GE7', 'permanente', 'Alicate de corte de precisao - dissipativo antiestatico (ESD)', 'https://pt.wikiversity.org/wiki/Alicate_de_corte_de_precis%C3%A3o_antiest%C3%A1tico', 900),
    ('ge1-jogo-alicates',  'Jogo 3 alicates',      NULL, 0, 0, 0, 0, datetime('now','localtime'), 'GE7', 'permanente', 'Jogo de 3 alicates: universal, bico e corte', 'https://pt.wikiversity.org/wiki/Jogo_de_3_alicates_universal_bico_e_corte', 2560),
    ('ge1-pinca-curva',    'Pinca curva ESD',      NULL, 0, 0, 0, 0, datetime('now','localtime'), 'GE7', 'permanente', 'Pinca de precisao curva antiestatica (ESD)', 'https://pt.wikiversity.org/wiki/Pin%C3%A7a_de_precis%C3%A3o_curva_antiest%C3%A1tica', 1231),
    ('ge1-pinca-reta',     'Pinca reta ESD',       NULL, 0, 0, 0, 0, datetime('now','localtime'), 'GE7', 'permanente', 'Pinca de precisao reta antiestatica (ESD)', 'https://pt.wikiversity.org/wiki/Pin%C3%A7a_de_precis%C3%A3o_reta_antiest%C3%A1tica', 1470),
    ('ge1-proto-400',      'Protoboard 400 pts',   NULL, 0, 1, 0, 0, datetime('now','localtime'), 'GE1', 'permanente', 'Protoboard 400 pontos', 'https://pt.wikiversity.org/wiki/Protoboard_400_pontos', 798),
    ('ge1-sup-2aa',        'Suporte 2xAA',         NULL, 0, 1, 0, 0, datetime('now','localtime'), 'GE1', 'permanente', 'Suporte para 2 pilhas AA - 3 V, tipo canoa', 'https://pt.wikiversity.org/wiki/Suporte_para_2_pilhas_AA', 224),
    ('ge1-sup-4aa-2x2',    'Suporte 4xAA 2x2',     NULL, 0, 1, 0, 0, datetime('now','localtime'), 'GE1', 'permanente', 'Suporte para 4 pilhas AA - 6 V, formato 2x2, com rabicho', 'https://pt.wikiversity.org/wiki/Suporte_para_4_pilhas_AA_2x2', 467),
    ('ge1-sup-4aa-4x1',    'Suporte 4xAA 4x1',     NULL, 0, 1, 0, 0, datetime('now','localtime'), 'GE1', 'permanente', 'Suporte para 4 pilhas AA - 6 V, formato 4x1 (em linha)', 'https://pt.wikiversity.org/wiki/Suporte_para_4_pilhas_AA_4x1', 373),
    ('ge1-sup-6aa',        'Suporte 6xAA',         NULL, 0, 1, 0, 0, datetime('now','localtime'), 'GE1', 'permanente', 'Suporte para 6 pilhas AA - 9 V, tipo canoa reforcado', 'https://pt.wikiversity.org/wiki/Suporte_para_6_pilhas_AA', 632),
    ('ge1-estojo-pilhas',  'Estojo porta-pilhas',  NULL, 0, 1, 0, 0, datetime('now','localtime'), 'GE8', 'permanente', 'Estojo porta-pilhas AA e AAA - transparente', 'https://pt.wikiversity.org/wiki/Estojo_porta-pilhas_AA_e_AAA', 530),
    ('ge1-caixa-30potes',  'Caixa 30 potes',       NULL, 0, 0, 0, 0, datetime('now','localtime'), 'GE8', 'permanente', 'Caixa organizadora de componentes - 30 potes (caixas 1 e 2)', 'https://pt.wikiversity.org/wiki/Caixa_organizadora_de_componentes_30_potes', 4300),
    ('ge1-caixa-ferram',   'Caixa ferramentas',    NULL, 0, 0, 0, 0, datetime('now','localtime'), 'GE8', 'permanente', 'Caixa de ferramentas 18,3" - polipropileno reforcado (caixa 3)', 'https://pt.wikiversity.org/wiki/Caixa_de_ferramentas_18.3_polegadas', 3871);

-- Composicao padrao (BOM) do kit, por caixa
INSERT OR IGNORE INTO kit_composicao (kit_tipo_id, componente_tipo_id, caixa, qtd_padrao)
SELECT k.id, t.id, c.caixa, c.qtd
FROM (SELECT id FROM item_tipo WHERE uuid = 'tipo-kit-ge1') k
JOIN (
    SELECT 'ge1-buzzer-ativo' AS uuid, '1' AS caixa, 7 AS qtd UNION ALL
    SELECT 'ge1-buzzer-mod', '1', 2 UNION ALL
    SELECT 'ge1-buzzer-pass', '1', 2 UNION ALL
    SELECT 'ge1-cap-100n', '1', 15 UNION ALL
    SELECT 'ge1-cap-470u', '1', 15 UNION ALL
    SELECT 'ge1-cap-10u', '1', 15 UNION ALL
    SELECT 'ge1-cap-100u', '1', 15 UNION ALL
    SELECT 'ge1-ne555', '1', 10 UNION ALL
    SELECT 'ge1-1n4007', '1', 30 UNION ALL
    SELECT 'ge1-led-rgb', '1', 10 UNION ALL
    SELECT 'ge1-led-am', '1', 50 UNION ALL
    SELECT 'ge1-led-az', '1', 50 UNION ALL
    SELECT 'ge1-led-br', '1', 50 UNION ALL
    SELECT 'ge1-led-vd', '1', 50 UNION ALL
    SELECT 'ge1-led-vm', '1', 50 UNION ALL
    SELECT 'ge1-push', '1', 50 UNION ALL
    SELECT 'ge1-pot-10k', '1', 10 UNION ALL
    SELECT 'ge1-7805', '1', 4 UNION ALL
    SELECT 'ge1-r-10k', '1', 15 UNION ALL
    SELECT 'ge1-r-220', '1', 50 UNION ALL
    SELECT 'ge1-ldr', '1', 10 UNION ALL
    SELECT 'ge1-hcsr04', '1', 4 UNION ALL
    SELECT 'ge1-ntc-10k', '1', 20 UNION ALL
    SELECT 'ge1-bc547', '1', 15 UNION ALL
    SELECT 'ge1-bc557', '1', 50 UNION ALL
    SELECT 'ge1-trimpot', '1', 10 UNION ALL
    SELECT 'ge1-caixa-30potes', '1', 1 UNION ALL
    SELECT 'tipo-resistores', '2', 300 UNION ALL
    SELECT 'ge1-caixa-30potes', '2', 1 UNION ALL
    SELECT 'ge1-velcro', '3', 30 UNION ALL
    SELECT 'ge1-alicate-esd', '3', 2 UNION ALL
    SELECT 'ge1-jogo-alicates', '3', 2 UNION ALL
    SELECT 'tipo-jumpers', '3', 120 UNION ALL
    SELECT 'ge1-caixa-ferram', '3', 1 UNION ALL
    SELECT 'ge1-estojo-pilhas', '3', 8 UNION ALL
    SELECT 'tipo-multimetro', '3', 1 UNION ALL
    SELECT 'ge1-bat-9v', '3', 4 UNION ALL
    SELECT 'ge1-pilha-aa', '3', 24 UNION ALL
    SELECT 'ge1-pinca-curva', '3', 2 UNION ALL
    SELECT 'ge1-pinca-reta', '3', 2 UNION ALL
    SELECT 'tipo-arduino-uno', '3', 5 UNION ALL
    SELECT 'ge1-proto-400', '3', 4 UNION ALL
    SELECT 'tipo-protoboard', '3', 4 UNION ALL
    SELECT 'ge1-sup-2aa', '3', 6 UNION ALL
    SELECT 'ge1-sup-4aa-2x2', '3', 1 UNION ALL
    SELECT 'ge1-sup-4aa-4x1', '3', 6 UNION ALL
    SELECT 'ge1-sup-6aa', '3', 2 UNION ALL
    SELECT 'ge1-clip-9v', '3', 4 UNION ALL
    SELECT 'ge1-nfc-ntag', '1,2,3', 4
) c
JOIN item_tipo t ON t.uuid = c.uuid;
