// Renders site data. All dynamic text goes through textContent, never innerHTML:
// the data comes from the bot, so it must not be able to inject markup.
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text;
  return n;
};
const getJSON = (path) => fetch(path, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : Promise.reject(path)));
const MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"];
const WEEKDAYS = ["воскресенье", "понедельник", "вторник", "среда", "четверг", "пятница", "суббота"];
const localDate = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
const isoToday = () => { const n = new Date(); return `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, "0")}-${String(n.getDate()).padStart(2, "0")}`; };
const dayMonth = (d) => `${d.getDate()} ${MONTHS[d.getMonth()]}`;

function renderSite(site) {
  if (site.banner && site.banner.active && site.banner.text) {
    $("banner").textContent = site.banner.text;
    $("banner").hidden = false;
  }
  if (!$("services") || !site.services || !site.services.length) return;
  const list = $("services");
  list.replaceChildren(...site.services.map((s) => {
    const li = el("li");
    li.append(el("b", "", s.time), el("span", "", `${s.name}, ${s.day}`));
    return li;
  }));
}

function nextSundayLabel() {
  const n = new Date();
  const add = (7 - n.getDay()) % 7 || (n.getHours() >= 13 ? 7 : 0); // Sunday after 13:00 -> next week
  const d = new Date(n.getFullYear(), n.getMonth(), n.getDate() + add);
  return `Ближайшее служение: воскресенье, ${dayMonth(d)}, 11:00`;
}

function renderSermons(sermons) {
  const root = $("sermons-list");
  sermons.slice(0, 12).forEach((s) => {
    const a = el("a", "video");
    a.href = `https://www.youtube.com/watch?v=${encodeURIComponent(s.id)}`;
    a.rel = "noopener";
    const thumb = el("span", "thumb");
    const img = el("img");
    img.src = `https://i.ytimg.com/vi/${encodeURIComponent(s.id)}/mqdefault.jpg`;
    img.alt = "";
    img.width = 320; img.height = 180;
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    thumb.append(img);
    a.append(thumb, el("b", "", s.preacher || s.title), el("small", "", dayMonth(localDate(s.date))));
    root.append(a);
  });
}

function setupCarousel(root) {
  const track = root.querySelector(".car-track");
  const step = (dir) => () => track.scrollBy({ left: dir * track.clientWidth * 0.8 });
  root.querySelector(".prev").addEventListener("click", step(-1));
  root.querySelector(".next").addEventListener("click", step(1));
}

const WD_SHORT = ["вс", "пн", "вт", "ср", "чт", "пт", "сб"];
const STRIP_DAYS = 14;

function renderSchedule(data) {
  const events = data.events || [];
  const today = isoToday();
  const days = Array.from({ length: STRIP_DAYS }, (_, i) => {
    const d = localDate(today); d.setDate(d.getDate() + i);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  });
  const has = new Set(events.map((e) => e.date));
  const strip = $("day-strip"), list = $("day-list");
  const show = (iso) => {
    strip.querySelectorAll(".day").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.iso === iso)));
    const rows = events.filter((e) => e.date === iso);
    list.replaceChildren(...(rows.length ? rows.map((e) => {
      const row = el("div", "day-row");
      const title = el("h3");
      if (e.slug) { const a = el("a", "", e.title); a.href = `/slovo-zhizni-himki/events/${e.slug}/`; title.append(a); } else title.textContent = e.title;
      const body = el("div"); body.append(title);
      const sub = [e.note, e.place].filter(Boolean).join(" · ");
      if (sub) body.append(el("p", "", sub));
      row.append(el("div", "t", e.time ? (e.end ? `${e.time}–${e.end}` : e.time) : "весь день"), body);
      return row;
    }) : [el("p", "day-empty", "В этот день событий нет. Посмотрите другой день или весь календарь.")]));
  };
  strip.replaceChildren(...days.map((iso) => {
    const d = localDate(iso);
    const b = el("button", `day${[0, 6].includes(d.getDay()) ? " weekend" : ""}${has.has(iso) ? " has" : ""}`);
    b.type = "button";
    b.dataset.iso = iso;
    b.setAttribute("aria-label", `${dayMonth(d)}, ${WEEKDAYS[d.getDay()]}${has.has(iso) ? ", есть события" : ""}`);
    b.append(el("b", "", String(d.getDate())), el("span", "", WD_SHORT[d.getDay()]));
    b.addEventListener("click", () => show(iso));
    return b;
  }));
  show(days.find((iso) => has.has(iso)) || today);
}

function setupMap() {
  $("show-map").addEventListener("click", () => { // load the third-party map only when asked
    const f = el("iframe");
    f.src = "https://yandex.ru/map-widget/v1/?text=" + encodeURIComponent("Химки, улица Кирова, 10с1");
    f.title = "Карта: ул. Кирова, 10с1, Химки";
    f.loading = "lazy";
    $("map").replaceChildren(f);
  });
}

function setupHomeExtras() {
  document.querySelectorAll(".carousel").forEach(setupCarousel);
  $("prayer-btn").addEventListener("click", () => { document.querySelector("input[name=kind][value=prayer]").checked = true; });
}

function validate(form, status) {
  form.querySelectorAll(".err").forEach((n) => n.remove());
  let first = null, count = 0;
  for (const [name, msg] of FIELDS) {
    const input = form.elements[name];
    const bad = input.type === "checkbox" ? !input.checked : !input.value.trim();
    if (!bad) { input.removeAttribute("aria-invalid"); input.removeAttribute("aria-describedby"); continue; }
    const err = el("span", "err", `Ошибка: ${msg}`);
    err.id = `err-${name}`;
    input.closest("label").after(err);
    input.setAttribute("aria-invalid", "true");
    input.setAttribute("aria-describedby", err.id);
    first = first || input;
    count++;
  }
  if (first) { status.textContent = `Не отправлено. Ошибок: ${count}.`; first.focus(); }
  return !first;
}

const KIND_TEXT = {
  "first-visit": ["Давайте познакомимся", "Оставьте имя и контакт, и мы с вами свяжемся. Можно прийти и без записи."],
  "home-group": ["Хочу в домашнюю группу", "Оставьте имя и контакт, и мы подберём группу рядом с вами."],
  "prayer": ["Молитвенная нужда", "Напишите, о чём помолиться. Мы получим сообщение и помолимся за вас."],
  "event": ["Запись на событие", "Напишите, на какое событие вы хотите прийти."],
  "serve": ["Хочу служить", "Расскажите, что вам интересно или что вы умеете. Мы подскажем, где нужна помощь."],
};

function setupKindTitles(form) { // the heading follows the chosen kind, so it never says "get acquainted" for a prayer request
  const title = document.querySelector("[data-kind-title]"), intro = document.querySelector("[data-kind-intro]");
  if (!title || !intro) return;
  const apply = () => {
    const text = KIND_TEXT[form.elements.kind.value];
    if (text) { title.textContent = text[0]; intro.textContent = text[1]; }
  };
  form.querySelectorAll("input[name=kind]").forEach((r) => r.addEventListener("change", apply));
  apply();
}

function setupForm() {
  const form = $("request-form"), status = $("form-status");
  setupKindTitles(form);
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (!validate(form, status)) return;
    const f = new FormData(form);
    const body = Object.fromEntries(f.entries());
    body.consent = true;
    status.textContent = "Отправляем…";
    try {
      const r = await fetch("/api/request", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const j = await r.json();
      status.textContent = r.ok ? "Спасибо! Мы получили ваше сообщение и свяжемся с вами." : j.error || "Не получилось отправить.";
      if (r.ok) form.reset();
    } catch {
      status.textContent = "Не получилось отправить. Позвоните нам: +7 (926) 484-84-99.";
    }
  });
}

function setupCopy() {
  $("copy-req").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("requisites").innerText);
      $("copy-status").textContent = "Скопировано";
    } catch {
      $("copy-status").textContent = "Не удалось скопировать, выделите текст вручную.";
    }
  });
}

function setupStickyCta() {
  const cta = $("sticky-cta"), form = $("request");
  if (!("IntersectionObserver" in window)) return;
  new IntersectionObserver(([e]) => { cta.hidden = e.isIntersecting; }).observe(form);
}

// Live broadcast. live.json is written only by the bot / check_live.py; ids are re-validated here
// so a bad value can never turn into an arbitrary iframe address.
const LIVE_POLL_MS = 30000;
const YT_ID = /^[A-Za-z0-9_-]{11}$/;
const VK_OID = /^-?\d{1,12}$/, VK_ID = /^\d{1,12}$/, VK_HASH = /^[0-9a-f]{0,32}$/;
let liveShown = "";

function liveSources(live) {
  const out = [];
  if (live.youtube && YT_ID.test(live.youtube.id || "")) {
    out.push({ key: "youtube", label: "YouTube", src: `https://www.youtube-nocookie.com/embed/${live.youtube.id}?autoplay=1&rel=0`, link: `https://www.youtube.com/watch?v=${live.youtube.id}` });
  }
  if (live.vk && VK_OID.test(live.vk.oid || "") && VK_ID.test(live.vk.id || "") && VK_HASH.test(live.vk.hash || "")) {
    const link = `https://vkvideo.ru/video${live.vk.oid}_${live.vk.id}`;
    // VK refuses to embed without the hash from "Share → Export"; then show a big link instead of a broken player.
    const src = live.vk.hash ? `https://vk.com/video_ext.php?oid=${live.vk.oid}&id=${live.vk.id}&hash=${live.vk.hash}&autoplay=1` : "";
    out.push({ key: "vk", label: "ВКонтакте", src, link });
  }
  return out;
}

function showLiveSource(sources, pick) {
  let player;
  if (pick.src) {
    player = el("iframe");
    player.src = pick.src;
    player.title = `Трансляция: ${pick.label}`;
    player.allow = "autoplay; encrypted-media; fullscreen; picture-in-picture";
    player.allowFullscreen = true;
    player.referrerPolicy = "strict-origin-when-cross-origin";
  } else { // VK without the share hash cannot be embedded: show a link instead of a broken player
    const a = el("a", "btn", `Смотреть эфир: ${pick.label}`);
    a.href = pick.link;
    a.rel = "noopener";
    player = el("div", "live-fallback");
    player.append(a);
  }
  $("live-player").replaceChildren(player);
  $("live-tabs").replaceChildren(...(sources.length > 1 ? sources.map((s) => {
    const b = el("button", "", s.label);
    b.type = "button";
    b.setAttribute("aria-pressed", String(s.key === pick.key));
    b.addEventListener("click", () => showLiveSource(sources, s));
    return b;
  }) : []));
  $("live-link").textContent = pick.label;
  $("live-link").href = pick.link;
}

function renderLive(live) {
  const section = $("live");
  const sources = live && live.on && live.until && Date.parse(live.until) > Date.now() ? liveSources(live) : [];
  if (!sources.length) { section.hidden = true; $("live-player").replaceChildren(); liveShown = ""; return; }
  $("live-title").textContent = live.title || "Воскресное служение";
  const signature = sources.map((s) => s.src).join("|");
  if (signature !== liveShown) { liveShown = signature; showLiveSource(sources, sources[0]); } // do not restart the video on every poll
  section.hidden = false;
}

function pollLive() {
  getJSON("/slovo-zhizni-himki/data/live.json").then(renderLive).catch(() => renderLive(null));
}

if ($("top")) { // home page only
  $("next-service").textContent = nextSundayLabel();
  setupStickyCta();
  const kind = new URLSearchParams(location.search).get("kind"); // links from /groups/, /serve/ pre-select the form
  const radio = kind && document.querySelector(`input[name=kind][value="${CSS.escape(kind)}"]`);
  if (radio) radio.checked = true;
  setupHomeExtras();
  getJSON("/slovo-zhizni-himki/data/schedule.json").then(renderSchedule).catch(() => { $("schedule").hidden = true; });
  getJSON("/slovo-zhizni-himki/data/sermons.json").then(renderSermons).catch(() => { $("sermons").hidden = true; });
  pollLive();
  setInterval(pollLive, LIVE_POLL_MS);
}
if ($("request-form")) setupForm();
if ($("show-map")) setupMap();
if ($("copy-req")) setupCopy();
getJSON("/slovo-zhizni-himki/data/site.json").then(renderSite).catch(() => {});
