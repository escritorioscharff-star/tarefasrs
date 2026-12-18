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

  // Aviso de versão nova, no menu lateral
  const confereVersao = async () => {
    if (document.getElementById("atualiza")) return;
    const v = await pede("/api/versao").catch(() => null);
    if (!v) return;
    document.querySelector(".eu").title = "Versão " + v.atual;
    if (!v.nova) return;
    const b = document.createElement("button");
    b.id = "atualiza"; b.textContent = `Atualizar para a versão ${v.nova}`;
    b.style.cssText = "background:#CBB04E;color:#211915;font-weight:500;border-radius:10px;padding:10px 12px;text-align:center";
    b.onclick = async () => {
      b.disabled = true; b.textContent = "Baixando. O programa fecha e abre sozinho…";
      try { await pede("/api/atualiza", {}); b.textContent = "Instalando…"; }
      catch { b.disabled = false; b.textContent = "Não deu certo. Tentar de novo"; }
    };
    document.querySelector(".eu").before(b);
  };
  addEventListener("DOMContentLoaded", () => { confereVersao(); setInterval(confereVersao, 4 * 36e5); });
})();
