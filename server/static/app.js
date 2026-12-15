// Painel web DEX0199 — 100% Vanilla JS (zero dependencias externas, CSP estrito)
"use strict";

// Estado global em memoria
let adminAtual = null;
let escolaAtual = 1;
let escolasCache = [];
let tiposCache = [];
let abaAtual = "resumo";

const itensMap = new Map();
const tiposMap = new Map();
const aulasMap = new Map();
const usuariosMap = new Map();
const ocorrenciasMap = new Map();
const quarentenaMap = new Map();
const escolasMap = new Map();
const adminsMap = new Map();

const GRUPOS_GE = ["GE1", "GE2", "GE3", "GE4", "GE5", "GE6", "GE7", "GE8", "GE9"];
const ROTULOS_PERFIL = { docente: "Docente", monitor: "Monitor", admin: "Administrador" };
const ROTULOS_ATIVIDADE = {
  aula_regular: "Aula regular",
  unboxing: "Unboxing pedagógico",
  oficina_rpg: "Oficina RPG",
  formacao_docente: "Formação docente",
  manutencao: "Manutenção",
  outro: "Outro",
};
const ROTULOS_DECISAO = {
  sem_pendencia: "Sem pendências",
  devolver_depois: "Devolver depois",
  com_pendencia: "Com pendência",
};
const ROTULOS_NATUREZA = { permanente: "Permanente", consumivel: "Consumível", kit: "Kit" };
const ROTULOS_TIPO_ESCOLA = { escola: "Escola", universidade: "Universidade", laboratorio: "Laboratório" };
let modalUltimoFoco = null;

const paginacao = {
  itens: { limit: 50, offset: 0, total: 0 },
  aulas: { limit: 30, offset: 0, total: 0 },
  ocorrencias: { limit: 50, offset: 0, total: 0 },
  historico: { limit: 50, offset: 0, total: 0 },
  auditoria: { limit: 50, offset: 0, total: 0 },
  quarentena: { limit: 50, offset: 0, total: 0 },
};

const controllers = {};
let ultimaAssinaturaLeituras = "";
let pollingTimer = null;
let pollingDelayMs = 5000;
let modalOverlayMouseDown = false;

// ---------------------------------------------------------------------------
// Utilitarios
// ---------------------------------------------------------------------------

function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function debounce(fn, ms) {
  let timer = null;
  return function (...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), ms);
  };
}

let toastTimer = null;
function toast(msg, erro = false) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.setAttribute("role", erro ? "alert" : "status");
  el.setAttribute("aria-live", erro ? "assertive" : "polite");
  el.textContent = msg;
  el.className = "toast " + (erro ? "err" : "ok");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 3800);
}

function atualizarStatusServidor(estado) {
  const el = document.getElementById("status-servidor");
  if (!el) return;
  if (estado === "online") {
    el.textContent = "Online";
    el.className = "badge badge-ok";
  } else if (estado === "expirada") {
    el.textContent = "Sessão expirada";
    el.className = "badge badge-warn";
  } else {
    el.textContent = "Offline";
    el.className = "badge badge-danger";
  }
}

async function comBotaoOcupado(btn, fn) {
  if (btn && btn.disabled) return;
  if (btn) btn.disabled = true;
  try {
    return await fn();
  } finally {
    if (btn) btn.disabled = false;
  }
}

function urlComEscola(url) {
  const sep = url.includes("?") ? "&" : "?";
  return `${url}${sep}escola_id=${encodeURIComponent(escolaAtual)}`;
}

async function api(url, opts = {}) {
  const { signal, semEscola = false, ...rest } = opts;
  const headers = {
    "Content-Type": "application/json",
    "X-Requested-With": "DEX0199",
    ...(rest.headers || {}),
  };
  const init = { credentials: "same-origin", ...rest, headers, signal };
  if (init.body && typeof init.body !== "string") init.body = JSON.stringify(init.body);
  const destino = semEscola ? url : urlComEscola(url);

  let res;
  try {
    res = await fetch(destino, init);
  } catch (err) {
    if (err && err.name === "AbortError") throw err;
    atualizarStatusServidor("offline");
    throw new Error("Sem conexão com o servidor");
  }

  if (res.status === 401 && !url.includes("/api/admin/auth/login")) {
    atualizarStatusServidor("expirada");
    mostrarTelaLogin("Sessão expirada. Faça login novamente.");
    throw new Error("Sessão expirada");
  }

  atualizarStatusServidor("online");
  const data = await res.json().catch(() => ({ ok: false, msg: "Erro HTTP " + res.status }));
  if (!res.ok || data.ok === false) throw new Error(data.msg || ("HTTP " + res.status));
  return data;
}

function cancelarAnterior(chave) {
  if (controllers[chave]) controllers[chave].abort();
  const c = new AbortController();
  controllers[chave] = c;
  return c.signal;
}

function badgeEstado(estado) {
  const map = {
    disponivel: ["badge-ok", "Disponível"],
    emprestado: ["badge-info", "Emprestado"],
    manutencao: ["badge-warn", "Manutenção"],
    perdido: ["badge-danger", "Perdido"],
    removido: ["badge-muted", "Removido"],
    removido_pendente: ["badge-warn", "Remoção pendente"],
    aberta: ["badge-warn", "Aberta"],
    parcial: ["badge-warn", "Parcial"],
    resolvida: ["badge-ok", "Resolvida"],
    encerrada: ["badge-muted", "Encerrada"],
    cancelada: ["badge-danger", "Cancelada"],
    baixa_ocorrencia: ["badge-danger", "Baixa por ocorrência"],
    inventario_leitura: ["badge-info", "Leitura conferência"],
    inventario_faltante: ["badge-danger", "Item faltante"],
    emprestimo: ["badge-info", "Empréstimo"],
    devolucao: ["badge-ok", "Devolução"],
    ocorrencia: ["badge-warn", "Ocorrência"],
    cadastro: ["badge-ok", "Cadastro"],
    remocao: ["badge-muted", "Remoção"],
    feedback: ["badge-info", "Feedback"],
  };
  const par = map[estado];
  return `<span class="badge ${par ? par[0] : "badge-muted"}">${esc(par ? par[1] : estado)}</span>`;
}

function renderPaginacao(elId, chave, onMudar) {
  const el = document.getElementById(elId);
  if (!el) return;
  const p = paginacao[chave];
  if (!p || p.total <= p.limit) {
    el.innerHTML = p && p.total > 0 ? `<span>Mostrando ${p.total} registro(s)</span>` : "";
    return;
  }
  const inicio = p.offset + 1;
  const fim = Math.min(p.offset + p.limit, p.total);
  const temAnt = p.offset > 0;
  const temProx = p.offset + p.limit < p.total;
  el.innerHTML = `
    <span>Mostrando ${inicio}–${fim} de ${p.total}</span>
    <div class="actions">
      <button type="button" class="btn btn-sm" data-pag-chave="${chave}" data-pag-dir="ant" ${temAnt ? "" : "disabled"}>Anterior</button>
      <button type="button" class="btn btn-sm" data-pag-chave="${chave}" data-pag-dir="prox" ${temProx ? "" : "disabled"}>Próxima</button>
    </div>`;
  el.querySelectorAll("button[data-pag-chave]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.pagDir === "ant") p.offset = Math.max(0, p.offset - p.limit);
      else p.offset = p.offset + p.limit;
      onMudar().catch(tratarErro);
    });
  });
}

function tratarErro(err) {
  if (!err || err.name === "AbortError") return;
  toast(err.message || "Erro inesperado", true);
}

async function copiarTexto(texto) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(texto);
      toast("Copiado: " + texto);
      return;
    }
  } catch (_) {}
  const ta = document.createElement("textarea");
  ta.value = texto;
  ta.setAttribute("aria-hidden", "true");
  ta.style.position = "fixed";
  ta.style.left = "-9999px";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  document.execCommand("copy");
  document.body.removeChild(ta);
  toast("Copiado: " + texto);
}

// ---------------------------------------------------------------------------
// Autenticacao & Escola
// ---------------------------------------------------------------------------

function mostrarTelaLogin(aviso = "") {
  pararPolling();
  fecharModal();
  adminAtual = null;
  tiposCache = [];
  abaAtual = "resumo";
  Object.values(paginacao).forEach((p) => { p.offset = 0; p.total = 0; });
  [itensMap, tiposMap, aulasMap, usuariosMap, ocorrenciasMap, quarentenaMap, escolasMap, adminsMap].forEach((m) => m.clear());
  ["filtro-item-busca", "filtro-item-tipo", "filtro-item-estado", "filtro-hist-busca", "filtro-hist-tipo"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "";
  });
  document.getElementById("app-shell").classList.add("hidden");
  document.getElementById("login-screen").classList.remove("hidden");
  const errEl = document.getElementById("login-erro");
  if (aviso) {
    errEl.textContent = aviso;
    errEl.classList.remove("hidden");
  } else {
    errEl.classList.add("hidden");
  }
  const inp = document.getElementById("login-usuario");
  if (inp) inp.focus();
}

function atualizarTituloSeletorEscola() {
  const sel = document.getElementById("seletor-escola");
  if (!sel) return;
  const opt = sel.options[sel.selectedIndex];
  sel.title = opt ? opt.textContent : "Escola selecionada";
}

function entrarNoPainel(admin, escolas) {
  adminAtual = admin;
  escolasCache = escolas || [];
  document.getElementById("login-screen").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");

  document.getElementById("admin-usuario-label").textContent = admin.nome + " (" + admin.usuario + ")";
  document.getElementById("banner-senha-padrao").classList.toggle("hidden", !admin.trocar_senha);
  document.getElementById("btn-backup").classList.toggle("hidden", !admin.superadmin);

  // Seletor de escola
  const sel = document.getElementById("seletor-escola");
  sel.innerHTML = escolasCache.map((e) =>
    `<option value="${e.id}">${esc(e.codigo)} — ${esc(e.nome)}</option>`
  ).join("");
  if (admin.escola_id != null) {
    escolaAtual = admin.escola_id;
    sel.disabled = true;
  } else {
    const existe = escolasCache.some((e) => e.id === escolaAtual);
    if (!existe && escolasCache.length) escolaAtual = escolasCache[0].id;
    sel.disabled = escolasCache.length <= 1;
  }
  sel.value = String(escolaAtual);
  atualizarTituloSeletorEscola();

  // Secao multi-escola apenas para superadmin DF
  document.getElementById("sec-rede-df").classList.toggle("hidden", !admin.superadmin);

  ultimaAssinaturaLeituras = "";
  selecionarAba("resumo");
  iniciarPolling();
}

async function verificarSessaoInicial() {
  try {
    const r = await api("/api/admin/auth/me", { semEscola: true });
    entrarNoPainel(r.admin, r.escolas);
  } catch (_) {
    mostrarTelaLogin();
  }
}

async function fazerLogin(ev) {
  ev.preventDefault();
  const btn = document.getElementById("btn-login-submit");
  const errEl = document.getElementById("login-erro");
  errEl.classList.add("hidden");
  const usuario = document.getElementById("login-usuario").value.trim();
  const senha = document.getElementById("login-senha").value;
  if (!usuario || !senha) {
    errEl.textContent = "Informe usuário e senha.";
    errEl.classList.remove("hidden");
    return;
  }
  await comBotaoOcupado(btn, async () => {
    try {
      const r = await api("/api/admin/auth/login", {
        method: "POST",
        body: { usuario, senha },
        semEscola: true,
      });
      document.getElementById("login-senha").value = "";
      entrarNoPainel(r.admin, r.escolas);
    } catch (e) {
      errEl.textContent = e.message || "Falha no login";
      errEl.classList.remove("hidden");
    }
  });
}

async function fazerLogout() {
  try {
    await api("/api/admin/auth/logout", { method: "POST", semEscola: true });
  } catch (_) {}
  mostrarTelaLogin();
}

function abrirModalTrocarSenha() {
  abrirModal("Alterar Senha do Administrador", `
    <form id="form-trocar-senha">
      <div class="field"><label for="f-senha-atual">Senha atual</label>
        <input type="password" id="f-senha-atual" autocomplete="current-password" required></div>
      <div class="field"><label for="f-senha-nova">Nova senha (mínimo 6 caracteres)</label>
        <input type="password" id="f-senha-nova" autocomplete="new-password" minlength="6" required></div>
      <div class="field"><label for="f-senha-conf">Confirmar nova senha</label>
        <input type="password" id="f-senha-conf" autocomplete="new-password" minlength="6" required></div>
      <button class="btn btn-primary" type="submit">Salvar Nova Senha</button>
    </form>
  `);
  const form = document.getElementById("form-trocar-senha");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const atual = document.getElementById("f-senha-atual").value;
    const nova = document.getElementById("f-senha-nova").value;
    const conf = document.getElementById("f-senha-conf").value;
    if (nova !== conf) {
      toast("As novas senhas não conferem", true);
      return;
    }
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api("/api/admin/auth/senha", {
          method: "POST",
          body: { senha_atual: atual, senha_nova: nova },
          semEscola: true,
        });
        toast(r.msg);
        if (adminAtual) adminAtual.trocar_senha = false;
        document.getElementById("banner-senha-padrao").classList.add("hidden");
        fecharModal();
      } catch (e) { tratarErro(e); }
    });
  });
}

// ---------------------------------------------------------------------------
// Polling recursivo resiliente (respeita visibilityState + backoff)
// ---------------------------------------------------------------------------

function pararPolling() {
  clearTimeout(pollingTimer);
  pollingTimer = null;
}

function agendarPolling() {
  pararPolling();
  if (!adminAtual) return;
  pollingTimer = setTimeout(async () => {
    if (!adminAtual) return;
    if (document.visibilityState === "visible" && abaAtual === "resumo") {
      try {
        await carregarResumo();
        pollingDelayMs = 5000;
      } catch (_) {
        pollingDelayMs = Math.min(30000, pollingDelayMs * 2);
      }
    }
    agendarPolling();
  }, pollingDelayMs);
}

function iniciarPolling() {
  pollingDelayMs = 5000;
  agendarPolling();
}

// ---------------------------------------------------------------------------
// Navegacao entre abas
// ---------------------------------------------------------------------------

function selecionarAba(novaAba) {
  abaAtual = novaAba;
  document.querySelectorAll("#nav-tabs .nav-btn").forEach((b) => {
    const ativo = b.dataset.tab === abaAtual;
    b.classList.toggle("active", ativo);
    b.setAttribute("aria-selected", ativo ? "true" : "false");
  });
  document.querySelectorAll(".tab").forEach((s) => {
    s.classList.toggle("active", s.id === "tab-" + abaAtual);
  });
  carregarAba(abaAtual);
}

function carregarAba(aba) {
  if (!adminAtual) return;
  const fn = {
    resumo: carregarResumo,
    emprestimos: carregarEmprestimos,
    itens: carregarItens,
    tipos: carregarTipos,
    aulas: carregarAulas,
    ocorrencias: carregarOcorrencias,
    usuarios: carregarUsuarios,
    conferencias: carregarConferencias,
    historico: carregarHistorico,
    auditoria: carregarAuditoria,
    quarentena: carregarQuarentena,
    config: carregarConfig,
  }[aba];
  if (fn) fn().catch(tratarErro);
}

// ---------------------------------------------------------------------------
// Resumo
// ---------------------------------------------------------------------------

function formatarBadgesDispositivo(d) {
  let extras = "";
  try {
    const info = d.info ? JSON.parse(d.info) : null;
    if (info && typeof info === "object") {
      if (info.pendentes > 0) {
        extras += ` <span class="badge badge-warn">${Number(info.pendentes)} pend.</span>`;
      }
      // Saude da camera S3 integrada via UART reportada no heartbeat da CYD
      if ("cam_s3_ok" in info || "cam_ok" in info || "camera_ok" in info || "s3_ok" in info) {
        const camOk = Boolean(info.cam_s3_ok ?? info.cam_ok ?? info.camera_ok ?? info.s3_ok);
        const tempTxt = typeof info.cam_s3_temp === "number" && info.cam_s3_temp > 0 ? ` ${info.cam_s3_temp}°C` : "";
        extras += ` <span class="badge ${camOk ? "badge-ok" : "badge-danger"}">S3 UART: ${camOk ? "OK" : "Off"}${esc(tempTxt)}</span>`;
      }
      if ("nfc" in info && !info.nfc) {
        extras += ` <span class="badge badge-danger">NFC Off</span>`;
      }
      if ("rtc" in info && !info.rtc) {
        extras += ` <span class="badge badge-warn">RTC Off</span>`;
      }
      if (typeof info.rssi === "number") {
        extras += ` <span class="hint-inline">${info.rssi} dBm</span>`;
      }
    }
  } catch (_) {}
  return extras;
}

async function carregarResumo() {
  const signal = cancelarAnterior("resumo");
  const r = await api("/api/admin/resumo", { signal });
  document.getElementById("hora-servidor").textContent = r.hora;
  document.getElementById("pill-emp").textContent = r.emprestimos_abertos;
  document.getElementById("pill-oco").textContent = r.ocorrencias_abertas;
  document.getElementById("pill-alerta").textContent = r.alertas;
  document.getElementById("pill-quar").textContent = r.quarentena_aberta || 0;

  const est = r.itens_por_estado || {};
  document.getElementById("resumo-cards").innerHTML = `
    <div class="stat-card"><div class="stat-label">Itens Ativos</div><div class="stat-val">${r.total_itens}</div>
      <div class="stat-sub">${est.disponivel || 0} disponíveis · ${est.emprestado || 0} emprestados · ${est.manutencao || 0} manutenção · ${est.perdido || 0} perdidos</div></div>
    <div class="stat-card"><div class="stat-label">Empréstimos Abertos</div><div class="stat-val">${r.emprestimos_abertos}</div>
      <div class="stat-sub">${r.emprestimos_atrasados} atrasado(s)</div></div>
    <div class="stat-card"><div class="stat-label">Aulas Abertas</div><div class="stat-val">${r.aulas_abertas.length}</div>
      <div class="stat-sub">${r.conferencia.aberta ? "Conferência em andamento" : "Sem conferência aberta"}</div></div>
    <div class="stat-card"><div class="stat-label">Ocorrências / Alertas</div><div class="stat-val">${r.ocorrencias_abertas} / ${r.alertas}</div>
      <div class="stat-sub">${r.quarentena_aberta || 0} evento(s) em quarentena</div></div>
  `;

  document.getElementById("resumo-dispositivos").innerHTML = r.dispositivos.length
    ? `<div class="table-wrap"><table><thead><tr><th>ID</th><th>Tipo</th><th>IP</th><th>Status</th><th>Último contato</th></tr></thead><tbody>` +
      r.dispositivos.map((d) => `<tr>
        <td class="mono">${esc(d.id)}</td><td>${esc(d.tipo)}</td><td class="mono">${esc(d.ip || "-")}</td>
        <td><span class="badge ${d.online ? "badge-ok" : "badge-muted"}">${d.online ? "online" : "offline"}</span>${formatarBadgesDispositivo(d)}</td>
        <td class="mono">${esc(d.ultimo_contato)}</td></tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma ESP32 conectada ainda. Configure SERVER_URL na CYD e ligue o terminal.</p>`;

  document.getElementById("resumo-aulas").innerHTML = r.aulas_abertas.length
    ? `<div class="table-wrap"><table><thead><tr><th>Aula</th><th>Docente</th><th>Itens</th></tr></thead><tbody>` +
      r.aulas_abertas.map((a) => `<tr><td>${esc(a.nome)}</td><td>${esc(a.docente)}</td><td>${a.qntd_itens_abertos}</td></tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma aula aberta no momento.</p>`;

  document.getElementById("resumo-estoque").innerHTML = r.tipos_quantidade.length
    ? `<div class="table-wrap"><table><thead><tr><th>Tipo</th><th>Disponível</th></tr></thead><tbody>` +
      r.tipos_quantidade.map((t) => `<tr><td>${esc(t.nome)}</td><td class="mono">${t.qntd_disponivel} / ${t.qntd_total}</td></tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum tipo controlado por quantidade.</p>`;

  // Preserva selecao de texto em Ultimas Leituras (FE-02 / FE-13)
  const assinatura = JSON.stringify((r.ultimas_leituras || []).map((l) => [l.id, l.codigo, l.item_rotulo, l.usuario_nome]));
  const selAtiva = window.getSelection && String(window.getSelection()).trim().length > 0;
  if (assinatura !== ultimaAssinaturaLeituras && !selAtiva) {
    ultimaAssinaturaLeituras = assinatura;
    document.getElementById("resumo-leituras").innerHTML = r.ultimas_leituras.length
      ? `<div class="table-wrap"><table><thead><tr><th>Hora</th><th>Código</th><th>Origem</th><th>Reconhecido</th><th></th></tr></thead><tbody>` +
        r.ultimas_leituras.map((l) => {
          const rec = l.usuario_nome ? "Crachá: " + l.usuario_nome
            : l.item_rotulo ? "Item: " + l.item_rotulo
            : l.tipo_nome ? "Caixa: " + l.tipo_nome : "Não cadastrado";
          return `<tr><td class="mono">${esc((l.data || "").slice(11))}</td>
            <td class="mono">${esc(l.codigo)}</td><td>${esc(l.origem)}</td><td>${esc(rec)}</td>
            <td><button type="button" class="btn btn-sm" data-action="copiar-codigo" data-codigo="${esc(l.codigo)}">Copiar</button></td></tr>`;
        }).join("") + `</tbody></table></div>`
      : `<p class="empty">Nenhuma leitura recebida ainda.</p>`;
  }
}

// ---------------------------------------------------------------------------
// Emprestimos
// ---------------------------------------------------------------------------

async function carregarEmprestimos() {
  const signal = cancelarAnterior("emprestimos");
  const { emprestimos } = await api("/api/admin/emprestimos", { signal });
  document.getElementById("lista-emprestimos").innerHTML = emprestimos.length
    ? `<div class="table-wrap"><table><thead><tr><th>Item</th><th>Modalidade</th><th>Responsável</th><th>Turma / Equipe</th><th>Aula</th><th>Desde</th><th>Prazo</th><th></th></tr></thead><tbody>` +
      emprestimos.map((e) => `<tr>
        <td><strong>${esc(e.rotulo)}</strong><br><span class="hint">${esc(e.tipo_nome)}</span></td>
        <td><span class="badge ${e.modalidade === "casa" ? "badge-warn" : "badge-info"}">${esc(e.modalidade)}</span></td>
        <td>${esc(e.responsavel)}${e.autorizador && e.autorizador !== e.responsavel ? `<br><span class="hint">Aut: ${esc(e.autorizador)}</span>` : ""}</td>
        <td>${esc(e.turma_beneficiario || "-")}</td>
        <td>${esc(e.experiencia || "-")}</td>
        <td class="mono">${esc(e.data_emprestimo)}</td>
        <td class="mono">${e.prazo_devolucao ? (e.atrasado ? `<span class="badge badge-danger">ATRASADO</span> ` : "") + esc(e.prazo_devolucao) : "-"}</td>
        <td><button type="button" class="btn btn-ok btn-sm" data-action="devolver-item" data-id="${e.item_fisico_id}">Devolver</button></td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum empréstimo em aberto.</p>`;
}

async function devolverItem(id, btn) {
  const ok = await confirmarAcao("Confirmar Devolução", "Registrar devolução deste item pelo painel?");
  if (!ok) return;
  await comBotaoOcupado(btn, async () => {
    const r = await api(`/api/admin/itens/${id}/devolver`, { method: "POST" });
    toast(r.msg);
    await Promise.all([carregarEmprestimos(), carregarResumo()]);
  });
}

// ---------------------------------------------------------------------------
// Itens (Inventario)
// ---------------------------------------------------------------------------

function atualizarSelectTiposFiltro() {
  const sel = document.getElementById("filtro-item-tipo");
  if (!sel) return;
  const atual = sel.value;
  const indiv = tiposCache.filter((t) => !t.controla_quantidade);
  sel.innerHTML = `<option value="">Todos os tipos</option>` +
    indiv.map((t) => `<option value="${t.id}">${esc(t.nome)}</option>`).join("");
  sel.value = atual;
}

async function carregarItens() {
  const signal = cancelarAnterior("itens");
  const busca = encodeURIComponent(document.getElementById("filtro-item-busca").value.trim());
  const estado = encodeURIComponent(document.getElementById("filtro-item-estado").value);
  const tipoId = encodeURIComponent(document.getElementById("filtro-item-tipo").value);
  const p = paginacao.itens;

  const [resItens, resTipos] = await Promise.all([
    api(`/api/admin/itens?busca=${busca}&estado=${estado}&tipo_id=${tipoId}&limit=${p.limit}&offset=${p.offset}`, { signal }),
    api("/api/admin/tipos", { signal }),
  ]);
  tiposCache = resTipos.tipos;
  atualizarSelectTiposFiltro();
  p.total = resItens.total;
  if (p.offset > 0 && p.offset >= p.total) {
    p.offset = Math.max(0, Math.floor((p.total - 1) / p.limit) * p.limit);
    return carregarItens();
  }

  itensMap.clear();
  resItens.itens.forEach((i) => itensMap.set(String(i.id), i));

  document.getElementById("lista-itens").innerHTML = resItens.itens.length
    ? `<div class="table-wrap"><table><thead><tr><th>Rótulo / Obs.</th><th>Tipo</th><th>Patrimônio / Caixa</th><th>Tag NFC</th><th>QR Code</th><th>Estado</th><th>Ações</th></tr></thead><tbody>` +
      resItens.itens.map((i) => {
        const podeRemover = i.estado !== "removido" && i.estado !== "removido_pendente";
        const contNome = i.container_id ? (itensMap.get(String(i.container_id))?.rotulo || ("Caixa #" + i.container_id)) : "";
        return `<tr>
          <td><strong>${esc(i.rotulo)}</strong>
            ${i.responsavel ? `<br><span class="hint">Com ${esc(i.responsavel)} (${esc(i.modalidade)}${i.turma_beneficiario ? " — " + esc(i.turma_beneficiario) : ""})</span>` : ""}
            ${i.observacao ? `<br><span class="hint">Obs: ${esc(i.observacao)}</span>` : ""}
          </td>
          <td>${esc(i.tipo_nome)}</td>
          <td class="mono">${esc(i.numero_patrimonio || "-")}${contNome ? `<br><span class="hint">Em: ${esc(contNome)}</span>` : ""}</td>
          <td class="mono">${esc(i.tag_nfc || "-")}</td>
          <td class="mono">${esc(i.qr_code || "-")}</td>
          <td>${badgeEstado(i.estado)}</td>
          <td class="actions">
            <button type="button" class="btn btn-sm" data-action="editar-item" data-id="${i.id}">Editar</button>
            ${podeRemover ? `<button type="button" class="btn btn-danger btn-sm" data-action="remover-item" data-id="${i.id}">Remover</button>` : ""}
          </td>
        </tr>`;
      }).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum item encontrado.</p>`;

  renderPaginacao("pag-itens", "itens", carregarItens);
}

function abrirModalItem(item = null) {
  const tiposIndiv = tiposCache.filter((t) => !t.controla_quantidade && t.ativo);
  const opts = tiposIndiv.map((t) => `<option value="${t.id}" ${item && item.item_tipo_id === t.id ? "selected" : ""}>${esc(t.nome)}</option>`).join("");
  const optsCont = `<option value="">Nenhum (item solto)</option>` +
    Array.from(itensMap.values())
      .filter((c) => (!item || c.id !== item.id) && c.estado !== "removido" && c.estado !== "removido_pendente")
      .map((c) => `<option value="${c.id}" ${item && item.container_id === c.id ? "selected" : ""}>${esc(c.rotulo)}</option>`).join("");
  abrirModal(item ? "Editar Item" : "Novo Item Individual", `
    <form id="form-item">
      ${!item ? `<div class="field"><label for="f-item-tipo">Tipo de Item</label><select id="f-item-tipo" required>${opts}</select></div>` : ""}
      <div class="field"><label for="f-item-rotulo">Rótulo (deixe vazio para numerar automaticamente)</label>
        <input type="text" id="f-item-rotulo" value="${esc(item ? item.rotulo : "")}" placeholder="Ex: Arduino Uno #3"></div>
      <div class="field"><label for="f-item-nfc">Tag NFC (opcional se houver QR)</label>
        <input type="text" id="f-item-nfc" value="${esc(item ? item.tag_nfc : "")}" placeholder="Ex: 04:AA:BB:CC:DD:EE:01"></div>
      <div class="field"><label for="f-item-qr">QR Code (opcional se houver NFC)</label>
        <input type="text" id="f-item-qr" value="${esc(item ? item.qr_code : "")}" placeholder="Ex: DEX-0010"></div>
      <div class="field"><label for="f-item-pat">Número de Patrimônio / Tombamento (opcional)</label>
        <input type="text" id="f-item-pat" value="${esc(item ? item.numero_patrimonio : "")}" placeholder="Ex: UNB-2026-001"></div>
      <div class="field"><label for="f-item-cont">Guardado na Caixa / Kit (opcional)</label>
        <select id="f-item-cont">${optsCont}</select></div>
      <div class="field"><label for="f-item-obs">Observação</label>
        <input type="text" id="f-item-obs" value="${esc(item ? item.observacao : "")}"></div>
      <button class="btn btn-primary" type="submit">Salvar</button>
    </form>
  `);
  const form = document.getElementById("form-item");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const contVal = document.getElementById("f-item-cont").value;
    const body = {
      rotulo: document.getElementById("f-item-rotulo").value,
      tag_nfc: document.getElementById("f-item-nfc").value,
      qr_code: document.getElementById("f-item-qr").value,
      numero_patrimonio: document.getElementById("f-item-pat").value,
      container_id: contVal ? Number(contVal) : null,
      observacao: document.getElementById("f-item-obs").value,
    };
    if (!item) body.item_tipo_id = Number(document.getElementById("f-item-tipo").value);
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(item ? `/api/admin/itens/${item.id}` : "/api/admin/itens", {
          method: item ? "PUT" : "POST",
          body,
        });
        toast(r.msg);
        fecharModal();
        await carregarItens();
      } catch (e) { tratarErro(e); }
    });
  });
}

async function removerItem(id, btn) {
  const ok = await confirmarAcao("Remover Item", "Remover este item do inventário?");
  if (!ok) return;
  await comBotaoOcupado(btn, async () => {
    const r = await api(`/api/admin/itens/${id}`, { method: "DELETE" });
    toast(r.msg);
    await carregarItens();
  });
}

// ---------------------------------------------------------------------------
// Gerador de QR Code SVG puro (ISO/IEC 18004 Byte mode, ECC Level M, v1-v5)
// ---------------------------------------------------------------------------

const QRGen = (() => {
  // Tabelas GF(256) com polinomio 0x11d
  const EXP = new Uint8Array(512);
  const LOG = new Uint8Array(256);
  let x = 1;
  for (let i = 0; i < 255; i++) {
    EXP[i] = x;
    LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];

  function gfMul(a, b) {
    return (a === 0 || b === 0) ? 0 : EXP[LOG[a] + LOG[b]];
  }

  function rsGenPoly(deg) {
    let poly = [1];
    for (let i = 0; i < deg; i++) {
      const next = new Array(poly.length + 1).fill(0);
      const factor = EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsEncode(data, ecLen) {
    const gen = rsGenPoly(ecLen);
    const res = new Array(ecLen).fill(0);
    for (const byte of data) {
      const factor = byte ^ res[0];
      res.shift();
      res.push(0);
      for (let i = 0; i < ecLen; i++) {
        res[i] ^= gfMul(gen[i + 1], factor);
      }
    }
    return res;
  }

  // Especificacao ECC Level M para versoes 1..5
  const VERSOES = [
    null,
    { size: 21, capBytes: 14, totalData: 16, blocks: 1, ecPerBlock: 10, align: [] },
    { size: 25, capBytes: 26, totalData: 28, blocks: 1, ecPerBlock: 16, align: [6, 18] },
    { size: 29, capBytes: 42, totalData: 44, blocks: 1, ecPerBlock: 26, align: [6, 22] },
    { size: 33, capBytes: 62, totalData: 64, blocks: 2, ecPerBlock: 18, align: [6, 26] },
    { size: 37, capBytes: 84, totalData: 86, blocks: 2, ecPerBlock: 24, align: [6, 30] },
  ];

  function formatBits(mask) {
    // ECC Level M = 00
    const data = (0b00 << 3) | mask;
    let rem = data << 10;
    for (let i = 14; i >= 10; i--) {
      if ((rem >>> i) & 1) rem ^= (0x537 << (i - 10));
    }
    return ((data << 10) | rem) ^ 0x5412;
  }

  function encode(text) {
    const bytes = Array.from(new TextEncoder().encode(text));
    let ver = 1;
    while (ver < VERSOES.length && bytes.length > VERSOES[ver].capBytes) ver++;
    if (ver >= VERSOES.length) return null;
    const spec = VERSOES[ver];

    // Bitstream: Mode Byte (0100) + length (8 bits) + data + terminator + pad
    const bits = [];
    const pushBits = (val, n) => {
      for (let i = n - 1; i >= 0; i--) bits.push((val >>> i) & 1);
    };
    pushBits(0b0100, 4);
    pushBits(bytes.length, 8);
    for (const b of bytes) pushBits(b, 8);
    const maxBits = spec.totalData * 8;
    pushBits(0, Math.min(4, maxBits - bits.length));
    while (bits.length % 8 !== 0) bits.push(0);
    const dataBytes = [];
    for (let i = 0; i < bits.length; i += 8) {
      let v = 0;
      for (let j = 0; j < 8; j++) v = (v << 1) | bits[i + j];
      dataBytes.push(v);
    }
    const pad = [0xec, 0x11];
    let pi = 0;
    while (dataBytes.length < spec.totalData) {
      dataBytes.push(pad[pi++ & 1]);
    }

    // Divide em blocos e intercala data + ECC
    const bSize = spec.totalData / spec.blocks;
    const dBlocks = [];
    const eBlocks = [];
    for (let b = 0; b < spec.blocks; b++) {
      const slice = dataBytes.slice(b * bSize, (b + 1) * bSize);
      dBlocks.push(slice);
      eBlocks.push(rsEncode(slice, spec.ecPerBlock));
    }
    const codewords = [];
    for (let i = 0; i < bSize; i++) for (let b = 0; b < spec.blocks; b++) codewords.push(dBlocks[b][i]);
    for (let i = 0; i < spec.ecPerBlock; i++) for (let b = 0; b < spec.blocks; b++) codewords.push(eBlocks[b][i]);

    // Matriz
    const N = spec.size;
    const mat = Array.from({ length: N }, () => new Int8Array(N));
    const func = Array.from({ length: N }, () => new Uint8Array(N));

    const setMod = (r, c, v, isFunc = true) => {
      if (r < 0 || c < 0 || r >= N || c >= N) return;
      mat[r][c] = v ? 1 : 0;
      if (isFunc) func[r][c] = 1;
    };

    const drawFinder = (r0, c0) => {
      for (let dr = -1; dr <= 7; dr++) {
        for (let dc = -1; dc <= 7; dc++) {
          const r = r0 + dr, c = c0 + dc;
          if (r < 0 || c < 0 || r >= N || c >= N) continue;
          const on = (dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6) &&
            (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4));
          setMod(r, c, on, true);
        }
      }
    };
    drawFinder(0, 0);
    drawFinder(0, N - 7);
    drawFinder(N - 7, 0);

    // Timing patterns
    for (let i = 8; i < N - 8; i++) {
      setMod(6, i, (i & 1) === 0, true);
      setMod(i, 6, (i & 1) === 0, true);
    }

    // Alignment patterns
    for (const r of spec.align) {
      for (const c of spec.align) {
        if (func[r][c]) continue;
        for (let dr = -2; dr <= 2; dr++) {
          for (let dc = -2; dc <= 2; dc++) {
            const on = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
            setMod(r + dr, c + dc, on, true);
          }
        }
      }
    }

    // Reserva format info + dark module
    for (let i = 0; i <= 8; i++) {
      if (!func[8][i]) setMod(8, i, 0, true);
      if (!func[i][8]) setMod(i, 8, 0, true);
    }
    for (let i = N - 8; i < N; i++) {
      if (!func[8][i]) setMod(8, i, 0, true);
      if (!func[i][8]) setMod(i, 8, 0, true);
    }
    setMod(N - 8, 8, 1, true);

    // Preenche bits em ziguezague + aplica mascara 0: (r + c) % 2 === 0
    const mask = 0;
    const allBits = [];
    for (const cw of codewords) for (let i = 7; i >= 0; i--) allBits.push((cw >>> i) & 1);

    let bi = 0;
    let upward = true;
    for (let right = N - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let step = 0; step < N; step++) {
        const r = upward ? (N - 1 - step) : step;
        for (let dx = 0; dx < 2; dx++) {
          const c = right - dx;
          if (!func[r][c]) {
            const bit = bi < allBits.length ? allBits[bi++] : 0;
            const masked = ((r + c) % 2 === 0) ? (bit ^ 1) : bit;
            mat[r][c] = masked;
          }
        }
      }
      upward = !upward;
    }

    // Escreve format info
    const fmt = formatBits(mask);
    const bitAt = (i) => (fmt >>> i) & 1;
    for (let i = 0; i <= 5; i++) mat[8][i] = bitAt(14 - i);
    mat[8][7] = bitAt(8);
    mat[8][8] = bitAt(7);
    mat[7][8] = bitAt(6);
    for (let i = 0; i <= 5; i++) mat[5 - i][8] = bitAt(5 - i);
    for (let i = 0; i < 8; i++) mat[8][N - 1 - i] = bitAt(i);
    for (let i = 0; i < 7; i++) mat[N - 7 + i][8] = bitAt(14 - i);

    return mat;
  }

  function toSvg(text) {
    const mat = encode(text);
    if (!mat) return "";
    const N = mat.length;
    const quiet = 4;
    const total = N + quiet * 2;
    let paths = "";
    for (let r = 0; r < N; r++) {
      for (let c = 0; c < N; c++) {
        if (mat[r][c]) {
          paths += `M${c + quiet},${r + quiet}h1v1h-1z`;
        }
      }
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${total} ${total}" width="110" height="110" shape-rendering="crispEdges"><rect width="${total}" height="${total}" fill="#fff"/><path d="${paths}" fill="#000"/></svg>`;
  }

  return { toSvg };
})();

async function imprimirEtiquetasQR() {
  const res = await api("/api/admin/itens?limit=500&offset=0");
  if (res.total > (res.itens || []).length) {
    toast(`Atenção: exibindo os primeiros ${res.itens.length} de ${res.total} itens.`, true);
  }
  const comQr = (res.itens || []).filter((i) => i.qr_code && i.estado !== "removido");
  const caixas = tiposCache.filter((t) => t.controla_quantidade && t.ativo && t.codigo);
  const etiquetas = [
    ...comQr.map((i) => ({ titulo: i.rotulo, sub: i.tipo_nome, codigo: i.qr_code })),
    ...caixas.map((t) => ({ titulo: t.nome, sub: "Caixa (quantidade)", codigo: t.codigo })),
  ];
  if (!etiquetas.length) {
    toast("Nenhum item ou caixa com código QR cadastrado", true);
    return;
  }
  const win = window.open("", "_blank");
  if (!win) {
    toast("Permita pop-ups para gerar a folha de etiquetas QR", true);
    return;
  }
  const cards = etiquetas.map((e) => `
    <div class="tag">
      ${QRGen.toSvg(e.codigo)}
      <div class="t-nome">${esc(e.titulo)}</div>
      <div class="t-sub">${esc(e.sub)}</div>
      <div class="t-cod">${esc(e.codigo)}</div>
    </div>`).join("");

  win.document.open();
  win.document.write(`<!DOCTYPE html><html lang="pt-BR"><head><meta charset="UTF-8">
    <title>Etiquetas QR — DEX0199</title>
    <link rel="stylesheet" href="/static/print-qr.css"></head><body>
    <h1 class="no-print">Folha de Etiquetas QR — DEX0199 (${etiquetas.length} etiquetas — use Ctrl+P para imprimir)</h1>
    <div class="grid">${cards}</div>
    </body></html>`);
  win.document.close();
  win.focus();
  setTimeout(() => win.print(), 200);
}

// ---------------------------------------------------------------------------
// Tipos & Estoque
// ---------------------------------------------------------------------------

async function carregarTipos() {
  const signal = cancelarAnterior("tipos");
  const { tipos } = await api("/api/admin/tipos", { signal });
  tiposCache = tipos;
  tiposMap.clear();
  tipos.forEach((t) => tiposMap.set(String(t.id), t));

  document.getElementById("lista-tipos").innerHTML = tipos.length
    ? `<div class="table-wrap"><table><thead><tr><th>Nome / Especificação</th><th>Grupo / Natureza</th><th>Casa</th><th>Código Caixa</th><th>Estoque</th><th>Status</th><th>Ações</th></tr></thead><tbody>` +
      tipos.map((t) => {
        const valTxt = t.valor_unitario_centavos != null ? `R$ ${(t.valor_unitario_centavos / 100).toFixed(2).replace(".", ",")}` : "";
        return `<tr>
          <td><strong>${esc(t.nome)}</strong>${t.especificacao ? `<br><span class="hint break-word">${esc(t.especificacao)}</span>` : ""}
            ${t.url_referencia ? `<br><a href="${esc(t.url_referencia)}" target="_blank" rel="noopener noreferrer" class="hint-inline">Guia Wikiversidade</a>` : ""}</td>
          <td>${t.grupo_ge ? `<span class="badge badge-info">${esc(t.grupo_ge)}</span> ` : ""}${esc(ROTULOS_NATUREZA[t.natureza] || t.natureza || "Permanente")}${valTxt ? `<br><span class="hint">${esc(valTxt)}</span>` : ""}</td>
          <td><span class="badge ${t.permite_casa ? "badge-ok" : "badge-warn"}">${t.permite_casa ? "Sim" : "Só bancada"}</span></td>
          <td class="mono">${esc(t.codigo || "-")}</td>
          <td class="mono">${t.controla_quantidade ? `${t.qntd_disponivel} / ${t.qntd_total}` : `${t.n_disponiveis} / ${t.n_itens} itens`}</td>
          <td><span class="badge ${t.ativo ? "badge-ok" : "badge-muted"}">${t.ativo ? "Ativo" : "Inativo"}</span></td>
          <td class="actions">
            <button type="button" class="btn btn-sm" data-action="editar-tipo" data-id="${t.id}">Editar</button>
            ${t.controla_quantidade ? `<button type="button" class="btn btn-sm" data-action="consumo-tipo" data-id="${t.id}">Consumo</button>` : ""}
            ${t.natureza === "kit" ? `<button type="button" class="btn btn-sm" data-action="kit-tipo" data-id="${t.id}">Kit</button>` : ""}
          </td>
        </tr>`;
      }).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum tipo cadastrado.</p>`;
}

function abrirModalTipo(t = null) {
  const qtd = t ? !!t.controla_quantidade : false;
  const permiteCasa = t ? !!t.permite_casa : true;
  const optsGe = `<option value="">Nenhum</option>` +
    GRUPOS_GE.map((g) => `<option value="${g}" ${t && t.grupo_ge === g ? "selected" : ""}>${g}</option>`).join("");
  const natAtual = t ? (t.natureza || "permanente") : "permanente";
  abrirModal(t ? "Editar Tipo" : "Novo Tipo de Item", `
    <form id="form-tipo">
      <div class="field"><label for="f-t-nome">Nome curto (exibido na CYD)</label><input type="text" id="f-t-nome" value="${esc(t ? t.nome : "")}" required></div>
      <div class="field"><label for="f-t-ge">Grupo Tecnológico (Rede Mais Ciência)</label><select id="f-t-ge">${optsGe}</select></div>
      <div class="field"><label for="f-t-nat">Natureza</label>
        <select id="f-t-nat">
          <option value="permanente" ${natAtual === "permanente" ? "selected" : ""}>Permanente (patrimônio)</option>
          <option value="consumivel" ${natAtual === "consumivel" ? "selected" : ""}>Consumível (custeio)</option>
          <option value="kit" ${natAtual === "kit" ? "selected" : ""}>Kit composto (com BOM)</option>
        </select></div>
      <div class="field"><label for="f-t-esp">Especificação técnica (opcional)</label><input type="text" id="f-t-esp" value="${esc(t ? t.especificacao : "")}"></div>
      <div class="field"><label for="f-t-url">URL do guia / Wikiversidade (opcional)</label><input type="url" id="f-t-url" value="${esc(t ? t.url_referencia : "")}" placeholder="https://pt.wikiversity.org/wiki/..."></div>
      <div class="field"><label for="f-t-val">Valor unitário aproximado em centavos (opcional)</label><input type="number" id="f-t-val" min="0" value="${t && t.valor_unitario_centavos != null ? t.valor_unitario_centavos : ""}" placeholder="Ex: 3400 para R$ 34,00"></div>
      <div class="field"><label class="checkbox-inline" for="f-t-casa"><input type="checkbox" id="f-t-casa" ${permiteCasa ? "checked" : ""}> Permite empréstimo para CASA</label></div>
      <div class="field"><label class="checkbox-inline" for="f-t-qtd"><input type="checkbox" id="f-t-qtd" ${qtd ? "checked" : ""}> Controlado por quantidade (caixa de consumíveis/peças)</label></div>
      <div id="campos-qtd" class="${qtd ? "" : "hidden"}">
        <div class="field"><label for="f-t-cod">Código da caixa (QR ou NFC)</label><input type="text" id="f-t-cod" value="${esc(t ? t.codigo : "")}" placeholder="Ex: GE1-R-220"></div>
        <div class="field"><label for="f-t-tot">Quantidade Total</label><input type="number" id="f-t-tot" min="0" value="${t ? t.qntd_total : 0}"></div>
        <div class="field"><label for="f-t-disp">Quantidade Disponível</label><input type="number" id="f-t-disp" min="0" value="${t ? t.qntd_disponivel : 0}"></div>
      </div>
      <div class="field"><label class="checkbox-inline" for="f-t-ativo"><input type="checkbox" id="f-t-ativo" ${!t || t.ativo ? "checked" : ""}> Ativo</label></div>
      <button class="btn btn-primary" type="submit">Salvar</button>
    </form>
  `);

  const chkQtd = document.getElementById("f-t-qtd");
  const boxQtd = document.getElementById("campos-qtd");
  const inpTot = document.getElementById("f-t-tot");
  const inpDisp = document.getElementById("f-t-disp");
  let dispEditadoManualmente = !!t;

  chkQtd.addEventListener("change", () => {
    boxQtd.classList.toggle("hidden", !chkQtd.checked);
  });
  inpDisp.addEventListener("input", () => { dispEditadoManualmente = true; });
  inpTot.addEventListener("input", () => {
    if (!dispEditadoManualmente) inpDisp.value = inpTot.value;
  });

  const form = document.getElementById("form-tipo");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const valRaw = document.getElementById("f-t-val").value.trim();
    const body = {
      nome: document.getElementById("f-t-nome").value,
      grupo_ge: document.getElementById("f-t-ge").value || null,
      natureza: document.getElementById("f-t-nat").value,
      especificacao: document.getElementById("f-t-esp").value,
      url_referencia: document.getElementById("f-t-url").value,
      valor_unitario_centavos: valRaw === "" ? null : Number(valRaw),
      permite_casa: document.getElementById("f-t-casa").checked,
      controla_quantidade: chkQtd.checked,
      codigo: document.getElementById("f-t-cod").value,
      qntd_total: inpTot.value,
      qntd_disponivel: inpDisp.value,
      ativo: document.getElementById("f-t-ativo").checked,
    };
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(t ? `/api/admin/tipos/${t.id}` : "/api/admin/tipos", {
          method: t ? "PUT" : "POST",
          body,
        });
        toast(r.msg);
        fecharModal();
        await carregarTipos();
      } catch (e) { tratarErro(e); }
    });
  });
}

function abrirModalConsumo(t) {
  abrirModal(`Registrar Consumo — ${t.nome}`, `
    <p class="hint">Abate uso pedagógico normal do estoque disponível e total (sem gerar ocorrência de dano/perda). Saldo atual: <strong>${t.qntd_disponivel} / ${t.qntd_total}</strong>.</p>
    <form id="form-consumo">
      <div class="field"><label for="f-cons-qtd">Quantidade consumida</label>
        <input type="number" id="f-cons-qtd" min="1" max="${t.qntd_disponivel}" value="1" required></div>
      <div class="field"><label for="f-cons-obs">Observação (ex.: turma / oficina)</label>
        <input type="text" id="f-cons-obs" placeholder="Ex: Oficina de LEDs turma 8A"></div>
      <button class="btn btn-primary" type="submit">Registrar Consumo</button>
    </form>
  `);
  const form = document.getElementById("form-consumo");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(`/api/admin/tipos/${t.id}/consumo`, {
          method: "POST",
          body: {
            quantidade: Number(document.getElementById("f-cons-qtd").value),
            observacao: document.getElementById("f-cons-obs").value.trim(),
          },
        });
        toast(r.msg);
        fecharModal();
        await carregarTipos();
      } catch (e) { tratarErro(e); }
    });
  });
}

async function abrirModalKit(t) {
  const r = await api(`/api/admin/tipos/${t.id}/kit`);
  const valEst = `R$ ${((r.valor_estimado_centavos || 0) / 100).toFixed(2).replace(".", ",")}`;
  const optsComp = tiposCache.filter((x) => x.id !== t.id)
    .map((x) => `<option value="${x.id}">${esc(x.nome)}</option>`).join("");
  const listaHtml = r.componentes.length
    ? `<div class="table-wrap"><table><thead><tr><th>Caixa</th><th>Componente</th><th>Qtd</th><th></th></tr></thead><tbody>` +
      r.componentes.map((c) => `<tr>
        <td class="mono">${esc(c.caixa || "-")}</td>
        <td>${esc(c.nome)}</td>
        <td class="mono">${c.qtd_padrao}</td>
        <td><button type="button" class="btn btn-danger btn-sm" data-kit-del="${c.id}">Remover</button></td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum componente cadastrado neste kit.</p>`;

  abrirModal(`Composição do Kit — ${t.nome}`, `
    <p class="hint">Valor estimado pela composição: <strong>${esc(valEst)}</strong> (${r.componentes.length} item(ns)).</p>
    ${listaHtml}
    <form id="form-kit-add" class="mt-md">
      <div class="field"><label for="f-kit-comp">Adicionar / atualizar componente</label>
        <select id="f-kit-comp" required>${optsComp}</select></div>
      <div class="inline-form">
        <div class="field"><label for="f-kit-cx">Caixa (ex: 1, 2, 3)</label><input type="text" id="f-kit-cx" placeholder="1"></div>
        <div class="field"><label for="f-kit-qtd">Qtd padrão</label><input type="number" id="f-kit-qtd" min="1" value="1" required></div>
      </div>
      <button class="btn btn-primary" type="submit">Salvar Componente</button>
    </form>
  `);
  document.getElementById("modal-corpo").querySelectorAll("button[data-kit-del]").forEach((b) => {
    b.addEventListener("click", async () => {
      try {
        const resp = await api(`/api/admin/tipos/${t.id}/kit/${b.dataset.kitDel}`, { method: "DELETE" });
        toast(resp.msg);
        await abrirModalKit(t);
      } catch (e) { tratarErro(e); }
    });
  });
  const form = document.getElementById("form-kit-add");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    await comBotaoOcupado(btn, async () => {
      try {
        const resp = await api(`/api/admin/tipos/${t.id}/kit`, {
          method: "POST",
          body: {
            componente_tipo_id: Number(document.getElementById("f-kit-comp").value),
            caixa: document.getElementById("f-kit-cx").value.trim() || null,
            qtd_padrao: Number(document.getElementById("f-kit-qtd").value),
          },
        });
        toast(resp.msg);
        await abrirModalKit(t);
      } catch (e) { tratarErro(e); }
    });
  });
}

// ---------------------------------------------------------------------------
// Aulas
// ---------------------------------------------------------------------------

async function carregarAulas() {
  const signal = cancelarAnterior("aulas");
  const p = paginacao.aulas;
  const r = await api(`/api/admin/aulas?limit=${p.limit}&offset=${p.offset}`, { signal });
  p.total = r.total;
  aulasMap.clear();
  r.aulas.forEach((a) => aulasMap.set(String(a.id), a));

  document.getElementById("lista-aulas").innerHTML = r.aulas.length
    ? `<div class="table-wrap"><table><thead><tr><th>Aula / Extensão</th><th>Docente</th><th>Início / Fim</th><th>Status</th><th>Abertos</th><th>Feedback</th><th>Ações</th></tr></thead><tbody>` +
      r.aulas.map((a) => {
        const atTxt = ROTULOS_ATIVIDADE[a.tipo_atividade] || a.tipo_atividade || "Aula regular";
        const decTxt = a.decisao_encerramento ? (ROTULOS_DECISAO[a.decisao_encerramento] || a.decisao_encerramento) : "";
        return `<tr>
          <td><strong>${esc(a.nome)}</strong><br><span class="hint">${esc(atTxt)}${a.grupo_ge ? " · " + esc(a.grupo_ge) : ""}${a.qtd_estudantes != null ? " · " + a.qtd_estudantes + " estudante(s)" : ""}</span></td>
          <td>${esc(a.docente)}</td>
          <td class="mono">${esc(a.data_inicio)}<br>${esc(a.data_fim || "-")}</td>
          <td>${badgeEstado(a.status)}${decTxt ? `<br><span class="hint">${esc(decTxt)}</span>` : ""}</td>
          <td>${a.qntd_itens_abertos}</td>
          <td>${a.feedback ? `<strong>${esc(a.feedback)}</strong> (${a.feedback_valor}/5)` : `<span class="hint">${a.status === "encerrada" ? "Não informado" : "-"}</span>`}
              ${a.comentario ? `<br><span class="hint break-word">${esc(a.comentario)}</span>` : ""}</td>
          <td class="actions">
            <button type="button" class="btn btn-sm" data-action="editar-aula" data-id="${a.id}">Extensão</button>
            ${a.status === "aberta" ? `<button type="button" class="btn btn-danger btn-sm" data-action="cancelar-aula" data-id="${a.id}">Cancelar</button>` : ""}
          </td>
        </tr>`;
      }).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma aula registrada.</p>`;
  renderPaginacao("pag-aulas", "aulas", carregarAulas);
}

function abrirModalDadosAula(a) {
  const optsAt = Object.entries(ROTULOS_ATIVIDADE)
    .map(([k, v]) => `<option value="${k}" ${(a.tipo_atividade || "aula_regular") === k ? "selected" : ""}>${esc(v)}</option>`).join("");
  const optsGe = `<option value="">Nenhum</option>` +
    GRUPOS_GE.map((g) => `<option value="${g}" ${a.grupo_ge === g ? "selected" : ""}>${g}</option>`).join("");
  abrirModal(`Dados de Extensão — ${a.nome}`, `
    <form id="form-aula-ext">
      <div class="field"><label for="f-a-tipo">Tipo de atividade</label><select id="f-a-tipo">${optsAt}</select></div>
      <div class="field"><label for="f-a-est">Quantidade de estudantes participantes (Público Real Atingido)</label>
        <input type="number" id="f-a-est" min="0" max="10000" value="${a.qtd_estudantes != null ? a.qtd_estudantes : ""}" placeholder="Ex: 30"></div>
      <div class="field"><label for="f-a-ge">Grupo Tecnológico (GE1–GE9)</label><select id="f-a-ge">${optsGe}</select></div>
      <button class="btn btn-primary" type="submit">Salvar Dados</button>
    </form>
  `);
  const form = document.getElementById("form-aula-ext");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const estRaw = document.getElementById("f-a-est").value.trim();
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(`/api/admin/aulas/${a.id}`, {
          method: "PUT",
          body: {
            tipo_atividade: document.getElementById("f-a-tipo").value,
            qtd_estudantes: estRaw === "" ? null : Number(estRaw),
            grupo_ge: document.getElementById("f-a-ge").value || null,
          },
        });
        toast(r.msg);
        fecharModal();
        await carregarAulas();
      } catch (e) { tratarErro(e); }
    });
  });
}

async function abrirModalRelatorioPublico(redeInteira = false) {
  const qs = redeInteira && adminAtual && adminAtual.superadmin ? "?rede=1" : "";
  const r = await api(`/api/admin/relatorios/publico${qs}`, { semEscola: Boolean(qs) });
  const toggleBtn = adminAtual && adminAtual.superadmin
    ? `<div class="actions" style="margin-bottom:0.75rem;">
         <button type="button" class="btn btn-sm ${!redeInteira ? "btn-primary" : ""}" id="btn-rel-esc">Esta escola</button>
         <button type="button" class="btn btn-sm ${redeInteira ? "btn-primary" : ""}" id="btn-rel-rede">Toda a Rede DF</button>
       </div>`
    : "";
  const tbl = r.linhas.length
    ? `<div class="table-wrap"><table><thead><tr><th>Mês</th><th>Escola</th><th>Atividade</th><th>GE</th><th>Aulas</th><th>Estudantes</th></tr></thead><tbody>` +
      r.linhas.map((l) => `<tr>
        <td class="mono">${esc(l.mes)}</td><td>${esc(l.escola)}</td>
        <td>${esc(ROTULOS_ATIVIDADE[l.tipo_atividade] || l.tipo_atividade)}</td>
        <td>${esc(l.grupo_ge || "-")}</td><td class="mono">${l.qtd_atividades}</td>
        <td class="mono"><strong>${l.qtd_estudantes}</strong></td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma atividade com público registrado.</p>`;
  abrirModal("Relatório de Público Atingido (Extensão / SIGAA)", `
    ${toggleBtn}
    <p class="hint">Total: <strong>${r.total_atividades}</strong> atividade(s) · <strong>${r.total_estudantes}</strong> estudante(s) atingido(s).</p>
    ${tbl}
  `);
  const bEsc = document.getElementById("btn-rel-esc");
  const bRede = document.getElementById("btn-rel-rede");
  if (bEsc) bEsc.addEventListener("click", () => abrirModalRelatorioPublico(false).catch(tratarErro));
  if (bRede) bRede.addEventListener("click", () => abrirModalRelatorioPublico(true).catch(tratarErro));
}

async function cancelarAula(id, btn) {
  const ok = await confirmarAcao("Cancelar Aula", "Cancelar esta aula aberta?");
  if (!ok) return;
  await comBotaoOcupado(btn, async () => {
    const r = await api(`/api/admin/aulas/${id}/cancelar`, { method: "POST" });
    toast(r.msg);
    await carregarAulas();
  });
}

// ---------------------------------------------------------------------------
// Ocorrencias
// ---------------------------------------------------------------------------

async function carregarOcorrencias() {
  const signal = cancelarAnterior("ocorrencias");
  const p = paginacao.ocorrencias;
  const abertas = document.getElementById("filtro-oco-abertas").checked ? "1" : "0";
  const r = await api(`/api/admin/ocorrencias?abertas=${abertas}&limit=${p.limit}&offset=${p.offset}`, { signal });
  p.total = r.total;
  if (p.offset > 0 && p.offset >= p.total) {
    p.offset = Math.max(0, Math.floor((p.total - 1) / p.limit) * p.limit);
    return carregarOcorrencias();
  }
  ocorrenciasMap.clear();
  r.ocorrencias.forEach((o) => ocorrenciasMap.set(String(o.id), o));

  document.getElementById("lista-ocorrencias").innerHTML = r.ocorrencias.length
    ? `<div class="table-wrap"><table><thead><tr><th>Data</th><th>Item</th><th>Tipo</th><th>Qtd</th><th>Registrado por</th><th>Status</th><th>Ações</th></tr></thead><tbody>` +
      r.ocorrencias.map((o) => `<tr>
        <td class="mono">${esc(o.data)}</td>
        <td><strong>${esc(o.item)}</strong>${o.descricao ? `<br><span class="hint break-word">${esc(o.descricao)}</span>` : ""}</td>
        <td>${esc(o.tipo)}</td><td>${o.quantidade_resolvida}/${o.quantidade}</td>
        <td>${esc(o.registrado_por_nome)}</td>
        <td>${badgeEstado(o.status_resolucao)}${o.resolucao ? `<br><span class="hint break-word">${esc(o.resolucao)}</span>` : ""}</td>
        <td class="actions">${o.status_resolucao !== "resolvida"
          ? `<button type="button" class="btn btn-ok btn-sm" data-action="modal-resolver-oco" data-id="${o.id}" data-acao="retornar">Retornar</button>
             <button type="button" class="btn btn-danger btn-sm" data-action="modal-resolver-oco" data-id="${o.id}" data-acao="baixa">Dar baixa</button>`
          : "-"}</td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma ocorrência registrada.</p>`;
  renderPaginacao("pag-ocorrencias", "ocorrencias", carregarOcorrencias);
}

function abrirModalResolverOco(o, acaoInicial) {
  abrirModal(`Resolver Ocorrência #${o.id}`, `
    <p class="hint"><strong>Item:</strong> ${esc(o.item)} (${esc(o.tipo)} — ${o.quantidade_resolvida}/${o.quantidade})</p>
    <form id="form-resolver-oco">
      <div class="field"><label for="f-oco-acao">Ação</label>
        <select id="f-oco-acao">
          <option value="retornar" ${acaoInicial === "retornar" ? "selected" : ""}>Retornar item ao estoque disponível</option>
          <option value="baixa" ${acaoInicial === "baixa" ? "selected" : ""}>Dar baixa definitiva / descarte</option>
        </select></div>
      <div class="field"><label for="f-oco-texto">Justificativa / detalhe da resolução</label>
        <textarea id="f-oco-texto" rows="3" placeholder="Ex: Consertado na bancada e testado OK"></textarea></div>
      <button class="btn btn-primary" type="submit">Confirmar Resolução</button>
    </form>
  `);
  const form = document.getElementById("form-resolver-oco");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(`/api/admin/ocorrencias/${o.id}/resolver`, {
          method: "POST",
          body: {
            acao: document.getElementById("f-oco-acao").value,
            texto: document.getElementById("f-oco-texto").value.trim(),
          },
        });
        toast(r.msg);
        fecharModal();
        await Promise.all([carregarOcorrencias(), carregarResumo()]);
      } catch (e) { tratarErro(e); }
    });
  });
}

// ---------------------------------------------------------------------------
// Usuarios
// ---------------------------------------------------------------------------

async function carregarUsuarios() {
  const signal = cancelarAnterior("usuarios");
  const { usuarios } = await api("/api/admin/usuarios", { signal });
  usuariosMap.clear();
  usuarios.forEach((u) => usuariosMap.set(String(u.id), u));

  document.getElementById("lista-usuarios").innerHTML = usuarios.length
    ? `<div class="table-wrap"><table><thead><tr><th>Nome</th><th>Perfil</th><th>Tag NFC</th><th>Status</th><th>Ações</th></tr></thead><tbody>` +
      usuarios.map((u) => `<tr>
        <td><strong>${esc(u.nome)}</strong>${u.rede ? ` <span class="badge badge-info">Rede DF</span>` : ""}</td>
        <td>${esc(ROTULOS_PERFIL[u.tipo] || u.tipo)}</td>
        <td class="mono">${esc(u.tag_nfc)}</td>
        <td><span class="badge ${u.ativo ? "badge-ok" : "badge-muted"}">${u.ativo ? "Ativo" : "Inativo"}</span></td>
        <td class="actions">
          <button type="button" class="btn btn-sm" data-action="editar-usuario" data-id="${u.id}">Editar</button>
          ${!String(u.tag_nfc || "").startsWith("ANON-")
            ? `<button type="button" class="btn btn-danger btn-sm" data-action="anonimizar-usuario" data-id="${u.id}">Anonimizar (LGPD)</button>`
            : ""}
        </td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum usuário cadastrado.</p>`;
}

function abrirModalUsuario(u = null) {
  const ehSuper = Boolean(adminAtual && adminAtual.superadmin);
  abrirModal(u ? "Editar Usuário" : "Novo Usuário", `
    <form id="form-usuario">
      <div class="field"><label for="f-u-nome">Nome</label><input type="text" id="f-u-nome" value="${esc(u ? u.nome : "")}" required></div>
      <div class="field"><label for="f-u-tipo">Perfil</label>
        <select id="f-u-tipo">
          <option value="docente" ${u && u.tipo === "docente" ? "selected" : ""}>Docente (Professor)</option>
          <option value="monitor" ${u && u.tipo === "monitor" ? "selected" : ""}>Monitor</option>
          <option value="admin" ${u && u.tipo === "admin" ? "selected" : ""}>Administrador</option>
        </select></div>
      <div class="field"><label for="f-u-tag">UID do Crachá NFC</label>
        <input type="text" id="f-u-tag" value="${esc(u ? u.tag_nfc : "")}" placeholder="Ex: 4D:87:4E:07" required></div>
      ${ehSuper ? `<div class="field"><label class="checkbox-inline" for="f-u-rede"><input type="checkbox" id="f-u-rede" ${u && u.rede ? "checked" : ""}> Usuário itinerante (aceito em todas as escolas da Rede DF)</label></div>` : ""}
      <div class="field"><label class="checkbox-inline" for="f-u-ativo"><input type="checkbox" id="f-u-ativo" ${!u || u.ativo ? "checked" : ""}> Ativo</label></div>
      <button class="btn btn-primary" type="submit">Salvar</button>
    </form>
  `);
  const form = document.getElementById("form-usuario");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const body = {
      nome: document.getElementById("f-u-nome").value,
      tipo: document.getElementById("f-u-tipo").value,
      tag_nfc: document.getElementById("f-u-tag").value,
      ativo: document.getElementById("f-u-ativo").checked,
    };
    const chkRede = document.getElementById("f-u-rede");
    if (chkRede) body.rede = chkRede.checked;
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(u ? `/api/admin/usuarios/${u.id}` : "/api/admin/usuarios", {
          method: u ? "PUT" : "POST",
          body,
        });
        toast(r.msg);
        fecharModal();
        await carregarUsuarios();
      } catch (e) { tratarErro(e); }
    });
  });
}

async function anonimizarUsuario(id, btn) {
  const ok = await confirmarAcao(
    "Anonimizar Usuário (LGPD)",
    "Anonimizar permanentemente nome e tag NFC deste usuário conforme LGPD Art. 18? Esta ação não pode ser desfeita."
  );
  if (!ok) return;
  await comBotaoOcupado(btn, async () => {
    const r = await api(`/api/admin/usuarios/${id}/anonimizar`, { method: "POST" });
    toast(r.msg);
    await carregarUsuarios();
  });
}

// ---------------------------------------------------------------------------
// Conferencias
// ---------------------------------------------------------------------------

async function carregarConferencias() {
  const signal = cancelarAnterior("conferencias");
  const { conferencias } = await api("/api/admin/conferencias", { signal });
  document.getElementById("box-faltantes").classList.add("hidden");
  document.getElementById("lista-conferencias").innerHTML = conferencias.length
    ? `<div class="table-wrap"><table><thead><tr><th>#</th><th>Operador</th><th>Início</th><th>Fim</th><th>Status</th><th>Lidos / Esp.</th><th>Faltantes</th><th></th></tr></thead><tbody>` +
      conferencias.map((c) => `<tr>
        <td>${c.id}</td><td>${esc(c.usuario_nome)}</td>
        <td class="mono">${esc(c.iniciada_em)}</td><td class="mono">${esc(c.encerrada_em || "-")}</td>
        <td>${badgeEstado(c.status)}</td>
        <td class="mono">${c.total_lido != null ? `${c.total_lido} / ${c.total_esperado}` : "-"}</td>
        <td>${c.faltantes}</td>
        <td>${c.faltantes > 0 ? `<button type="button" class="btn btn-sm" data-action="ver-faltantes" data-id="${c.id}">Ver faltantes</button>` : ""}</td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma conferência realizada. Inicie uma no menu CONFERIR do terminal Kiosk.</p>`;
}

async function verFaltantes(id) {
  const { faltantes } = await api(`/api/admin/conferencias/${id}/faltantes`);
  document.getElementById("faltantes-titulo").textContent = "#" + id;
  document.getElementById("box-faltantes").classList.remove("hidden");
  document.getElementById("lista-faltantes").innerHTML = `<div class="table-wrap"><table><thead><tr><th>Item</th><th>Tipo</th><th>Estado atual</th><th>NFC / QR</th></tr></thead><tbody>` +
    faltantes.map((f) => `<tr><td>${esc(f.rotulo)}</td><td>${esc(f.tipo_nome)}</td><td>${badgeEstado(f.estado)}</td>
      <td class="mono">${esc(f.tag_nfc || f.qr_code || "-")}</td></tr>`).join("") + `</tbody></table></div>`;
}

// ---------------------------------------------------------------------------
// Historico
// ---------------------------------------------------------------------------

async function carregarHistorico() {
  const signal = cancelarAnterior("historico");
  const busca = encodeURIComponent(document.getElementById("filtro-hist-busca").value.trim());
  const tipo = encodeURIComponent(document.getElementById("filtro-hist-tipo").value);
  const p = paginacao.historico;
  const r = await api(`/api/admin/historico?busca=${busca}&tipo=${tipo}&limit=${p.limit}&offset=${p.offset}`, { signal });
  p.total = r.total;

  document.getElementById("lista-historico").innerHTML = r.historico.length
    ? `<div class="table-wrap"><table><thead><tr><th>Data Evento</th><th>Tipo</th><th>Item</th><th>Operador</th><th>Turma / Modalidade</th><th>Obs.</th></tr></thead><tbody>` +
      r.historico.map((h) => `<tr>
        <td class="mono">${esc(h.data)}${h.recebido_em && h.recebido_em !== h.data ? `<br><span class="hint">Sync: ${esc(h.recebido_em)}</span>` : ""}</td>
        <td>${badgeEstado(h.tipo)}</td>
        <td>${esc(h.item || "-")}${h.quantidade ? ` (${h.quantidade}x)` : ""}</td>
        <td>${esc(h.operador || "-")}</td>
        <td>${esc([h.modalidade, h.leitor].filter(Boolean).join(" / ") || "-")}${h.turma_beneficiario ? `<br><span class="hint">Turma: ${esc(h.turma_beneficiario)}</span>` : ""}</td>
        <td class="break-word">${esc(h.observacao || "")}</td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum registro encontrado.</p>`;
  renderPaginacao("pag-historico", "historico", carregarHistorico);
}

// ---------------------------------------------------------------------------
// Auditoria & Reconhecimento
// ---------------------------------------------------------------------------

async function carregarAuditoria() {
  const signal = cancelarAnterior("auditoria");
  const p = paginacao.auditoria;
  const alertas = document.getElementById("filtro-aud-alertas").checked ? "1" : "0";
  const r = await api(`/api/admin/auditoria?alertas=${alertas}&limit=${p.limit}&offset=${p.offset}`, { signal });
  p.total = r.total;
  if (p.offset > 0 && p.offset >= p.total) {
    p.offset = Math.max(0, Math.floor((p.total - 1) / p.limit) * p.limit);
    return carregarAuditoria();
  }

  document.getElementById("lista-auditoria").innerHTML = r.auditoria.length
    ? `<div class="table-wrap"><table><thead><tr><th>Data</th><th>Evento</th><th>Usuário / Admin</th><th>Detalhe</th><th>Alerta / Reconhecimento</th></tr></thead><tbody>` +
      r.auditoria.map((a) => {
        const ator = [a.usuario_nome, a.admin_usuario ? `admin:${a.admin_usuario}` : ""].filter(Boolean).join(" / ") || "-";
        const recHtml = a.alerta_central
          ? `<button type="button" class="btn btn-sm btn-ok" data-action="modal-reconhecer" data-id="${a.id}">Reconhecer</button>`
          : (a.reconhecido_em ? `<span class="hint">OK por ${esc(a.reconhecido_por || "admin")} em ${esc(a.reconhecido_em)}${a.justificativa ? `<br>${esc(a.justificativa)}` : ""}</span>` : "-");
        return `<tr>
          <td class="mono">${esc(a.data)}</td>
          <td>${esc(a.evento)}</td>
          <td>${esc(ator)}</td>
          <td class="mono break-word">${esc(a.detalhe || "-")}</td>
          <td>${recHtml}</td>
        </tr>`;
      }).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum evento de auditoria.</p>`;
  renderPaginacao("pag-auditoria", "auditoria", carregarAuditoria);
}

function abrirModalReconhecer(audId) {
  abrirModal(`Reconhecer Alerta #${audId}`, `
    <form id="form-reconhecer">
      <div class="field"><label for="f-rec-just">Justificativa do reconhecimento (opcional, registrado de forma imutável)</label>
        <textarea id="f-rec-just" rows="3" placeholder="Ex: Verificado com o professor responsável da turma"></textarea></div>
      <button class="btn btn-ok" type="submit">Confirmar Reconhecimento</button>
    </form>
  `);
  const form = document.getElementById("form-reconhecer");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(`/api/admin/auditoria/${audId}/reconhecer`, {
          method: "POST",
          body: { justificativa: document.getElementById("f-rec-just").value.trim() },
        });
        toast(r.msg);
        fecharModal();
        await Promise.all([carregarAuditoria(), carregarResumo()]);
      } catch (e) { tratarErro(e); }
    });
  });
}

// ---------------------------------------------------------------------------
// Quarentena de Sync
// ---------------------------------------------------------------------------

async function carregarQuarentena() {
  const signal = cancelarAnterior("quarentena");
  const p = paginacao.quarentena;
  const abertas = document.getElementById("filtro-quar-abertas").checked ? "1" : "0";
  const r = await api(`/api/admin/quarentena?abertas=${abertas}&limit=${p.limit}&offset=${p.offset}`, { signal });
  p.total = r.total;
  if (p.offset > 0 && p.offset >= p.total) {
    p.offset = Math.max(0, Math.floor((p.total - 1) / p.limit) * p.limit);
    return carregarQuarentena();
  }
  quarentenaMap.clear();
  r.quarentena.forEach((q) => quarentenaMap.set(String(q.id), q));

  document.getElementById("lista-quarentena").innerHTML = r.quarentena.length
    ? `<div class="table-wrap"><table><thead><tr><th>Recebido / Evento</th><th>Disp. / Op</th><th>Tag Enviada</th><th>Erro / Payload</th><th>Status</th></tr></thead><tbody>` +
      r.quarentena.map((q) => `<tr>
        <td class="mono">${esc(q.recebido_em)}<br><span class="hint">Ev: ${esc(q.data_evento || "-")}</span></td>
        <td class="mono">${esc(q.dispositivo_id || "-")}<br>${esc(q.op || "-")}</td>
        <td class="mono">${esc(q.usuario_tag || "(vazia)")}</td>
        <td class="break-word"><strong>${esc(q.erro)}</strong><br><span class="mono hint">${esc(q.payload || "")}</span></td>
        <td>${q.resolvida
          ? `<span class="badge badge-ok">Resolvida</span><br><span class="hint">${esc(q.resolucao || "")}</span>`
          : `<button type="button" class="btn btn-sm btn-ok" data-action="modal-quarentena" data-id="${q.id}">Resolver</button>`}</td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhum evento em quarentena.</p>`;
  renderPaginacao("pag-quarentena", "quarentena", carregarQuarentena);
}

function abrirModalQuarentena(q) {
  abrirModal(`Resolver Evento em Quarentena #${q.id}`, `
    <p class="hint"><strong>UUID:</strong> <span class="mono">${esc(q.uuid)}</span><br><strong>Motivo:</strong> ${esc(q.erro)}</p>
    <form id="form-quarentena">
      <div class="field"><label for="f-q-res">Ação tomada / justificativa</label>
        <textarea id="f-q-res" rows="3" placeholder="Ex: Crachá cadastrado posteriormente e movimentação validada manualmente"></textarea></div>
      <button class="btn btn-primary" type="submit">Marcar como Resolvido</button>
    </form>
  `);
  const form = document.getElementById("form-quarentena");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(`/api/admin/quarentena/${q.id}/resolver`, {
          method: "POST",
          body: { resolucao: document.getElementById("f-q-res").value.trim() },
        });
        toast(r.msg);
        fecharModal();
        await Promise.all([carregarQuarentena(), carregarResumo()]);
      } catch (e) { tratarErro(e); }
    });
  });
}

// ---------------------------------------------------------------------------
// Configuracao, Escolas DF & Simulador
// ---------------------------------------------------------------------------

async function carregarConfig() {
  const signal = cancelarAnterior("config");
  const r = await api("/api/admin/config", { signal });
  const somenteLeitura = Boolean(r.somente_leitura);
  document.getElementById("cfg-ttl-sessao").value = r.config.ttl_sessao_minutos || 5;
  document.getElementById("cfg-ttl-aut").value = r.config.ttl_autorizacao_horas || 2;
  document.getElementById("cfg-prazo-casa").value = r.config.prazo_casa_dias || 7;
  document.getElementById("cfg-devolucao-expressa").checked = (r.config.devolucao_expressa ?? "1") === "1";
  document.getElementById("cfg-feedback-obrig").checked = (r.config.feedback_obrigatorio ?? "0") === "1";
  document.getElementById("cfg-bloquear-atraso").checked = (r.config.bloquear_casa_atrasado ?? "1") === "1";
  document.querySelectorAll("#form-config input, #form-config button").forEach((el) => {
    el.disabled = somenteLeitura;
  });

  const esquema = r.esquema || "http";
  const ips = (r.ips && r.ips.length ? r.ips : ["<IP-DESTE-PC>"]);
  const urls = ips.map((ip) => `#define SERVER_URL "${esquema}://${ip}:${r.porta}"`).join("\n");
  const linhaChave = r.api_key ? `\n#define API_KEY    "${r.api_key}"` : "\n// API_KEY global visível apenas para superadmin da rede";
  document.getElementById("info-conexao").textContent = `${urls}${linhaChave}`;

  if (adminAtual && adminAtual.superadmin) {
    await Promise.all([carregarEscolas(), carregarAdmins()]);
  }
}

async function carregarEscolas() {
  const { escolas } = await api("/api/admin/escolas", { semEscola: true });
  escolasCache = escolas;
  escolasMap.clear();
  escolas.forEach((e) => escolasMap.set(String(e.id), e));

  const sel = document.getElementById("seletor-escola");
  sel.innerHTML = escolas.map((e) => `<option value="${e.id}">${esc(e.codigo)} — ${esc(e.nome)}</option>`).join("");
  sel.value = String(escolaAtual);
  sel.disabled = escolas.length <= 1;
  atualizarTituloSeletorEscola();

  document.getElementById("lista-escolas").innerHTML = escolas.length
    ? `<div class="table-wrap"><table><thead><tr><th>Código</th><th>Nome / RA</th><th>Tipo</th><th></th></tr></thead><tbody>` +
      escolas.map((e) => `<tr><td class="mono">${esc(e.codigo)}</td>
        <td>${esc(e.nome)}${e.regiao_administrativa ? `<br><span class="hint">${esc(e.regiao_administrativa)}${e.codigo_inep ? " · INEP " + esc(e.codigo_inep) : ""}</span>` : ""}</td>
        <td>${esc(ROTULOS_TIPO_ESCOLA[e.tipo] || e.tipo || "Escola")}</td>
        <td><button type="button" class="btn btn-sm" data-action="editar-escola" data-id="${e.id}">Editar</button></td></tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma escola cadastrada.</p>`;
}

function abrirModalEscola(e = null) {
  const tipoAtual = e ? (e.tipo || "escola") : "escola";
  abrirModal(e ? "Editar Escola" : "Nova Escola (Rede DF)", `
    <form id="form-escola">
      <div class="field"><label for="f-esc-cod">Código (ex: CEF12-TAG, UNB-DARCY)</label>
        <input type="text" id="f-esc-cod" value="${esc(e ? e.codigo : "")}" required></div>
      <div class="field"><label for="f-esc-nome">Nome da Escola / Laboratório</label>
        <input type="text" id="f-esc-nome" value="${esc(e ? e.nome : "")}" required></div>
      <div class="field"><label for="f-esc-tipo">Tipo</label>
        <select id="f-esc-tipo">
          <option value="escola" ${tipoAtual === "escola" ? "selected" : ""}>Escola</option>
          <option value="universidade" ${tipoAtual === "universidade" ? "selected" : ""}>Universidade</option>
          <option value="laboratorio" ${tipoAtual === "laboratorio" ? "selected" : ""}>Laboratório</option>
        </select></div>
      <div class="field"><label for="f-esc-ra">Região Administrativa (opcional)</label>
        <input type="text" id="f-esc-ra" value="${esc(e ? e.regiao_administrativa : "")}" placeholder="Ex: Taguatinga"></div>
      <div class="field"><label for="f-esc-inep">Código INEP (opcional)</label>
        <input type="text" id="f-esc-inep" value="${esc(e ? e.codigo_inep : "")}" placeholder="8 dígitos"></div>
      <button class="btn btn-primary" type="submit">Salvar Escola</button>
    </form>
  `);
  const form = document.getElementById("form-escola");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(e ? `/api/admin/escolas/${e.id}` : "/api/admin/escolas", {
          method: e ? "PUT" : "POST",
          body: {
            codigo: document.getElementById("f-esc-cod").value,
            nome: document.getElementById("f-esc-nome").value,
            tipo: document.getElementById("f-esc-tipo").value,
            regiao_administrativa: document.getElementById("f-esc-ra").value,
            codigo_inep: document.getElementById("f-esc-inep").value,
          },
          semEscola: true,
        });
        toast(r.msg);
        fecharModal();
        await carregarEscolas();
      } catch (err) { tratarErro(err); }
    });
  });
}

async function carregarAdmins() {
  const { admins } = await api("/api/admin/admins", { semEscola: true });
  adminsMap.clear();
  admins.forEach((a) => adminsMap.set(String(a.id), a));

  document.getElementById("lista-admins").innerHTML = admins.length
    ? `<div class="table-wrap"><table><thead><tr><th>Usuário</th><th>Escopo</th><th>Status</th><th></th></tr></thead><tbody>` +
      admins.map((a) => `<tr>
        <td><strong>${esc(a.usuario)}</strong><br><span class="hint">${esc(a.nome)}</span></td>
        <td>${a.escola_id ? esc(a.escola_nome || ("Escola #" + a.escola_id)) : `<span class="badge badge-info">Rede DF</span>`}</td>
        <td><span class="badge ${a.ativo ? "badge-ok" : "badge-muted"}">${a.ativo ? "ativo" : "inativo"}</span></td>
        <td><button type="button" class="btn btn-sm" data-action="editar-admin" data-id="${a.id}">Editar</button></td>
      </tr>`).join("") + `</tbody></table></div>`
    : `<p class="empty">Nenhuma conta cadastrada.</p>`;
}

function abrirModalAdmin(a = null) {
  const optsEsc = `<option value="">Superadmin (Todas as escolas da rede — ${escolasCache.length})</option>` +
    escolasCache.map((e) => `<option value="${e.id}" ${a && a.escola_id === e.id ? "selected" : ""}>${esc(e.codigo)} — ${esc(e.nome)}</option>`).join("");
  abrirModal(a ? "Editar Conta Admin" : "Nova Conta Administrativa", `
    <form id="form-admin-conta">
      <div class="field"><label for="f-adm-user">Usuário de login</label>
        <input type="text" id="f-adm-user" value="${esc(a ? a.usuario : "")}" required></div>
      <div class="field"><label for="f-adm-nome">Nome completo</label>
        <input type="text" id="f-adm-nome" value="${esc(a ? a.nome : "")}" required></div>
      <div class="field"><label for="f-adm-esc">Escola vinculada</label>
        <select id="f-adm-esc">${optsEsc}</select></div>
      <div class="field"><label for="f-adm-senha">${a ? "Nova senha (deixe vazio para manter)" : "Senha inicial (mínimo 6 caracteres)"}</label>
        <input type="password" id="f-adm-senha" ${a ? "" : "required"} minlength="6"></div>
      <div class="field"><label class="checkbox-inline" for="f-adm-ativo"><input type="checkbox" id="f-adm-ativo" ${!a || a.ativo ? "checked" : ""}> Ativa</label></div>
      <button class="btn btn-primary" type="submit">Salvar Conta</button>
    </form>
  `);
  const form = document.getElementById("form-admin-conta");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const escVal = document.getElementById("f-adm-esc").value;
    const body = {
      usuario: document.getElementById("f-adm-user").value,
      nome: document.getElementById("f-adm-nome").value,
      escola_id: escVal ? Number(escVal) : null,
      senha: document.getElementById("f-adm-senha").value,
      ativo: document.getElementById("f-adm-ativo").checked,
    };
    await comBotaoOcupado(btn, async () => {
      try {
        const r = await api(a ? `/api/admin/admins/${a.id}` : "/api/admin/admins", {
          method: a ? "PUT" : "POST",
          body,
          semEscola: true,
        });
        toast(r.msg);
        fecharModal();
        await carregarAdmins();
      } catch (err) { tratarErro(err); }
    });
  });
}

async function salvarConfig(ev) {
  ev.preventDefault();
  const btn = ev.target.querySelector('button[type="submit"]');
  await comBotaoOcupado(btn, async () => {
    try {
      const r = await api("/api/admin/config", {
        method: "PUT",
        body: {
          ttl_sessao_minutos: document.getElementById("cfg-ttl-sessao").value,
          ttl_autorizacao_horas: document.getElementById("cfg-ttl-aut").value,
          prazo_casa_dias: document.getElementById("cfg-prazo-casa").value,
          devolucao_expressa: document.getElementById("cfg-devolucao-expressa").checked,
          feedback_obrigatorio: document.getElementById("cfg-feedback-obrig").checked,
          bloquear_casa_atrasado: document.getElementById("cfg-bloquear-atraso").checked,
        },
      });
      toast(r.msg);
    } catch (e) { tratarErro(e); }
  });
}

async function simularLeitura(ev) {
  ev.preventDefault();
  const btn = ev.target.querySelector('button[type="submit"]');
  const input = document.getElementById("sim-codigo");
  const consumida = document.getElementById("sim-consumida").checked;
  await comBotaoOcupado(btn, async () => {
    try {
      await api("/api/admin/leitura", {
        method: "POST",
        body: { codigo: input.value.trim(), origem: "qr", consumida },
      });
      toast("Leitura enviada: " + input.value.trim());
      input.value = "";
    } catch (e) { tratarErro(e); }
  });
}

async function baixarArquivoAutenticado(url, nomePadrao) {
  let res;
  try {
    res = await fetch(url, { credentials: "same-origin", headers: { "X-Requested-With": "DEX0199" } });
  } catch (_) {
    toast("Sem conexão com o servidor", true);
    return;
  }
  if (res.status === 401) {
    mostrarTelaLogin("Sessão expirada. Faça login novamente.");
    return;
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({ msg: "Erro HTTP " + res.status }));
    toast(err.msg || ("Erro HTTP " + res.status), true);
    return;
  }
  const cd = res.headers.get("Content-Disposition") || "";
  const m = cd.match(/filename="([^"]+)"/);
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = m ? m[1] : nomePadrao;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}

function exportarCsv(entidade) {
  baixarArquivoAutenticado(urlComEscola(`/api/admin/exportar/${entidade}.csv`), `dex0199-${entidade}.csv`);
}

// ---------------------------------------------------------------------------
// Modal acessivel (Escape + focus trap + restauracao de foco + confirmacao)
// ---------------------------------------------------------------------------

function _focaveisModal() {
  const box = document.getElementById("modal-box");
  return Array.from(box.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'))
    .filter((el) => el.offsetParent !== null);
}

function abrirModal(titulo, html) {
  if (document.getElementById("modal-overlay").classList.contains("hidden")) {
    modalUltimoFoco = document.activeElement;
  }
  document.getElementById("modal-titulo").textContent = titulo;
  document.getElementById("modal-corpo").innerHTML = html;
  const ov = document.getElementById("modal-overlay");
  ov.classList.remove("hidden");
  const primeiro = ov.querySelector("input, select, textarea, button:not(#btn-modal-fechar)");
  if (primeiro) primeiro.focus();
}

function fecharModal() {
  const ov = document.getElementById("modal-overlay");
  if (ov) ov.classList.add("hidden");
  if (modalUltimoFoco && typeof modalUltimoFoco.focus === "function") {
    try { modalUltimoFoco.focus(); } catch (_) {}
  }
  modalUltimoFoco = null;
}

function confirmarAcao(titulo, mensagem) {
  return new Promise((resolve) => {
    let decidido = false;
    const concluir = (ok) => {
      if (decidido) return;
      decidido = true;
      fecharModal();
      resolve(ok);
    };
    abrirModal(titulo, `
      <p class="hint">${esc(mensagem)}</p>
      <div class="actions" style="justify-content:flex-end;margin-top:1rem;">
        <button type="button" class="btn" id="btn-conf-nao">Cancelar</button>
        <button type="button" class="btn btn-danger" id="btn-conf-sim">Confirmar</button>
      </div>
    `);
    document.getElementById("btn-conf-nao").addEventListener("click", () => concluir(false));
    document.getElementById("btn-conf-sim").addEventListener("click", () => concluir(true));
    document.getElementById("btn-modal-fechar").addEventListener("click", () => concluir(false), { once: true });
  });
}

// ---------------------------------------------------------------------------
// Registro central de eventos (ZERO handlers inline!)
// ---------------------------------------------------------------------------

function registrarEventos() {
  document.getElementById("form-login").addEventListener("submit", fazerLogin);
  document.getElementById("btn-sair").addEventListener("click", fazerLogout);
  document.getElementById("btn-backup").addEventListener("click", () => baixarArquivoAutenticado("/backup.db", "dex0199-backup.db"));
  document.getElementById("btn-alterar-senha").addEventListener("click", abrirModalTrocarSenha);
  document.getElementById("btn-banner-trocar-senha").addEventListener("click", abrirModalTrocarSenha);

  document.getElementById("seletor-escola").addEventListener("change", (ev) => {
    escolaAtual = Number(ev.target.value) || 1;
    atualizarTituloSeletorEscola();
    tiposCache = [];
    const selTipo = document.getElementById("filtro-item-tipo");
    if (selTipo) selTipo.value = "";
    Object.values(paginacao).forEach((p) => { p.offset = 0; });
    ultimaAssinaturaLeituras = "";
    carregarAba(abaAtual);
    if (abaAtual !== "resumo") carregarResumo().catch(() => {});
  });

  const navBtns = Array.from(document.querySelectorAll("#nav-tabs .nav-btn"));
  navBtns.forEach((btn, idx) => {
    btn.addEventListener("click", () => selecionarAba(btn.dataset.tab));
    btn.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowDown" || ev.key === "ArrowRight") {
        ev.preventDefault();
        const prox = navBtns[(idx + 1) % navBtns.length];
        prox.focus();
        selecionarAba(prox.dataset.tab);
      } else if (ev.key === "ArrowUp" || ev.key === "ArrowLeft") {
        ev.preventDefault();
        const ant = navBtns[(idx - 1 + navBtns.length) % navBtns.length];
        ant.focus();
        selecionarAba(ant.dataset.tab);
      }
    });
  });

  // Botoes de acao das barras de titulo
  document.getElementById("btn-atualizar-emp").addEventListener("click", () => carregarEmprestimos().catch(tratarErro));
  document.getElementById("btn-export-emp").addEventListener("click", () => exportarCsv("emprestimos"));
  document.getElementById("btn-novo-item").addEventListener("click", () => abrirModalItem());
  document.getElementById("btn-export-itens").addEventListener("click", () => exportarCsv("itens"));
  document.getElementById("btn-imprimir-qr").addEventListener("click", () => imprimirEtiquetasQR().catch(tratarErro));
  document.getElementById("btn-novo-tipo").addEventListener("click", () => abrirModalTipo());
  document.getElementById("btn-rel-publico").addEventListener("click", () => abrirModalRelatorioPublico(false).catch(tratarErro));
  document.getElementById("btn-atualizar-aulas").addEventListener("click", () => carregarAulas().catch(tratarErro));
  document.getElementById("btn-export-aulas").addEventListener("click", () => exportarCsv("aulas"));
  document.getElementById("btn-export-oco").addEventListener("click", () => exportarCsv("ocorrencias"));
  document.getElementById("btn-novo-usuario").addEventListener("click", () => abrirModalUsuario());
  document.getElementById("btn-atualizar-conf").addEventListener("click", () => carregarConferencias().catch(tratarErro));
  document.getElementById("btn-export-hist").addEventListener("click", () => exportarCsv("historico"));
  document.getElementById("btn-nova-escola").addEventListener("click", () => abrirModalEscola());
  document.getElementById("btn-novo-admin").addEventListener("click", () => abrirModalAdmin());

  // Filtros com debounce (250ms) e reset de pagina
  const debItens = debounce(() => { paginacao.itens.offset = 0; carregarItens().catch(tratarErro); }, 250);
  document.getElementById("filtro-item-busca").addEventListener("input", debItens);
  document.getElementById("filtro-item-tipo").addEventListener("change", () => { paginacao.itens.offset = 0; carregarItens().catch(tratarErro); });
  document.getElementById("filtro-item-estado").addEventListener("change", () => { paginacao.itens.offset = 0; carregarItens().catch(tratarErro); });

  const debHist = debounce(() => { paginacao.historico.offset = 0; carregarHistorico().catch(tratarErro); }, 250);
  document.getElementById("filtro-hist-busca").addEventListener("input", debHist);
  document.getElementById("filtro-hist-tipo").addEventListener("change", () => { paginacao.historico.offset = 0; carregarHistorico().catch(tratarErro); });

  document.getElementById("filtro-oco-abertas").addEventListener("change", () => { paginacao.ocorrencias.offset = 0; carregarOcorrencias().catch(tratarErro); });
  document.getElementById("filtro-aud-alertas").addEventListener("change", () => { paginacao.auditoria.offset = 0; carregarAuditoria().catch(tratarErro); });
  document.getElementById("filtro-quar-abertas").addEventListener("change", () => { paginacao.quarentena.offset = 0; carregarQuarentena().catch(tratarErro); });

  // Formularios fixos
  document.getElementById("form-config").addEventListener("submit", salvarConfig);
  document.getElementById("form-simular").addEventListener("submit", simularLeitura);

  // Modal: fechar por botao, tecla Escape, ou mousedown+click fora da caixa
  const overlay = document.getElementById("modal-overlay");
  document.getElementById("btn-modal-fechar").addEventListener("click", fecharModal);
  overlay.addEventListener("mousedown", (ev) => { modalOverlayMouseDown = (ev.target === overlay); });
  overlay.addEventListener("click", (ev) => {
    if (ev.target === overlay && modalOverlayMouseDown) fecharModal();
    modalOverlayMouseDown = false;
  });
  document.addEventListener("keydown", (ev) => {
    if (overlay.classList.contains("hidden")) return;
    if (ev.key === "Escape") {
      fecharModal();
    } else if (ev.key === "Tab") {
      const foc = _focaveisModal();
      if (!foc.length) return;
      const primeiro = foc[0];
      const ultimo = foc[foc.length - 1];
      if (ev.shiftKey && document.activeElement === primeiro) {
        ev.preventDefault();
        ultimo.focus();
      } else if (!ev.shiftKey && document.activeElement === ultimo) {
        ev.preventDefault();
        primeiro.focus();
      }
    }
  });

  // Delegacao global para botoes de tabela (data-action / data-id)
  document.getElementById("app-shell").addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-action]");
    if (!btn) return;
    const acao = btn.dataset.action;
    const id = btn.dataset.id;

    if (acao === "copiar-codigo") {
      copiarTexto(btn.dataset.codigo || "");
    } else if (acao === "devolver-item") {
      devolverItem(id, btn).catch(tratarErro);
    } else if (acao === "editar-item") {
      const item = itensMap.get(id);
      if (item) abrirModalItem(item);
    } else if (acao === "remover-item") {
      removerItem(id, btn).catch(tratarErro);
    } else if (acao === "editar-tipo") {
      const t = tiposMap.get(id);
      if (t) abrirModalTipo(t);
    } else if (acao === "consumo-tipo") {
      const t = tiposMap.get(id);
      if (t) abrirModalConsumo(t);
    } else if (acao === "kit-tipo") {
      const t = tiposMap.get(id);
      if (t) abrirModalKit(t).catch(tratarErro);
    } else if (acao === "editar-aula") {
      const a = aulasMap.get(id);
      if (a) abrirModalDadosAula(a);
    } else if (acao === "cancelar-aula") {
      cancelarAula(id, btn).catch(tratarErro);
    } else if (acao === "modal-resolver-oco") {
      const o = ocorrenciasMap.get(id);
      if (o) abrirModalResolverOco(o, btn.dataset.acao || "retornar");
    } else if (acao === "editar-usuario") {
      const u = usuariosMap.get(id);
      if (u) abrirModalUsuario(u);
    } else if (acao === "anonimizar-usuario") {
      anonimizarUsuario(id, btn).catch(tratarErro);
    } else if (acao === "ver-faltantes") {
      verFaltantes(id).catch(tratarErro);
    } else if (acao === "modal-reconhecer") {
      abrirModalReconhecer(id);
    } else if (acao === "modal-quarentena") {
      const q = quarentenaMap.get(id);
      if (q) abrirModalQuarentena(q);
    } else if (acao === "editar-escola") {
      const e = escolasMap.get(id);
      if (e) abrirModalEscola(e);
    } else if (acao === "editar-admin") {
      const a = adminsMap.get(id);
      if (a) abrirModalAdmin(a);
    }
  });

  // Retoma atualizacao imediata ao voltar para a aba do navegador
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && adminAtual && abaAtual === "resumo") {
      carregarResumo().catch(() => {});
    }
  });
}

// Inicializacao
registrarEventos();
verificarSessaoInicial();
