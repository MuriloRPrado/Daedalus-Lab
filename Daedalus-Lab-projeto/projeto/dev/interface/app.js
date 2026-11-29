"use strict";
const conteudo = document.getElementById("conteudo");
let atualizacao = null;

const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const data = (d) => (d ? new Date(d).toLocaleString("pt-BR") : "—");

function aviso(texto, ok = false) {
  const el = document.getElementById("aviso");
  el.textContent = texto;
  el.className = "aviso" + (ok ? " ok" : "");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add("oculto"), 5000);
}

async function api(caminho, opcoes = {}) {
  const resp = await fetch(caminho, { headers: { "Content-Type": "application/json" }, ...opcoes });
  if (!resp.ok) {
    let msg = `Erro ${resp.status}`;
    try { const j = await resp.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch (_) {}
    throw new Error(msg);
  }
  return resp.json();
}

const selo = (p) => `<span class="selo s${p.cd_status}">${esc(p.nm_status || p.cd_status)}</span>`;

// ---------- Lista de pesquisas ----------
async function telaLista() {
  const projetos = await api("/api/projetos");
  conteudo.innerHTML = `
    <div class="linha"><h1>Pesquisas</h1><a class="botao" href="#/nova">+ Nova pesquisa</a></div>
    <div class="cartao">${projetos.length ? `
      <table class="lista"><thead><tr><th>ID</th><th>Projeto</th><th>Solicitante</th><th>Status</th><th>Criação</th><th>Conclusão</th></tr></thead>
      <tbody>${projetos.map((p) => `
        <tr class="clicavel" data-id="${p.id_projeto}"><td>${p.id_projeto}</td><td><a href="#/pesquisa/${p.id_projeto}">${esc(p.nm_projeto || "—")}</a></td>
        <td>${esc(p.nm_usuario_solicitante || "—")}</td><td>${selo(p)}</td><td>${data(p.dt_criacao)}</td><td>${data(p.dt_conclusao)}</td></tr>`).join("")}
      </tbody></table>` : `<p class="vazio">Nenhuma pesquisa cadastrada. Clique em "Nova pesquisa".</p>`}
    </div>`;
  conteudo.querySelectorAll("tr.clicavel").forEach((tr) => tr.addEventListener("click", () => (location.hash = `#/pesquisa/${tr.dataset.id}`)));
}

// ---------- Nova pesquisa ----------
async function telaNova() {
  const propriedades = await api("/api/propriedades");
  const opcoes = propriedades.map((p) => `<option value="${p.id_propriedade}">${esc(p.nm_propriedade)} (${esc(p.ds_unidade)}) — ${esc(p.nm_categoria_prop)}</option>`).join("");
  conteudo.innerHTML = `
    <h1>Nova pesquisa</h1>
    <form id="form">
      <div class="cartao"><h2>Dados do projeto</h2>
        <div class="grade">
          <div><label>Nome do projeto *</label><input name="nm_projeto" required maxlength="255"></div>
          <div><label>Solicitante *</label><input name="nm_usuario_solicitante" required maxlength="255"></div>
        </div>
        <label>Aplicação *</label><textarea name="ds_aplicacao" required></textarea>
        <label>Ambiente de uso</label><textarea name="ds_ambiente"></textarea>
        <div class="grade">
          <div><label>Material de referência</label><input name="nm_material_ref" maxlength="255"></div>
          <div><label>Rota de fabricação</label><input name="ds_rota_fabricacao" maxlength="255"></div>
          <div><label>Custo</label><input name="ds_custo" maxlength="100"></div>
        </div>
        <label>Observação</label><textarea name="ds_observacao"></textarea>
      </div>
      <div class="cartao"><div class="linha"><h2>Requisitos de propriedades</h2><button type="button" class="secundario pequeno" id="addReq">+ Requisito</button></div>
        <div id="requisitos"></div></div>
      <div class="cartao"><div class="linha"><h2>Restrições químicas</h2><button type="button" class="secundario pequeno" id="addRes">+ Restrição</button></div>
        <div id="restricoes"></div></div>
      <div class="linha"><a href="#/" class="botao secundario" style="background:#fff;color:var(--azul2);border:1px solid var(--azul2)">Cancelar</a>
        <button type="submit">Salvar pesquisa</button></div>
    </form>`;
  const addReq = () => document.getElementById("requisitos").insertAdjacentHTML("beforeend", `
    <div class="item-dinamico requisito"><select required>${opcoes}</select>
      <input required placeholder="Ex.: O material deve possuir limite de escoamento igual ou maior que 300 MPa">
      <button type="button" class="secundario pequeno remover">Remover</button></div>`);
  const addRes = () => document.getElementById("restricoes").insertAdjacentHTML("beforeend", `
    <div class="item-dinamico restricao"><input required maxlength="50" placeholder="Sigla (ex.: Al)">
      <input required placeholder="Ex.: O material deve ter alumínio em sua composição">
      <button type="button" class="secundario pequeno remover">Remover</button></div>`);
  document.getElementById("addReq").onclick = addReq;
  document.getElementById("addRes").onclick = addRes;
  conteudo.addEventListener("click", (e) => { if (e.target.classList.contains("remover")) e.target.parentElement.remove(); });
  addReq();
  document.getElementById("form").onsubmit = async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    const corpo = Object.fromEntries([...f.entries()].map(([k, v]) => [k, v.trim() || null]));
    corpo.requisitos = [...document.querySelectorAll(".requisito")].map((d) => ({ id_propriedade: Number(d.children[0].value), ds_descricao: d.children[1].value.trim() }));
    corpo.restricoes = [...document.querySelectorAll(".restricao")].map((d) => ({ nm_sigla_elemento: d.children[0].value.trim(), ds_restricao: d.children[1].value.trim() }));
    try {
      const r = await api("/api/projetos", { method: "POST", body: JSON.stringify(corpo) });
      aviso("Pesquisa salva.", true);
      location.hash = `#/pesquisa/${r.id_projeto}`;
    } catch (erro) { aviso(erro.message); }
  };
}

// ---------- Detalhe da pesquisa + chat ----------
function htmlEtapas(d) {
  const atual = d.em_execucao || d.projeto.cd_status === 21 ? d.etapas.findIndex((e) => !e.concluida) : -1;
  return d.etapas.map((e, i) => `<div class="etapa ${e.concluida ? "ok" : i === atual ? "atual" : ""}">${e.concluida ? "✓ " : i === atual ? "… " : ""}${esc(e.ds_etapa)}</div>`).join("");
}

async function telaPesquisa(id) {
  const d = await api(`/api/projetos/${id}`);
  const p = d.projeto;
  const campos = [["Solicitante", p.nm_usuario_solicitante], ["Aplicação", p.ds_aplicacao], ["Ambiente", p.ds_ambiente],
    ["Material de referência", p.nm_material_ref], ["Rota de fabricação", p.ds_rota_fabricacao], ["Custo", p.ds_custo],
    ["Observação", p.ds_observacao], ["Criação", data(p.dt_criacao)], ["Conclusão", data(p.dt_conclusao)]];
  const rotuloExec = p.cd_status === 11 ? "Retomar pesquisa" : "Executar pesquisa";
  conteudo.innerHTML = `
    <div class="linha"><h1>#${p.id_projeto} · ${esc(p.nm_projeto || "Pesquisa")} ${selo(p)}</h1>
      <div>${d.pode_executar ? `<button id="executar">${rotuloExec}</button>` : ""}
      ${d.relatorio_html ? `<a class="botao" href="/api/projetos/${id}/relatorio.pdf" download="${esc(d.nm_arquivo_pdf)}">Baixar PDF</a>` : ""}</div></div>
    <div class="cartao"><h2>Andamento</h2><div class="etapas" id="etapas">${htmlEtapas(d)}</div></div>
    <div class="cartao"><h2>Dados do projeto</h2><dl class="dados">${campos.filter(([, v]) => v).map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl>
      <h2 style="margin-top:14px">Requisitos</h2>${d.requisitos.length ? `<ul>${d.requisitos.map((r) => `<li><b>${esc(r.nm_propriedade)}</b> (${esc(r.ds_unidade)}): ${esc(r.ds_descricao)}</li>`).join("")}</ul>` : `<p class="vazio">Nenhum requisito.</p>`}
      <h2>Restrições químicas</h2>${d.restricoes.length ? `<ul>${d.restricoes.map((r) => `<li><b>${esc(r.nm_sigla_elemento)}</b>: ${esc(r.ds_restricao)}</li>`).join("")}</ul>` : `<p class="vazio">Nenhuma restrição.</p>`}
    </div>
    ${d.relatorio_html ? `
    <div class="colunas">
      <div class="cartao relatorio">${d.relatorio_html}</div>
      <div class="cartao chat"><h2>Chat da pesquisa</h2>
        <div class="mensagens" id="mensagens"></div>
        <form class="envio" id="envio"><textarea id="texto" placeholder="Pergunte sobre esta pesquisa..." maxlength="4000" required></textarea><button type="submit">Enviar</button></form>
      </div>
    </div>` : `<div class="cartao"><p class="vazio">${d.em_execucao || p.cd_status === 21 ? "Pesquisa em andamento. A tela atualiza sozinha; o relatório aparece aqui ao final." : "O relatório e o chat aparecem aqui quando a pesquisa terminar."}</p></div>`}`;

  const botao = document.getElementById("executar");
  if (botao) botao.onclick = async () => {
    botao.disabled = true;
    try { await api(`/api/projetos/${id}/executar`, { method: "POST" }); aviso("Pesquisa iniciada.", true); telaPesquisa(id); }
    catch (erro) { aviso(erro.message); botao.disabled = false; }
  };
  if (d.em_execucao || p.cd_status === 21) atualizacao = setTimeout(() => rotear(), 8000);
  if (d.relatorio_html) iniciarChat(id);
}

async function iniciarChat(id) {
  const caixa = document.getElementById("mensagens");
  const add = (papel, html) => { caixa.insertAdjacentHTML("beforeend", `<div class="msg ${papel}">${html}</div>`); caixa.scrollTop = caixa.scrollHeight; };
  const historico = await api(`/api/projetos/${id}/chat`);
  if (!historico.length) caixa.innerHTML = `<p class="vazio">Tire dúvidas ou explore ideias sobre esta pesquisa. O assistente usa como contexto o projeto e o relatório acima.</p>`;
  historico.forEach((m) => add(m.ds_papel, m.html));
  const form = document.getElementById("envio"), texto = document.getElementById("texto");
  texto.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
  form.onsubmit = async (e) => {
    e.preventDefault();
    const mensagem = texto.value.trim();
    if (!mensagem) return;
    caixa.querySelector(".vazio")?.remove();
    add("usuario", esc(mensagem).replace(/\n/g, "<br>"));
    texto.value = ""; form.querySelector("button").disabled = true;
    add("assistente pensando", "<i>Pensando...</i>");
    try { const r = await api(`/api/projetos/${id}/chat`, { method: "POST", body: JSON.stringify({ mensagem }) });
      caixa.querySelector(".pensando").remove(); add("assistente", r.html); }
    catch (erro) { caixa.querySelector(".pensando").remove(); caixa.lastElementChild?.remove(); texto.value = mensagem; aviso(erro.message); }
    finally { form.querySelector("button").disabled = false; texto.focus(); }
  };
}

// ---------- Rotas ----------
async function rotear() {
  clearTimeout(atualizacao);
  const h = location.hash || "#/";
  try {
    const m = h.match(/^#\/pesquisa\/(\d+)/);
    if (m) await telaPesquisa(Number(m[1]));
    else if (h.startsWith("#/nova")) await telaNova();
    else await telaLista();
  } catch (erro) { aviso(erro.message); }
}
window.addEventListener("hashchange", rotear);
rotear();
