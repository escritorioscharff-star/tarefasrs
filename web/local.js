// Liga a tela ao programa em Python: lê e grava no banco de dados do computador.
(() => {
  const cab = {"Content-Type": "application/json", "X-Chave": window.CHAVE};
  const pede = async (rota, corpo) => {
    const r = await fetch(rota, corpo === undefined ? {headers: cab} : {method: "POST", headers: cab, body: JSON.stringify(corpo)});
    if (!r.ok) throw {code: "unavailable", message: "Erro " + r.status};
    return r.json();
  };
  let dados = null, gravando = 0, mudou = 0;
  const ouvintes = new Set(), copia = x => x === undefined ? undefined : JSON.parse(JSON.stringify(x));
  const foto = c => ({id: c.split("/").pop(), exists: !!dados && c in dados, data: () => copia(dados?.[c]), metadata: {fromCache: false}});
  const avisa = () => ouvintes.forEach(f => f());
  const carrega = async () => {
    const antes = mudou, novo = await pede("/api/dados");
    if (gravando || antes !== mudou) return;            // não passa por cima do que acabou de mudar
    if (JSON.stringify(novo) !== JSON.stringify(dados)) { dados = novo; avisa(); }
  };
  const grava = async (c, valor) => {
    const tinha = c in dados, antes = dados[c];
    gravando++; mudou++;
    if (valor === null) delete dados[c]; else dados[c] = copia(valor);
    avisa();
    try { await pede("/api/grava", {caminho: c, dados: valor}); }
    catch (e) { if (tinha) dados[c] = antes; else delete dados[c]; avisa(); throw e; }
    finally { gravando--; }
  };
  const assina = f => { const g = () => dados && f(); ouvintes.add(g); g(); return () => ouvintes.delete(g); };
  const db = {
    doc: c => ({id: c.split("/").pop(), get: async () => foto(c), set: d => grava(c, d), delete: () => grava(c, null), onSnapshot: f => assina(() => f(foto(c)))}),
    collection: c => ({onSnapshot: f => assina(() => f({docs: Object.keys(dados).filter(k => k.startsWith(c + "/")).map(foto), metadata: {fromCache: false}}))}),
  };
  const downloads = {save: async ({filename, data}) => {
    const b64 = await new Promise((ok, erro) => { const l = new FileReader; l.onload = () => ok(l.result.split(",")[1]); l.onerror = erro; l.readAsDataURL(data); });
    return pede("/api/pdf", {nome: filename, conteudo: b64});
  }};
  window.claude = {use: async n => n === "db" ? db : n === "downloads" ? downloads : null};
  const tenta = () => carrega().catch(() => {});
  tenta(); setInterval(tenta, 4000);

  // Atualização: instala sozinha ao abrir ou quando ninguém está usando.
  // Se a pessoa estiver no meio de algo, mostra o botão e espera.
  const ABERTURA = 30e3, PARADO = 10 * 60e3, abriu = Date.now();
  let ultimoUso = 0;
  for (const e of ["keydown", "pointerdown"]) addEventListener(e, () => { ultimoUso = Date.now(); }, true);
  const livre = () => !document.querySelector("dialog[open]")
    && ![...document.querySelectorAll(".mais input")].some(i => i.value.trim())
    && (ultimoUso ? Date.now() - ultimoUso > PARADO : true)
    && (Date.now() - abriu < ABERTURA || Date.now() - Math.max(abriu, ultimoUso) > PARADO);
  let sozinho = false, baixando = false;
  const atualiza = async b => {
    if (baixando) return;
    baixando = true; sozinho = false; b.disabled = true;
    b.textContent = "Atualizando. O programa fecha e abre sozinho…";
    try { await pede("/api/atualiza", {}); }
    catch { baixando = false; b.disabled = false; b.textContent = "Não deu certo. Tentar de novo"; }
  };
  const confereVersao = async () => {
    const v = await pede("/api/versao").catch(() => null);
    if (!v || baixando) return;
    document.querySelector(".eu").title = "Versão " + v.atual;
    if (!v.nova) return;
    let b = document.getElementById("atualiza");
    if (!b) {
      b = document.createElement("button");
      b.id = "atualiza";
      b.style.cssText = "background:#CBB04E;color:#211915;font-weight:500;border-radius:10px;padding:10px 12px;text-align:center";
      b.onclick = () => atualiza(b);
      document.querySelector(".eu").before(b);
    }
    b.textContent = `Atualizar para a versão ${v.nova}`;
    sozinho = v.sozinho;
    if (sozinho && livre()) atualiza(b);
  };
  addEventListener("DOMContentLoaded", () => {
    confereVersao();
    setInterval(confereVersao, 30 * 60e3);
    setInterval(() => { if (sozinho && livre()) atualiza(document.getElementById("atualiza")); }, 60e3);
  });
})();
