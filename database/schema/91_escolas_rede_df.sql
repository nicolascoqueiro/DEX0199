-- =====================================================================
-- 91 - Escolas da Rede Mais Ciencia nas Escolas Publicas do DF (v4)
-- Fonte: acao de extensao UnB PJ1113-2026 (dados institucionais publicos).
-- INSERT OR IGNORE: reaplicavel na migracao sem duplicar.
-- codigo_inep fica NULL ate ser conferido com o Censo Escolar.
-- =====================================================================

INSERT OR IGNORE INTO escola (uuid, nome, codigo, tipo, regiao_administrativa) VALUES
    ('escola-unb-darcy',      'UnB - Campus Darcy Ribeiro',                                   'UNB-DARCY',  'universidade', 'Plano Piloto'),
    ('escola-ced02-braz',     'Centro Educacional 02 de Brazlândia',                          'CED02-BRAZ', 'escola',       'Brazlândia'),
    ('escola-cef26-cei',      'Centro de Ensino Fundamental 26 de Ceilândia',                 'CEF26-CEI',  'escola',       'Ceilândia'),
    ('escola-cef-tamandua',   'Centro de Ensino Fundamental Tamanduá',                        'CEF-TAMAND', 'escola',       'Gama'),
    ('escola-cef-pontealta',  'Centro de Ensino Fundamental Ponte Alta do Baixo',             'CEF-PABAIX', 'escola',       'Gama'),
    ('escola-ced-vargem',     'Centro Educacional Vargem Bonita',                             'CED-VBONIT', 'escola',       'Núcleo Bandeirante'),
    ('escola-cef306n',        'Centro de Ensino Fundamental 306 Norte',                       'CEF306N',    'escola',       'Plano Piloto'),
    ('escola-cef104n',        'Centro de Ensino Fundamental 104 Norte',                       'CEF104N',    'escola',       'Plano Piloto'),
    ('escola-ced-gisno',      'Centro Educacional Gisno',                                     'CED-GISNO',  'escola',       'Plano Piloto'),
    ('escola-cef102n',        'Centro de Ensino Fundamental 102 Norte',                       'CEF102N',    'escola',       'Plano Piloto'),
    ('escola-cef201-sm',      'Centro de Ensino Fundamental 201 de Santa Maria',              'CEF201-SM',  'escola',       'Santa Maria'),
    ('escola-cef12-tag',      'Centro de Ensino Fundamental 12 de Taguatinga',                'CEF12-TAG',  'escola',       'Taguatinga'),
    ('escola-cef14-tag',      'Centro de Ensino Fundamental 14 de Taguatinga',                'CEF14-TAG',  'escola',       'Taguatinga'),
    ('escola-cef16-tag',      'Centro de Ensino Fundamental 16 de Taguatinga',                'CEF16-TAG',  'escola',       'Taguatinga'),
    ('escola-cef17-tag',      'Centro de Ensino Fundamental 17 de Taguatinga',                'CEF17-TAG',  'escola',       'Taguatinga'),
    ('escola-ebil-tag',       'Escola Bilíngue Libras e Português Escrito de Taguatinga',     'EBIL-TAG',   'escola',       'Taguatinga');
