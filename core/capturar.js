/* Botão "Capturar anúncios" (favorito do navegador).
   Roda na página de resultados que a própria pessoa abriu no portal: lê os anúncios visíveis
   (preço, m², quartos, banheiros, título e link) e copia o resultado para a área de transferência,
   para ser colado no painel. Não envia nada a nenhum servidor.
   Regras: sem comentários de linha e com ponto e vírgula em todas as instruções, porque o arquivo
   é compactado numa única linha. */
(function () {
  var MARK = "ALQUILERRADAR1:";
  var PRICE = /(?:€\s*(\d{1,3}(?:[.,\s]\d{3})+|\d{2,6}))|(?:(\d{1,3}(?:[.,\s]\d{3})+|\d{2,6})\s*(?:€|eur\b))/i;
  var M2 = /(\d{1,4}(?:[.,]\d+)?)\s*(?:m²|m2|sqm)/i;
  var ROOMS = /(\d{1,2})\s*(?:habs?\.?|habitaci[oó]n(?:es)?|dormitorios?|quartos?|bedrooms?|rooms?)\b/i;
  var BATHS = /(\d{1,2})\s*(?:baños?|banheiros?|bathrooms?|wc)\b/i;
  var host = location.hostname;

  function num(s) {
    if (!s) { return null; }
    var n = parseInt(String(s).replace(/[^\d]/g, ""), 10);
    return isNaN(n) ? null : n;
  }
  function price(text) {
    var m = PRICE.exec(text || "");
    if (!m) { return null; }
    var p = num(m[1] || m[2]);
    return p && p >= 50 && p <= 50000 ? p : null;
  }
  function first(re, text) {
    var m = re.exec(text || "");
    return m ? m[1] : null;
  }
  function clean(href) {
    try {
      var u = new URL(href, location.href);
      u.hash = "";
      return u.href;
    } catch (e) { return null; }
  }

  var items = {};
  function add(url, p, text, title) {
    url = clean(url);
    if (!url || items[url] || !p) { return; }
    var m2 = first(M2, text);
    items[url] = {
      u: url, p: p,
      m: m2 ? parseFloat(m2.replace(",", ".")) : null,
      r: num(first(ROOMS, text)),
      b: num(first(BATHS, text)),
      t: (title || "").replace(/\s+/g, " ").trim().slice(0, 140)
    };
  }

  function walk(node) {
    if (!node || typeof node !== "object") { return; }
    if (Array.isArray(node)) { node.forEach(walk); return; }
    var offer = node.offers || {};
    var p = node.price || offer.price || (offer.priceSpecification || {}).price;
    if (node.url && p) {
      var size = (node.floorSize || {}).value;
      add(node.url, price(String(p) + " €"), (size ? size + " m² " : "") + (node.numberOfRooms ? node.numberOfRooms + " habs " : ""), node.name);
    }
    Object.keys(node).forEach(function (k) { walk(node[k]); });
  }
  document.querySelectorAll('script[type="application/ld+json"]').forEach(function (s) {
    try { walk(JSON.parse(s.textContent)); } catch (e) {}
  });

  function hasId(url) { return /\d{4,}/.test(new URL(url).pathname); }
  var cards = new Map();
  document.querySelectorAll("a[href]").forEach(function (a) {
    var url = clean(a.getAttribute("href"));
    if (!url) { return; }
    var u = new URL(url);
    if (u.hostname !== host || u.pathname === location.pathname || u.pathname.length < 5) { return; }
    var el = a;
    for (var i = 0; i < 8 && el && el !== document.body; i++) {
      var text = el.innerText || "";
      if (text.length > 2000) { return; }
      if (price(text)) {
        if (!cards.has(el)) { cards.set(el, []); }
        cards.get(el).push({ url: url, label: (a.innerText || a.getAttribute("title") || "").trim() });
        return;
      }
      el = el.parentElement;
    }
  });
  var els = Array.from(cards.keys());
  var chosen = [];
  els.forEach(function (el) {
    if (els.some(function (o) { return o !== el && el.contains(o); })) { return; }
    var best = null;
    cards.get(el).forEach(function (c) {
      var score = (hasId(c.url) ? 1000 : 0) + Math.min(c.label.length, 200);
      if (!best || score > best.score) { best = { url: c.url, label: c.label, score: score }; }
    });
    chosen.push({ el: el, url: best.url, label: best.label });
  });
  var withId = chosen.filter(function (c) { return hasId(c.url); }).length;
  var seenPath = {};
  chosen.forEach(function (c) {
    if (withId * 2 >= chosen.length && !hasId(c.url)) { return; }
    var u = new URL(c.url);
    var key = u.origin + u.pathname;
    if (seenPath[key]) { return; }
    seenPath[key] = true;
    var text = c.el.innerText || "";
    add(c.url, price(text), text, c.label);
  });

  var list = Object.keys(items).map(function (k) { return items[k]; });
  if (!list.length) {
    alert("AlquilerRadar: não encontrei anúncios com preço nesta página.\n\nAbra a página de RESULTADOS da busca (a lista de imóveis) e clique de novo.");
    return;
  }
  var payload = MARK + JSON.stringify({ v: 1, src: location.href, at: new Date().toISOString(), items: list });
  var msg = "AlquilerRadar: " + list.length + " anúncio(s) copiado(s).\n\nVolte ao painel e cole em \"Colar captura\" (Ctrl+V).";
  function fallback() {
    var ta = document.createElement("textarea");
    ta.value = payload;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) {}
    document.body.removeChild(ta);
    if (ok) { alert(msg); } else { prompt("AlquilerRadar: copie o texto abaixo (Ctrl+C) e cole no painel.", payload); }
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(payload).then(function () { alert(msg); }, fallback);
  } else {
    fallback();
  }
})();
