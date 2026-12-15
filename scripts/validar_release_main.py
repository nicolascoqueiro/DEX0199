#!/usr/bin/env python3
"""Gate Automatizado de Validacao Pre-Merge (dev -> main) — Projeto DEX0199 v2.0.

Executa 6 baterias rigorosas de auditoria tecnica sem dependencias externas:
  [GATE 1] Politica Zero Emojis e Padronizacao Tecnica de Linguagem
  [GATE 2] Integridade de Links, Imagens PNG (IHDR) e Ausencia de Orfaos
  [GATE 3] Coerencia Cruzada: Firmware <-> Hardware <-> 3D <-> Kit GE1 (1 Escola)
  [GATE 4] Testes Automatizados do Servidor, API, Seguranca e SQLite v4
  [GATE 5] Auditoria Geometrica 3D, Optica, Estatica e Sincronia OpenSCAD
  [GATE 6] Higiene de Repositorio, Marcadores de Conflito e Seguranca

Uso:
  python -B scripts/validar_release_main.py
  python -B scripts/validar_release_main.py --strict-git
"""

import argparse
import os
import re
import struct
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TEXT_EXTS = {
    ".md", ".py", ".ino", ".h", ".cpp", ".c", ".sql", ".js",
    ".html", ".css", ".svg", ".puml", ".scad", ".json", ".csv",
}
IGNORE_DIRS = {".git", "__pycache__", ".vscode", "node_modules"}

# Faixas Unicode de emojis, simbolos pictograficos e variation selectors
EMOJI_RE = re.compile(
    r"[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0000FE0F\U0000200D]"
)

# Expressoes informais/amadoras proibidas em documentacao tecnica (.md)
AMATEUR_PATTERNS = [
    (r"!!+", "Pontuacao excessiva (multiplas exclamacoes)"),
    (r"\bdica de ouro\b", "Expressao coloquial ('dica de ouro')"),
    (r"\bmini-vulc[aã]o\b", "Metafora informal ('mini-vulcao')"),
    (r"\bguia de sobreviv[eê]ncia\b", "Titulo informal ('guia de sobrevivencia')"),
    (r"\bteste de fogo\b", "Expressao coloquial ('teste de fogo')"),
    (r"\bbaratinh[oa]\b", "Termo coloquial ('baratinho')"),
    (r"\bsoltinha?s?\b", "Termo coloquial ('soltinho/a')"),
    (r"\brapidinh[oa]\b", "Termo coloquial ('rapidinho')"),
    (r"\btudo bem!\b", "Expressao coloquial ('tudo bem!')"),
    (r"\bdar clique\b", "Expressao coloquial ('dar clique')"),
    (r"\bgrita\b", "Metafora coloquial ('grita')"),
    (r"\bouvido\b", "Metafora coloquial ('ouvido')"),
    (r"\bfica super\b", "Expressao coloquial ('fica super')"),
    (r"\b18 escolas\b", "Escopo inconsistente ('18 escolas')"),
    (r"\b18 totens\b", "Escopo de lote inconsistente ('18 totens')"),
    (r"\blote de 18\b", "Escopo de lote inconsistente ('lote de 18')"),
]

failures = []
warnings = []


def check(cond, title, detail=""):
    tag = "PASS" if cond else "FAIL"
    msg = f"  [{tag}] {title}" + (f" -> {detail}" if detail else "")
    print(msg)
    if not cond:
        failures.append(f"{title}" + (f" ({detail})" if detail else ""))


def iter_repo_files(exts=None):
    for root, dirs, files in os.walk(RAIZ):
        dirs[:] = sorted(d for d in dirs if d not in IGNORE_DIRS)
        for fn in sorted(files):
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, RAIZ).replace("\\", "/")
            if exts is not None:
                if os.path.splitext(fn)[1].lower() not in exts:
                    continue
            yield rel, full


def gate_1_texto_e_emojis():
    print("\n[GATE 1/6] POLITICA ZERO EMOJIS E PADRONIZACAO TECNICA DE LINGUAGEM")
    emoji_hits = []
    for rel, full in iter_repo_files(TEXT_EXTS):
        if rel == "scripts/validar_release_main.py":
            continue
        txt = open(full, "r", encoding="utf-8", errors="ignore").read()
        for ln, line in enumerate(txt.splitlines(), 1):
            found = EMOJI_RE.findall(line)
            if found:
                codes = ",".join(hex(ord(c)) for c in sorted(set(found)))
                emoji_hits.append(f"{rel}:L{ln} [{codes}]")
    check(
        len(emoji_hits) == 0,
        "Zero emojis Unicode em todo o repositorio",
        "0 ocorrencias" if not emoji_hits else f"{len(emoji_hits)} ocorrencias: " + "; ".join(emoji_hits[:8]),
    )

    bom_hits = []
    for rel, full in iter_repo_files({".md"}):
        raw = open(full, "rb").read()
        if raw.startswith(b"\xef\xbb\xbf"):
            bom_hits.append(rel)
    check(
        len(bom_hits) == 0,
        "Ausencia de UTF-8 BOM em arquivos Markdown",
        "0 ocorrencias" if not bom_hits else ", ".join(bom_hits),
    )

    amateur_hits = []
    exclam_hits = []
    for rel, full in iter_repo_files({".md"}):
        txt = open(full, "r", encoding="utf-8", errors="ignore").read()
        in_fence = False
        for ln, line in enumerate(txt.splitlines(), 1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            for pat, reason in AMATEUR_PATTERNS:
                if re.search(pat, line, re.IGNORECASE):
                    amateur_hits.append(f"{rel}:L{ln} ({reason})")
            if not in_fence:
                # Remove inline code spans, image markdown ![...](...) e GitHub alerts > [!NOTE|TIP|CAUTION|IMPORTANT|WARNING]
                stripped = re.sub(r"`[^`]*`", "", line)
                stripped = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", stripped)
                stripped = re.sub(r"^\s*>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*$", "", stripped)
                if "!" in stripped:
                    exclam_hits.append(f"{rel}:L{ln}")
    check(
        len(amateur_hits) == 0,
        "Linguagem tecnica e escopo padronizado em todos os arquivos Markdown",
        "0 apontamentos" if not amateur_hits else f"{len(amateur_hits)} apontamentos: " + "; ".join(amateur_hits[:8]),
    )
    check(
        len(exclam_hits) == 0,
        "Ausencia de pontos de exclamacao em prosa tecnica Markdown",
        "0 ocorrencias" if not exclam_hits else f"{len(exclam_hits)} ocorrencias: " + "; ".join(exclam_hits[:8]),
    )


def read_png_dims(path):
    with open(path, "rb") as f:
        hdr = f.read(24)
    if len(hdr) < 24 or hdr[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", hdr[16:24])
    return (w, h)


def gate_2_links_e_imagens():
    print("\n[GATE 2/6] INTEGRIDADE DE LINKS MARKDOWN, IMAGENS PNG E AUSENCIA DE ORFAOS")
    broken_links = []
    total_links = 0
    referenced_montagem = set()

    for rel, full in iter_repo_files({".md"}):
        base = os.path.dirname(full)
        txt = open(full, "r", encoding="utf-8", errors="ignore").read()
        # Remove blocos de codigo cercados para evitar falsos positivos
        clean = re.sub(r"```[\s\S]*?```", "", txt)
        for m in re.finditer(r"!?\[[^\]]*\]\(([^)#\s]+)(?:#[^)]*)?\)", clean):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:", "file://")):
                continue
            total_links += 1
            resolved = os.path.normpath(os.path.join(base, target))
            if not os.path.exists(resolved):
                broken_links.append(f"{rel} -> {target}")
            else:
                rrel = os.path.relpath(resolved, RAIZ).replace("\\", "/")
                if rrel.startswith("docs/hardware/img/montagem/"):
                    referenced_montagem.add(os.path.basename(rrel))

    check(
        len(broken_links) == 0,
        f"Todos os links relativos em arquivos Markdown ({total_links} verificados)",
        "0 links quebrados" if not broken_links else "; ".join(broken_links[:8]),
    )

    mont_dir = os.path.join(RAIZ, "docs", "hardware", "img", "montagem")
    png_files = sorted(f for f in os.listdir(mont_dir) if f.lower().endswith(".png")) if os.path.isdir(mont_dir) else []
    bad_pngs = []
    low_res = []
    for fn in png_files:
        dims = read_png_dims(os.path.join(mont_dir, fn))
        if dims is None:
            bad_pngs.append(fn)
        elif dims[0] < 2000:
            low_res.append(f"{fn} ({dims[0]}x{dims[1]})")

    check(
        len(png_files) >= 16 and len(bad_pngs) == 0 and len(low_res) == 0,
        f"Pranchas tecnicas PNG de alta resolucao em docs/hardware/img/montagem/ ({len(png_files)} arquivos)",
        "Todas validas >= 2000 px" if (not bad_pngs and not low_res and len(png_files) >= 16)
        else f"qtd={len(png_files)} invalidas={bad_pngs} baixa_res={low_res}",
    )

    orphans = sorted(set(png_files) - referenced_montagem)
    check(
        len(orphans) == 0,
        "Ausencia de imagens orfas em docs/hardware/img/montagem/",
        "100% referenciadas na documentacao" if not orphans else f"Orfas: {orphans}",
    )


def gate_3_coerencia_cruzada():
    print("\n[GATE 3/6] COERENCIA CRUZADA: FIRMWARE <-> HARDWARE <-> KIT GE1 (1 ESCOLA)")

    def read_rel(p):
        return open(os.path.join(RAIZ, p), "r", encoding="utf-8").read()

    cyd_cfg = read_rel("firmware-cyd/config.h")
    cyd_ino = read_rel("firmware-cyd/firmware-cyd.ino")
    cyd_setup = read_rel("firmware-cyd/User_Setup.h")
    s3_pins = read_rel("firmware-s3/camera_pins.h")
    s3_cfg = read_rel("firmware-s3/config.h")
    s3_ino = read_rel("firmware-s3/firmware-s3.ino")
    hw_readme = read_rel("docs/hardware/README.md")
    hw_guia = read_rel("docs/hardware/GUIA_MONTAGEM_FISICA.md")
    uml_readme = read_rel("docs/casos-de-uso/uml/README.md")
    uml_05 = read_rel("docs/casos-de-uso/uml/05_painel_web.puml")
    uml_03 = read_rel("docs/casos-de-uso/uml/03_aula.puml")
    svg_3d = read_rel("docs/hardware/img/desenho_tecnico_3d.svg")
    kit_sql = read_rel("database/seeds/kit_ge1.sql")
    plano = read_rel("docs/plano-execucao.md")
    root_readme = read_rel("README.md")
    cyd_readme = read_rel("firmware-cyd/README.md")

    # 1. Pinos criticos nos firmwares
    pin_checks = [
        ("#define USE_HSPI_PORT" in cyd_setup, "User_Setup.h define USE_HSPI_PORT"),
        (bool(re.search(r"#define\s+I2C_SDA\s+27\b", cyd_cfg)), "CYD config.h define I2C_SDA = 27"),
        (bool(re.search(r"#define\s+I2C_SCL\s+22\b", cyd_cfg)), "CYD config.h define I2C_SCL = 22"),
        (bool(re.search(r"#define\s+S3_UART_RX_PIN\s+35\b", cyd_cfg)), "CYD config.h define S3_UART_RX_PIN = 35"),
        (bool(re.search(r"#define\s+SPEAKER_PIN\s+26\b", cyd_cfg)), "CYD config.h define SPEAKER_PIN = 26"),
        (bool(re.search(r"#define\s+S3_UART_TX_PIN\s+1\b", s3_pins)), "S3 camera_pins.h define S3_UART_TX_PIN = 1 (EYE/Freenove)"),
        (bool(re.search(r"#define\s+S3_UART_TX_PIN\s+43\b", s3_pins)), "S3 camera_pins.h define S3_UART_TX_PIN = 43 (XIAO)"),
        (bool(re.search(r"#define\s+S3_LED_ILLUM_PIN\s+2\b", s3_pins)), "S3 camera_pins.h define S3_LED_ILLUM_PIN = 2"),
        (
            all("18 ESCOLAS" not in t.upper() for t in (cyd_cfg, cyd_ino, s3_cfg, s3_ino)),
            "Cabecalhos firmware-cyd/s3 (.h e .ino) sem referencia obsoleta a '18 escolas'",
        ),
    ]
    for ok, lbl in pin_checks:
        check(ok, lbl)

    # 2. Alinhamento documentacao hardware <-> Kit GE1 (1 escola) <-> seguranca <-> UML <-> 3D SVG
    kit_ids_in_sql = set(re.findall(r"'((?:ge1|tipo)-[a-z0-9-]+)'", kit_sql))
    cited_kit_ids = set(re.findall(r"`((?:ge1|tipo)-[a-z0-9-]+)`", hw_guia + "\n" + hw_readme))
    missing_kit_ids = sorted(cited_kit_ids - kit_ids_in_sql)

    doc_checks = [
        ("R4" in hw_readme and "R4" in hw_guia and "0,00 V" in hw_guia, "Remocao obrigatoria R4 (DS3231) e validacao 0,00 V documentadas"),
        ("SMBJ5.0A" in hw_readme and "SMBJ5.0A" in hw_guia, "Diodo TVS SMBJ5.0A documentado em hardware e guia"),
        ("BC547" in hw_readme and "BC547" in hw_guia, "Driver LED 5 V com BC547 (Caixa 1 Kit GE1) documentado"),
        ("DT830B" in hw_guia and "470" in hw_guia and "Kit GE1" in hw_guia, "Aproveitamento dos recursos das 3 caixas (Kit GE1 / DT830B) documentado"),
        (len(missing_kit_ids) == 0, f"Todos os codigos Kit GE1 citados existem em database/seeds/kit_ge1.sql ({len(cited_kit_ids)} validados)" + ("" if not missing_kit_ids else f" -> invalidos: {missing_kit_ids}")),
        ("M3 × 6 mm" in hw_guia or "M3×6" in hw_guia, "Restricao de profundidade dos furos cegos da CYD (M3x6 + arruela) documentada"),
        ("M3x10/12mm" not in svg_3d and "ZERO suportes em todas as 7" not in svg_3d and "3.53 px/mm" in svg_3d, "desenho_tecnico_3d.svg sincronizado com validar_3d.py e fixadores reais"),
        ("envia ao servidor" not in uml_readme.lower(), "docs/casos-de-uso/uml/README.md atualizado para link UART S3 -> CYD (v2.0)"),
        ("HTTP Basic" not in uml_05 and "S3 --> UC_HB" not in uml_05 and "UC_Enc ..> UC_Feed : <<include>>" not in uml_03, "Diagramas PlantUML 03_aula e 05_painel_web coerentes com v2.0"),
        (all("`CFG`" not in t and '"CFG"' not in t for t in (root_readme, plano, hw_guia, cyd_readme, cyd_cfg)), "Ausencia de referencia ao botao inexistente CFG (acesso real via BOOT 3 s)"),
        ("CAM S3: OK" not in hw_guia and "CAM S3: OK" not in plano and "S3:OK" in hw_guia, "Rotulos reais da barra de status da CYD (S3:OK, NFC:OK, RTC HH:MM)"),
    ]
    for ok, lbl in doc_checks:
        check(ok, lbl)


def gate_4_testes_servidor():
    print("\n[GATE 4/6] TESTES AUTOMATIZADOS DO SERVIDOR, SEGURANCA E SQLITE v4")
    res = subprocess.run(
        [sys.executable, "-B", "-W", "error", os.path.join(RAIZ, "server", "test_server.py")],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    tail = "\n".join((res.stdout + "\n" + res.stderr).strip().splitlines()[-4:])
    check(
        res.returncode == 0,
        "python -B -W error server/test_server.py",
        "16 suites aprovadas (0 warnings)" if res.returncode == 0 else tail,
    )


def gate_5_validacao_3d():
    print("\n[GATE 5/6] AUDITORIA GEOMETRICA 3D, OPTICA, ESTATICA E OPENSCAD")
    res = subprocess.run(
        [sys.executable, "-B", os.path.join(RAIZ, "hardware", "3d", "validar_3d.py")],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    ok_line = [ln for ln in res.stdout.splitlines() if "RESULTADO FINAL" in ln]
    detail = ok_line[-1].strip() if ok_line else f"exit={res.returncode}"
    check(res.returncode == 0, "python -B hardware/3d/validar_3d.py", detail)


def gate_6_git_e_seguranca(strict_git=False):
    print("\n[GATE 6/6] HIGIENE DE REPOSITORIO, CONFLITOS DE MERGE E SEGURANCA")
    conflict_hits = []
    secret_hits = []
    secret_re = re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{35}")

    for rel, full in iter_repo_files(TEXT_EXTS):
        if rel == "scripts/validar_release_main.py":
            continue
        txt = open(full, "r", encoding="utf-8", errors="ignore").read()
        for ln, line in enumerate(txt.splitlines(), 1):
            if line.startswith(("<<<<<<<", "=======", ">>>>>>>")):
                conflict_hits.append(f"{rel}:L{ln}")
            if secret_re.search(line):
                secret_hits.append(f"{rel}:L{ln}")

    check(len(conflict_hits) == 0, "Ausencia de marcadores de conflito de merge", "0 ocorrencias" if not conflict_hits else str(conflict_hits[:5]))
    check(len(secret_hits) == 0, "Ausencia de chaves privadas ou tokens vazados", "0 ocorrencias" if not secret_hits else str(secret_hits[:5]))

    # Verifica arquivos rastreados proibidos (__pycache__, .pyc, .db)
    res_ls = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True)
    tracked = res_ls.stdout.splitlines() if res_ls.returncode == 0 else []
    bad_tracked = [f for f in tracked if "__pycache__" in f or f.endswith((".pyc", ".db", ".sqlite", ".tmp"))]
    check(len(bad_tracked) == 0, "Nenhum arquivo binario temporario (__pycache__/.pyc/.db) versionado", "Limpo" if not bad_tracked else str(bad_tracked[:6]))

    if strict_git:
        res_st = subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True)
        dirty = [ln for ln in res_st.stdout.splitlines() if ln.strip()]
        check(len(dirty) == 0, "Arvore de trabalho Git limpa (--strict-git)", "0 alteracoes pendentes" if not dirty else f"{len(dirty)} pendentes")


def main():
    parser = argparse.ArgumentParser(description="Gate Pre-Merge dev -> main do DEX0199 v2.0")
    parser.add_argument("--strict-git", action="store_true", help="Falha se houver alteracoes nao commitadas")
    args = parser.parse_args()

    print("=" * 94)
    print("DEX0199 v2.0 — AUDITORIA AUTOMATIZADA PRE-MERGE (dev -> main)")
    print("=" * 94)

    gate_1_texto_e_emojis()
    gate_2_links_e_imagens()
    gate_3_coerencia_cruzada()
    gate_4_testes_servidor()
    gate_5_validacao_3d()
    gate_6_git_e_seguranca(strict_git=args.strict_git)

    print("\n" + "=" * 94)
    if not failures:
        print("VEREDITO FINAL: APROVADO PARA MERGE EM main (0 FALHAS EM TODOS OS 6 GATES)")
        print("=" * 94)
        sys.exit(0)
    else:
        print(f"VEREDITO FINAL: BLOQUEADO PARA MERGE ({len(failures)} FALHA(S) CRITICA(S))")
        for f in failures:
            print(f"  - {f}")
        print("=" * 94)
        sys.exit(1)


if __name__ == "__main__":
    main()
