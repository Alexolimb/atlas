/* Атлас Приключений — логика полок, фильтров, книги, d20 и пыли. Без фреймворков. */
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
  const norm = (s) => String(s || "").toLowerCase().replace(/ё/g, "е");
  const hash = (s) => { let h = 7; for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) | 0; return Math.abs(h); };
  const plural = (n, one, few, many) => { const a = n % 10, b = n % 100; return a === 1 && b !== 11 ? one : a >= 2 && a <= 4 && (b < 12 || b > 14) ? few : many; };
  const fmt = (n) => n.toLocaleString("ru-RU");
  const range = (r, suffix = "") => !r ? "" : r[0] === r[1] ? `${r[0]}${suffix}` : `${r[0]}–${r[1]}${suffix}`;
  const CLOTH = ["#7d2430", "#24573f", "#27325c", "#8c5d1d", "#4d2446", "#1e4c55", "#5c3b1b"];
  const TYPE_ORDER = ["Ваншот", "Эпик-ваншот", "Мини", "Мини-кампания", "Эпик-мини-кампания", "Кампания"];
  const SHELF = {
    "Ваншот": "Ваншоты — одна игра за вечер", "Эпик-ваншот": "Большие ваншоты", "Мини": "Мини-приключения на пару встреч",
    "Мини-кампания": "Мини-кампании", "Эпик-мини-кампания": "Большие мини-кампании", "Кампания": "Кампании на месяцы игры",
  };
  const LENGTHS = ["до 2 часов", "один вечер", "несколько встреч", "кампания"];
  const DIFF = { 1: "Справится новичок", 2: "Нужен небольшой опыт", 3: "Для опытного мастера" };
  const INTEREST = (v) => (v >= 4 ? "Захватывает" : v === 3 ? "Крепкое среднее" : "На любителя");
  const SECTION_WORD = { adventure: ["приключение", "приключения", "приключений"], lore: ["книга лора", "книги лора", "книг лора"], tool: ["инструмент", "инструмента", "инструментов"], fav: ["книга", "книги", "книг"] };

  const FACETS = [
    { key: "type", title: "Что это", hint: "Ваншот — одна игра на вечер. Кампания — длинная история на много встреч.", kind: "chips", get: (c) => [c.type], order: TYPE_ORDER, limit: 14 },
    { key: "level", title: "Уровень героев", hint: "Новые персонажи — 1-й уровень. Не знаешь — пропусти.", kind: "pips", max: 20, test: (c, v) => !!c.levels && v >= c.levels[0] && v <= c.levels[1] },
    { key: "players", title: "Сколько игроков", hint: "Без мастера.", kind: "pips", max: 8, label: (n) => (n === 8 ? "8+" : n), test: (c, v) => !!c.players && (v >= 8 ? c.players[1] >= 8 : v >= c.players[0] && v <= c.players[1]) },
    { key: "len", title: "Сколько играть", kind: "chips", get: (c) => (c.lengthBucket ? [c.lengthBucket] : []), order: LENGTHS },
    { key: "biome", title: "Где происходит", kind: "chips", get: (c) => c.biome || [], limit: 12 },
    { key: "genres", title: "Настроение", kind: "chips", get: (c) => c.genres || [], limit: 12 },
    { key: "world", title: "Мир", kind: "chips", get: (c) => (c.world ? [c.world] : []), limit: 8 },
    { key: "diff", title: "Сложно ли вести", hint: "Оценка ИИ по тексту приключения.", kind: "chips", get: (c) => (c.difficulty ? [DIFF[c.difficulty]] : []), order: Object.values(DIFF) },
    { key: "interest", title: "Насколько захватывает", hint: "Оценка ИИ — на вкус и цвет.", kind: "chips", get: (c) => (c.interest ? [INTEREST(c.interest)] : []), order: ["Захватывает", "Крепкое среднее", "На любителя"] },
    { key: "origin", title: "Чьё", kind: "chips", get: (c) => [c.official ? "Официальное (Wizards)" : "Фанатское и авторское"] },
    { key: "author", title: "Автор или переводчик", kind: "text", test: (c, v) => norm(`${c.authors} ${c.translators}`).includes(norm(v)) },
    {
      key: "flags", title: "Дополнительно", kind: "toggles", items: [
        { id: "download", label: "Можно скачать сразу", test: (c) => !!c.download },
        { id: "foundry", label: "Есть готовое для Foundry", test: (c) => !!c.foundry },
        { id: "cover", label: "Только с обложкой", test: (c) => !!c.cover },
      ],
    },
  ];

  let ALL = [], VIEW = [];
  const st = { section: "adventure", q: "", sort: "type", sel: {}, more: new Set() };
  const favs = new Set(JSON.parse(localStorage.getItem("atlas.favs") || "[]"));
  const byId = new Map();

  const inSection = (c) => (st.section === "fav" ? favs.has(c.id) : (c.section || "adventure") === st.section);
  const hay = (c) => c._hay || (c._hay = norm([c.title, c.authors, c.translators, c.world, c.setting, c.series, (c.genres || []).join(" "), (c.biome || []).join(" "), c.summary, (c.tags || []).join(" ")].join(" ")));

  function passes(c, except) {
    if (!inSection(c)) return false;
    if (st.q) { const h = hay(c); for (const w of st.q.split(/\s+/)) if (w && !h.includes(w)) return false; }
    for (const f of FACETS) {
      if (f.key === except) continue;
      const v = st.sel[f.key];
      if (v == null || (v instanceof Set && !v.size) || v === "") continue;
      if (f.kind === "chips") { const vals = f.get(c); if (![...v].some((x) => vals.includes(x))) return false; }
      else if (f.kind === "toggles") { for (const id of v) if (!f.items.find((i) => i.id === id).test(c)) return false; }
      else if (!f.test(c, v)) return false;
    }
    return true;
  }

  /* ——— Фильтры ——— */
  function renderFilters() {
    const box = $("#filters"), sectionCards = ALL.filter(inSection);
    let html = "";
    for (const f of FACETS) {
      const pool = ALL.filter((c) => passes(c, f.key));
      const head = `<h3>${esc(f.title)}</h3><p class="facet__hint">${esc(f.hint || "")}</p>`;
      if (f.kind === "chips") {
        const counts = new Map(), total = new Map();
        for (const c of sectionCards) for (const v of f.get(c)) if (v) total.set(v, (total.get(v) || 0) + 1);
        if (total.size < 2) continue;
        for (const c of pool) for (const v of f.get(c)) if (v) counts.set(v, (counts.get(v) || 0) + 1);
        let vals = [...total.keys()];
        vals.sort(f.order ? (a, b) => (f.order.indexOf(a) + 1 || 99) - (f.order.indexOf(b) + 1 || 99) : (a, b) => total.get(b) - total.get(a));
        const sel = st.sel[f.key] || new Set(), lim = f.limit && !st.more.has(f.key) ? f.limit : 1e9;
        const shown = vals.filter((v, i) => i < lim || sel.has(v));
        html += `<section class="facet">${head}<div class="facet__body">` + shown.map((v) =>
          `<button class="chip" data-f="${f.key}" data-v="${esc(v)}" aria-pressed="${sel.has(v)}">${esc(v)} <small>${counts.get(v) || 0}</small></button>`).join("") +
          (vals.length > shown.length ? `<button class="chip chip--more" data-more="${f.key}">ещё ${vals.length - shown.length}</button>` : "") + `</div></section>`;
      } else if (f.kind === "pips") {
        if (!sectionCards.some((c) => f.test(c, 1) || f.test(c, 5))) continue;
        let pips = "";
        for (let n = 1; n <= f.max; n++) pips += `<button class="pip" data-f="${f.key}" data-n="${n}" aria-pressed="${st.sel[f.key] === n}" aria-label="${esc(f.title)}: ${n}">${f.label ? f.label(n) : n}</button>`;
        html += `<section class="facet">${head}<div class="pips ${f.max === 8 ? "pips--8" : ""}">${pips}</div></section>`;
      } else if (f.kind === "text") {
        const names = new Map();
        for (const c of sectionCards) for (const a of `${c.authors || ""},${c.translators || ""}`.split(/[,;]/)) { const t = a.trim(); if (t) names.set(t, (names.get(t) || 0) + 1); }
        if (!names.size) continue;
        const top = [...names].sort((a, b) => b[1] - a[1]).slice(0, 300).map(([n]) => `<option value="${esc(n)}">`).join("");
        html += `<section class="facet">${head}<input class="field" data-f="${f.key}" list="authors" value="${esc(st.sel[f.key] || "")}" placeholder="Например: Sneaky Dice"><datalist id="authors">${top}</datalist></section>`;
      } else if (f.kind === "toggles") {
        const sel = st.sel[f.key] || new Set();
        const items = f.items.filter((i) => sectionCards.some(i.test));
        if (!items.length) continue;
        html += `<section class="facet">${head}` + items.map((i) =>
          `<button class="toggle" data-f="${f.key}" data-v="${i.id}" aria-pressed="${sel.has(i.id)}"><span class="toggle__box"></span>${esc(i.label)} <small style="color:var(--ink-3)">${pool.filter(i.test).length}</small></button>`).join("") + `</section>`;
      }
    }
    const author = document.activeElement && document.activeElement.matches(".field") ? document.activeElement.selectionStart : null;
    box.innerHTML = html;
    if (author != null) { const fld = box.querySelector(".field"); if (fld) { fld.focus(); fld.setSelectionRange(author, author); } }
  }

  $("#filters").addEventListener("click", (e) => {
    const more = e.target.closest("[data-more]");
    if (more) { st.more.add(more.dataset.more); renderFilters(); return; }
    const b = e.target.closest("[data-f]");
    if (!b || b.matches(".field")) return;
    const k = b.dataset.f;
    if (b.dataset.n) { const n = +b.dataset.n; st.sel[k] = st.sel[k] === n ? null : n; }
    else { const s = st.sel[k] || (st.sel[k] = new Set()); s.has(b.dataset.v) ? s.delete(b.dataset.v) : s.add(b.dataset.v); }
    update();
  });
  let authorT;
  $("#filters").addEventListener("input", (e) => {
    if (!e.target.matches(".field")) return;
    clearTimeout(authorT); authorT = setTimeout(() => { st.sel.author = e.target.value.trim(); update(); }, 220);
  });

  /* ——— Полки ——— */
  function groupsFor(list) {
    const g = new Map(), add = (k, c) => (g.get(k) || g.set(k, []).get(k)).push(c);
    const alpha = (a, b) => a.title.localeCompare(b.title, "ru");
    if (st.sort === "alpha") {
      list.sort(alpha);
      for (const c of list) { const ch = c.title.trim()[0].toUpperCase(); add(/[А-ЯЁ]/.test(ch) ? (ch === "Ё" ? "Е" : ch) : /[A-Z]/.test(ch) ? "A–Z" : "0–9 и знаки", c); }
    } else if (st.sort === "level") {
      const B = [[1, 4, "Уровни 1–4 — начинающие герои"], [5, 10, "Уровни 5–10 — опытные искатели"], [11, 16, "Уровни 11–16 — герои королевств"], [17, 20, "Уровни 17–20 — легенды"]];
      list.sort((a, b) => (a.levels ? a.levels[0] : 99) - (b.levels ? b.levels[0] : 99) || alpha(a, b));
      for (const c of list) { const b = c.levels && B.find(([lo, hi]) => c.levels[0] >= lo && c.levels[0] <= hi); add(b ? b[2] : "Уровень не указан", c); }
    } else if (st.sort === "setting") {
      list.sort(alpha);
      for (const c of list) add(c.world || "Мир не указан", c);
      return [...g].sort((a, b) => (a[0] === "Мир не указан") - (b[0] === "Мир не указан") || b[1].length - a[1].length);
    } else if (st.sort === "new") {
      list.sort((a, b) => (b.added || "").localeCompare(a.added || "") || alpha(a, b));
      g.set("Недавно на полках", list);
    } else {
      list.sort(alpha);
      for (const c of list) add(c.type, c);
      return [...g].sort((a, b) => (TYPE_ORDER.indexOf(a[0]) + 1 || 99) - (TYPE_ORDER.indexOf(b[0]) + 1 || 99) || a[0].localeCompare(b[0], "ru"));
    }
    return [...g];
  }

  function cloth(c, big) {
    return `<div class="cloth" style="--cloth:${CLOTH[hash(c.id) % CLOTH.length]}"><svg viewBox="0 0 64 64" aria-hidden="true"><use href="#i-atlas"/></svg><b>${esc(c.title)}</b></div>`;
  }
  function plates(c) {
    let p = "";
    if (c.foundry) p += `<span class="plate plate--foundry" title="Есть готовое для Foundry"><svg viewBox="0 0 24 24"><use href="#i-foundry"/></svg>Foundry</span>`;
    if (c.official) p += `<span class="plate plate--wotc" title="Официальное издание Wizards of the Coast">WotC</span>`;
    if (c.unfinished) p += `<span class="plate plate--draft" title="Перевод ещё не закончен">черновик</span>`;
    if (c.note && /^1 место/.test(c.note)) p += `<span class="plate plate--wotc" title="${esc(c.note)}">1 место</span>`;
    return p ? `<div class="book__plates">${p}</div>` : "";
  }
  function slipText(c) {
    if (c.summary) return c.summary;
    if (c.summaryFacts) return c.summaryFacts;
    return [c.world && `Мир: ${c.world}`, (c.genres || []).slice(0, 3).join(", "), c.length && `Длится: ${c.length}`, c.authors && `Автор: ${c.authors}`].filter(Boolean).join(". ") || "Описание скоро появится.";
  }
  function tile(c, i) {
    const cov = c.cover ? `<img src="${esc(c.cover)}" alt="" loading="lazy" decoding="async">` : cloth(c);
    const meta = [
      c.players && `<span title="Игроков"><svg viewBox="0 0 24 24"><use href="#i-players"/></svg>${range(c.players)}</span>`,
      c.levels && `<span title="Уровень героев"><svg viewBox="0 0 24 24"><use href="#i-level"/></svg>${range(c.levels)} ур.</span>`,
      c.lengthBucket && `<span title="Сколько играть"><svg viewBox="0 0 24 24"><use href="#i-clock"/></svg>${esc(c.lengthBucket)}</span>`,
    ].filter(Boolean).join("");
    return `<article class="book" data-id="${c.id}" style="--i:${Math.min(i, 28)}">
<button class="book__open" aria-label="${esc(c.title)}"><div class="book__cover">${cov}${plates(c)}<div class="book__slip"><p>${esc(slipText(c))}</p></div></div></button>
<button class="book__fav" aria-pressed="${favs.has(c.id)}" aria-label="В избранное"><svg viewBox="0 0 24 24"><use href="#i-heart${favs.has(c.id) ? "-fill" : ""}"/></svg></button>
<h3 class="book__title">${esc(c.title)}</h3><p class="book__meta">${meta}</p></article>`;
  }

  function renderShelves() {
    VIEW = ALL.filter((c) => passes(c));
    const groups = groupsFor(VIEW.slice());
    let i = 0;
    $("#shelves").innerHTML = groups.map(([name, list]) =>
      `<section class="shelf" id="g-${hash(name)}" data-g="${esc(name)}"><header class="shelf__head"><h2>${esc(SHELF[name] || name)}</h2><span>${fmt(list.length)}</span></header><div class="shelf__case">${list.map((c) => tile(c, i++)).join("")}</div></section>`).join("");
    const total = ALL.filter(inSection).length, w = SECTION_WORD[st.section];
    $("#found").innerHTML = VIEW.length === total ? `На полках <b>${fmt(total)}</b> ${plural(total, ...w)}` : `Нашлось <b>${fmt(VIEW.length)}</b> из ${fmt(total)}`;
    const empty = !VIEW.length;
    $("#empty").hidden = !empty;
    if (empty) {
      const [h, p] = total === 0
        ? st.section === "fav" ? ["Избранное пока пустое", "Нажми на сердечко у любой книги — она появится здесь. Хранится в этом браузере."] : ["Эта полка ещё собирается", "Скоро здесь появятся книги. Загляни позже."]
        : ["На этих полках пусто", 'Таких книг нет. Ослабь пару фильтров или <button class="link" data-reset>сбрось всё</button>.'];
      $("#empty h2").textContent = h; $("#empty p").innerHTML = p;
    }
    renderAlphabet(groups);
  }

  function renderAlphabet(groups) {
    const letters = st.sort === "alpha" ? groups.map(([n]) => n) : [...new Set(VIEW.map((c) => { const ch = c.title.trim()[0].toUpperCase(); return /[А-ЯЁ]/.test(ch) ? (ch === "Ё" ? "Е" : ch) : /[A-Z]/.test(ch) ? "A–Z" : "0–9 и знаки"; }))].sort((a, b) => a.localeCompare(b, "ru"));
    $("#alphabet").innerHTML = letters.map((l) => `<button data-l="${esc(l)}" title="${esc(l)}">${esc(l.length > 2 ? l[0] : l)}</button>`).join("");
  }
  $("#alphabet").addEventListener("click", (e) => {
    const b = e.target.closest("[data-l]"); if (!b) return;
    if (st.sort !== "alpha") { st.sort = "alpha"; $("#sort").value = "alpha"; renderShelves(); }
    const el = document.getElementById("g-" + hash(b.dataset.l));
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  function update() { renderFilters(); renderShelves(); }

  /* ——— Избранное ——— */
  function toggleFav(id, btn) {
    favs.has(id) ? favs.delete(id) : favs.add(id);
    localStorage.setItem("atlas.favs", JSON.stringify([...favs]));
    $("#fav-n").textContent = favs.size;
    const on = favs.has(id);
    document.querySelectorAll(`[data-id="${id}"] .book__fav`).forEach((b) => { b.setAttribute("aria-pressed", on); b.innerHTML = `<svg viewBox="0 0 24 24"><use href="#i-heart${on ? "-fill" : ""}"/></svg>`; b.classList.remove("is-pop"); void b.offsetWidth; b.classList.add("is-pop"); });
    const vf = $("#v-fav"); if (vf && vf.dataset.id === id) { vf.setAttribute("aria-pressed", on); vf.lastChild.textContent = on ? "В избранном" : "В избранное"; }
    toast(on ? "Положил в избранное" : "Убрал из избранного");
    if (st.section === "fav") update();
  }

  $("#shelves").addEventListener("click", (e) => {
    const art = e.target.closest(".book"); if (!art) return;
    if (e.target.closest(".book__fav")) { toggleFav(art.dataset.id); return; }
    if (e.target.closest(".book__open")) openVolume(byId.get(art.dataset.id));
  });
  document.addEventListener("click", (e) => { if (e.target.closest("[data-reset]")) reset(); });

  /* ——— Раскрытая книга ——— */
  let lastFocus = null;
  function openVolume(c) {
    if (!c) return;
    lastFocus = document.activeElement;
    $("#v-cover").innerHTML = `<div class="vc">${c.cover ? `<img src="${esc(c.cover)}" alt="Обложка: ${esc(c.title)}">` : cloth(c)}</div>`;
    $("#v-type").textContent = [c.type, c.official ? "Wizards of the Coast" : ""].filter(Boolean).join(" · ");
    $("#v-title").textContent = c.title;
    $("#v-by").textContent = [c.authors && `Автор: ${c.authors}`, c.translators && `Перевод: ${c.translators}`].filter(Boolean).join(" · ");
    const ai = '<span class="ai"> · оценка ИИ</span>';
    const facts = [
      ["Игроков", range(c.players)], ["Уровень героев", range(c.levels)], ["Сколько играть", c.length || c.lengthBucket],
      ["Мир", [c.world, c.setting].filter(Boolean).join(", ")], ["Где происходит", (c.biome || []).join(", ")],
      ["Страниц", c.pages], ["Сюжетная линия", c.series], ["Из сборника", c.collection], ["Конкурс", c.note],
      [`Сложно ли вести${ai}`, c.difficulty && DIFF[c.difficulty]], [`Захватывает${ai}`, c.interest && `${INTEREST(c.interest)} (${c.interest} из 5)`],
      ["Файлы", c.size && (c.files > 1 ? `${c.files} ${plural(c.files, "файл", "файла", "файлов")}, ${c.size}` : c.size)],
    ].filter(([, v]) => v);
    $("#v-facts").innerHTML = facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("");
    $("#v-summary").textContent = c.summary || c.summaryFacts || "";
    $("#v-tags").innerHTML = [...(c.genres || []), ...(c.tags || [])].filter((t, i, a) => a.indexOf(t) === i).map((t) => `<span>${esc(t)}</span>`).join("");
    const on = favs.has(c.id);
    let act = "";
    if (c.download) act += `<a class="vbtn vbtn--main" href="${esc(c.download)}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24"><use href="#i-download"/></svg>${c.downloadExternal ? "Скачать с сайта автора" : "Скачать" + (c.fileKind ? " " + esc(c.fileKind) : "")}</a>`;
    if (c.source && c.source !== c.download) act += `<a class="vbtn ${c.download ? "" : "vbtn--main"}" href="${esc(c.source)}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24"><use href="#i-link"/></svg>${/vk\.com/.test(c.source) ? "Открыть пост во ВКонтакте" : "Источник"}</a>`;
    if (c.archive) act += `<a class="vbtn ${c.download || c.source ? "" : "vbtn--main"}" href="${esc(c.archive)}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24"><use href="#i-download"/></svg>${c.download ? "Запасная копия" : "Скачать из архива Sneaky Dice"}</a>`;
    if (c.foundryUrl) act += `<a class="vbtn" href="${esc(c.foundryUrl)}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24"><use href="#i-foundry"/></svg>Модуль для Foundry</a>`;
    if (!c.download && !c.source && !c.archive) act += `<a class="vbtn vbtn--main" href="https://www.google.com/search?q=${encodeURIComponent(c.title + " D&D pdf")}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24"><use href="#i-search"/></svg>Найти файл в интернете</a>`;
    if (c.notion) act += `<a class="vbtn" href="${esc(c.notion)}" target="_blank" rel="noopener"><svg viewBox="0 0 24 24"><use href="#i-link"/></svg>В Базе приключений</a>`;
    act += `<button class="vbtn" id="v-fav" data-id="${c.id}" aria-pressed="${on}"><svg viewBox="0 0 24 24"><use href="#i-heart"/></svg><span>${on ? "В избранном" : "В избранное"}</span></button>`;
    $("#v-actions").innerHTML = act;
    const notes = [];
    if (c.foundry) notes.push(`Есть готовое для Foundry: ${c.foundry}.`);
    if (c.unfinished) notes.push("Перевод ещё не закончен.");
    if (c.remark) notes.push(c.remark);
    if (c.critique) notes.push(`Отзыв из Базы приключений: ${c.critique}`);
    if (!c.download && c.source && /vk\.com/.test(c.source)) notes.push("Файл лежит в посте ВКонтакте — открой пост, вложение скачивается оттуда.");
    if (c.official && !c.remark) notes.push("Официальные книги Wizards здесь не хранятся — только ссылка.");
    $("#v-note").textContent = notes.join(" ");
    const v = $("#volume"); v.classList.add("is-open"); v.setAttribute("aria-hidden", "false");
    $(".volume__page").scrollTop = 0; $(".volume__book").scrollTop = 0;
    document.body.style.overflow = "hidden";
    history.replaceState(null, "", "#v=" + c.id);
    window.Ambience && Ambience.page();
    setTimeout(() => $(".volume__close").focus({ preventScroll: true }), 50);
  }
  function closeVolume() {
    const v = $("#volume"); if (!v.classList.contains("is-open")) return;
    v.classList.remove("is-open"); v.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    history.replaceState(null, "", location.pathname + location.search);
    if (lastFocus) lastFocus.focus({ preventScroll: true });
  }
  $("#volume").addEventListener("click", (e) => {
    if (e.target.closest("[data-close]")) closeVolume();
    const f = e.target.closest("#v-fav"); if (f) toggleFav(f.dataset.id);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { closeVolume(); $("#ribbons").classList.remove("is-open"); }
    if (e.key === "/" && document.activeElement.tagName !== "INPUT") { e.preventDefault(); $("#q").focus(); }
  });

  /* ——— d20 ——— */
  $("#roll").addEventListener("click", () => {
    const btn = $("#roll");
    if (!VIEW.length) { toast("Под такие фильтры бросать нечего — ослабь их"); return; }
    if (btn.classList.contains("is-rolling")) return;
    closeVolume();
    btn.classList.add("is-rolling"); window.Ambience && Ambience.dice();
    const n = 1 + Math.floor(Math.random() * 20), c = VIEW[Math.floor(Math.random() * VIEW.length)];
    setTimeout(() => {
      btn.classList.remove("is-rolling");
      toast(`На кубике ${n}${n === 20 ? " — крит! Отличный выбор" : n === 1 ? " — но книга всё равно хорошая" : ""}`);
      const el = document.querySelector(`.book[data-id="${c.id}"]`);
      if (!el) { openVolume(c); return; }
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.classList.add("is-pulled");
      setTimeout(() => { el.classList.remove("is-pulled"); openVolume(c); }, 1000);
    }, 1000);
  });

  /* ——— Разделы, поиск, сортировка, сброс ——— */
  document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) => { x.classList.toggle("is-on", x === t); x.setAttribute("aria-selected", x === t); });
    st.section = t.dataset.section; st.sel = {}; st.more.clear();
    update(); window.scrollTo({ top: 0, behavior: "smooth" });
  }));
  let qT;
  $("#q").addEventListener("input", (e) => { clearTimeout(qT); qT = setTimeout(() => { st.q = norm(e.target.value.trim()); update(); }, 140); });
  $("#sort").addEventListener("change", (e) => { st.sort = e.target.value; renderShelves(); });
  function reset() { st.sel = {}; st.q = ""; $("#q").value = ""; st.more.clear(); update(); }
  $("#reset").addEventListener("click", reset);
  $("#reset2").addEventListener("click", reset);
  $("#open-filters").addEventListener("click", () => $("#ribbons").classList.add("is-open"));
  $("#close-filters").addEventListener("click", () => $("#ribbons").classList.remove("is-open"));

  /* ——— Звук ——— */
  $("#sound").addEventListener("click", () => {
    if (!window.Ambience) return;
    const on = Ambience.toggle(), b = $("#sound");
    b.setAttribute("aria-pressed", on);
    b.querySelector("use").setAttribute("href", on ? "#i-sound-on" : "#i-sound-off");
    toast(on ? "Камин потрескивает, за окном лес" : "Тишина в библиотеке");
  });

  let toastT;
  function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("is-on"); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("is-on"), 2400); }

  /* ——— Пыль в луче свечи ——— */
  (function dust() {
    const cv = $("#dust"), cx = cv.getContext("2d"), slow = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0.35 : 1;
    let W, H, P = [], dpr = Math.min(devicePixelRatio || 1, 2);
    function size() {
      W = innerWidth; H = innerHeight; cv.width = W * dpr; cv.height = H * dpr; cx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.min(80, Math.round((W * H) / 22000));
      P = Array.from({ length: n }, () => ({ x: Math.random() * W, y: Math.random() * H, r: 0.4 + Math.random() * 1.5, vx: (Math.random() - 0.3) * 0.12, vy: -0.03 - Math.random() * 0.1, ph: Math.random() * 6.28 }));
    }
    size(); addEventListener("resize", size);
    function frame(t) {
      if (!document.hidden) {
        cx.clearRect(0, 0, W, H);
        for (const p of P) {
          p.x += (p.vx + Math.sin(t / 3000 + p.ph) * 0.06) * slow; p.y += p.vy * slow;
          if (p.y < -5) { p.y = H + 5; p.x = Math.random() * W; } if (p.x > W + 5) p.x = -5; if (p.x < -5) p.x = W + 5;
          const light = Math.max(0.15, 1 - Math.hypot(p.x / W, p.y / H) * 0.9);
          const a = (0.25 + 0.35 * Math.sin(t / 900 + p.ph * 3) ** 2) * light;
          cx.beginPath(); cx.fillStyle = `rgba(255,214,150,${a.toFixed(3)})`; cx.arc(p.x, p.y, p.r, 0, 6.283); cx.fill();
        }
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  })();

  /* ——— Старт ——— */
  fetch("data/cards.json").then((r) => r.json()).then((data) => {
    ALL = data; ALL.forEach((c) => byId.set(c.id, c));
    $("#fav-n").textContent = favs.size;
    const cnt = (s) => ALL.filter((c) => (c.section || "adventure") === s).length;
    const a = cnt("adventure"), l = cnt("lore"), t = cnt("tool");
    $("#count-line").textContent = [`${fmt(a)} ${plural(a, ...SECTION_WORD.adventure)}`, l && `${fmt(l)} ${plural(l, ...SECTION_WORD.lore)}`, t && `${fmt(t)} ${plural(t, ...SECTION_WORD.tool)}`].filter(Boolean).join(" · ");
    update();
    fetch("data/meta.json").then((r) => r.json()).then((meta) => {
      const line = $("#count-line");
      if (meta.driveRoot) line.insertAdjacentHTML("beforeend", ` · <a class="link" href="${esc(meta.driveRoot)}" target="_blank" rel="noopener">вся библиотека на Диске</a>`);
      if (meta.updated) line.title = `Обновлено ${meta.updated}`;
    }).catch(() => {});
    const m = location.hash.match(/^#v=(\w+)/); if (m && byId.get(m[1])) openVolume(byId.get(m[1]));
  }).catch(() => { $("#count-line").textContent = "Не удалось открыть библиотеку — обнови страницу"; });
})();
