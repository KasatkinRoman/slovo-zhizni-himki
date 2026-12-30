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
const localDate = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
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
  return `Ближайшее служение: ${dayMonth(d)}, 11:00`; // the H1 already says Sunday; one line on phones
}

const SERMONS_SHOWN = 8; // desktop shows the first 4 (CSS), phones swipe through all 8

const THUMBS = ["mqdefault", "hqdefault"]; // tried in order; a fresh video may have neither yet

// YouTube answers a missing thumbnail with a 120px grey placeholder (HTTP 404). Try the next size,
// then give up and show the title on a black card instead of a grey box.
function useThumb(thumb, img, id, title, step = 0) {
  img.src = `https://i.ytimg.com/vi/${encodeURIComponent(id)}/${THUMBS[step]}.jpg`;
  const next = () => {
    img.onload = img.onerror = null;
    if (step + 1 < THUMBS.length) { useThumb(thumb, img, id, title, step + 1); return; }
    img.remove();
    thumb.classList.add("no-img");
    thumb.append(el("span", "thumb-title", title));
  };
  img.onload = () => { if (img.naturalWidth <= 120) next(); };
  img.onerror = next;
}

function renderSermons(sermons) {
  const root = $("sermons-list");
  sermons.slice(0, SERMONS_SHOWN).forEach((s) => {
    const a = el("a", "video");
    a.href = `https://www.youtube.com/watch?v=${encodeURIComponent(s.id)}`;
    a.rel = "noopener";
    const date = dayMonth(localDate(s.date));
    const title = s.title || "Воскресное служение";
    const who = s.preacher && !title.includes(s.preacher) ? `, ${s.preacher}` : "";
    a.setAttribute("aria-label", `${title}${who}, ${date}. Видео на YouTube`);
    const thumb = el("span", "thumb");
    const img = el("img");
    img.alt = "";
    img.width = 320; img.height = 180;
    img.loading = "lazy";
    img.referrerPolicy = "no-referrer";
    thumb.append(img);
    useThumb(thumb, img, s.id, title.split(" / ").slice(0, 2).join(" / "));
    a.append(thumb, el("b", "", s.preacher || title), el("small", "", date));
    root.append(a);
  });
}

function setupMap() {
  $("show-map").addEventListener("click", () => { // load the third-party map only when asked
    const f = el("iframe");
    f.src = "https://yandex.ru/map-widget/v1/?text=" + encodeURIComponent("Химки, улица Кирова, 10с1");
    f.title = "Карта: ул. Кирова, 10с1, Химки";
    f.loading = "lazy";
    $("map").replaceChildren(f);
    $("map").classList.add("is-loaded");
    f.focus(); // the button that had focus is gone; keep keyboard users in place
  });
}

const FIELDS = [["name", "укажите, как вас зовут"], ["contact", "укажите телефон или Telegram"], ["consent", "нужно согласие на обработку данных"]];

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
  if (first) { status.textContent = `Не отправлено. Ошибок: ${count}.`; status.classList.add("is-error"); first.focus(); }
  return !first;
}

function clearFixedErrors(form, status) { // an error disappears as soon as the field is corrected
  for (const [name] of FIELDS) {
    const input = form.elements[name];
    const bad = input.type === "checkbox" ? !input.checked : !input.value.trim();
    if (bad || input.getAttribute("aria-invalid") !== "true") continue;
    input.removeAttribute("aria-invalid");
    input.removeAttribute("aria-describedby");
    const err = $(`err-${name}`);
    if (err) err.remove();
  }
  if (!form.querySelector("[aria-invalid=true]") && status.classList.contains("is-error")) { status.textContent = ""; status.classList.remove("is-error"); }
}

const KIND_TEXT = {
  "first-visit": ["Давайте познакомимся", "Оставьте имя и контакт, и мы с вами свяжемся. Можно прийти и без записи."],
  "home-group": ["Хочу в домашнюю группу", "Оставьте имя и контакт, и мы подберём группу рядом с вами."],
  "prayer": ["Молитвенная нужда", "Напишите пару строк о том, что у вас происходит. Мы помолимся за вас."],
  "event": ["Запись на событие", "Напишите, на какое событие вы хотите прийти."],
  "serve": ["Хочу служить", "Оставьте имя и контакт. Мы свяжемся и подскажем, где нужна помощь."],
};

function setupKindTitles(form) { // the heading follows the chosen kind, so it never says "get acquainted" for a prayer request
  const title = document.querySelector("[data-kind-title]"), intro = document.querySelector("[data-kind-intro]");
  const msg = form.querySelector("[data-msg]");
  if (!title || !intro) return;
  const apply = () => {
    const text = KIND_TEXT[form.elements.kind.value];
    if (text) { title.textContent = text[0]; intro.textContent = text[1]; }
    if (msg) msg.hidden = form.elements.kind.value !== "prayer"; // free text only for prayer requests
  };
  form.querySelectorAll("input[name=kind]").forEach((r) => r.addEventListener("change", apply));
  apply();
}

function setupForm() {
  const form = $("request-form"), status = $("form-status");
  setupKindTitles(form);
  const button = form.querySelector("button[type=submit]");
  const label = button.textContent;
  ["input", "change"].forEach((t) => form.addEventListener(t, () => clearFixedErrors(form, status)));
  const busy = (on) => { button.disabled = on; button.setAttribute("aria-busy", String(on)); button.textContent = on ? "Отправляем…" : label; };
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (button.disabled || !validate(form, status)) return; // no double submit while sending
    const f = new FormData(form);
    const body = Object.fromEntries(f.entries());
    body.consent = true;
    status.classList.remove("is-error");
    status.textContent = "Отправляем…";
    busy(true);
    try {
      const r = await fetch("/api/request", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const j = await r.json();
      if (r.ok) { showDone(form); return; }
      status.textContent = j.error || "Не получилось отправить.";
    } catch {
      status.textContent = "Не получилось отправить. Позвоните нам: +7 (926) 484-84-99.";
    }
    status.classList.add("is-error");
    busy(false);
  });
}

function showDone(form) { // the thank-you note replaces the form, and gets focus so screen readers read it
  const done = el("div", "form-done");
  done.tabIndex = -1;
  done.setAttribute("role", "status");
  done.append(el("p", "form-done-h", "Спасибо!"), el("p", "", "Мы получили ваше сообщение и свяжемся с вами."));
  form.replaceWith(done);
  done.focus();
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

function setupStickyCta() { // the phone bottom button stays out of the way while the hero or the form is on screen
  const cta = $("sticky-cta");
  if (!cta || !("IntersectionObserver" in window)) return;
  const seen = new Set();
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => (e.isIntersecting ? seen.add(e.target) : seen.delete(e.target)));
    cta.hidden = seen.size > 0;
  });
  [$("top"), $("request")].forEach((n) => io.observe(n));
}

// Phone menu (<details>): closes on Escape (focus back to «Меню»), on a click outside, when focus leaves it and after choosing an item.
function setupMenu() {
  const menu = document.querySelector("details.menu");
  if (!menu) return;
  const summary = menu.querySelector("summary");
  const close = () => { menu.open = false; };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && menu.open) { close(); summary.focus(); } });
  document.addEventListener("click", (e) => { if (menu.open && !menu.contains(e.target)) close(); });
  menu.addEventListener("focusout", (e) => { if (e.relatedTarget && !menu.contains(e.relatedTarget)) close(); });
  menu.querySelectorAll(".menu-list a").forEach((a) => a.addEventListener("click", close));
}

// Reveal-on-scroll: the class that hides content is added here, so without JS (or with reduced motion) nothing is hidden.
function setupReveal() {
  if (!("IntersectionObserver" in window) || !matchMedia("(prefers-reduced-motion: no-preference)").matches) return;
  const io = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting) return;
    e.target.classList.add("in");
    io.unobserve(e.target);
  }), { threshold: 0.15 });
  document.querySelectorAll(".sec-head, .events, .steps, .tiles, .about-split .text, .past").forEach((n) => { n.classList.add("reveal"); io.observe(n); });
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
    out.push({ key: "youtube", label: "YouTube", src: `https://www.youtube-nocookie.com/embed/${live.youtube.id}?rel=0`, link: `https://www.youtube.com/watch?v=${live.youtube.id}` });
  }
  if (live.vk && VK_OID.test(live.vk.oid || "") && VK_ID.test(live.vk.id || "") && VK_HASH.test(live.vk.hash || "")) {
    const link = `https://vkvideo.ru/video${live.vk.oid}_${live.vk.id}`;
    // VK refuses to embed without the hash from "Share → Export"; then show a big link instead of a broken player.
    const src = live.vk.hash ? `https://vk.com/video_ext.php?oid=${live.vk.oid}&id=${live.vk.id}&hash=${live.vk.hash}` : "";
    out.push({ key: "vk", label: "ВКонтакте", src, link });
  }
  return out;
}

function showLiveSource(pick) {
  let player;
  if (pick.src) {
    player = el("iframe");
    player.src = pick.src;
    player.title = `Трансляция: ${pick.label}`;
    player.allow = "encrypted-media; fullscreen; picture-in-picture"; // no autoplay: the viewer starts the stream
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
  // the switch buttons stay in place (focus is kept); only their pressed state changes
  $("live-tabs").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.key === pick.key)));
  $("live-link").textContent = pick.label;
  $("live-link").href = pick.link;
}

function renderLive(live) {
  const section = $("live");
  const sources = live && live.on && live.until && Date.parse(live.until) > Date.now() ? liveSources(live) : [];
  if (!sources.length) { section.hidden = true; $("live-player").replaceChildren(); liveShown = ""; return; }
  $("live-title").textContent = live.title || "Воскресное служение";
  const signature = sources.map((s) => s.src).join("|");
  if (signature !== liveShown) { // do not restart the video on every poll
    liveShown = signature;
    const tabs = $("live-tabs");
    tabs.hidden = sources.length < 2;
    tabs.replaceChildren(...(sources.length > 1 ? sources.map((s) => {
      const b = el("button", "", s.label);
      b.type = "button";
      b.dataset.key = s.key;
      b.addEventListener("click", () => showLiveSource(s));
      return b;
    }) : []));
    showLiveSource(sources[0]);
  }
  section.hidden = false;
}

function pollLive() {
  getJSON("/slovo-zhizni-himki/data/live.json").then(renderLive).catch(() => renderLive(null));
}

function setupHeroVideo() {
  const video = $("hero-video");
  const button = $("hero-pause");
  const label = () => { button.textContent = video.paused ? "Включить видео" : "Пауза"; };
  video.addEventListener("play", label);
  video.addEventListener("pause", label);
  button.addEventListener("click", () => (video.paused ? video.play() : video.pause()));
  // started from here, not by autoplay: reduced-motion and data-saver visitors never download the 1-2 MB video
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches || (navigator.connection && navigator.connection.saveData);
  if (!still) video.play().catch(() => {}); // a refused autoplay (iOS low power) just leaves the poster and the button
  label();
  button.hidden = false;
}

if ($("top")) { // home page only
  setupHeroVideo();
  $("next-service").textContent = nextSundayLabel();
  setupStickyCta();
  const kind = new URLSearchParams(location.search).get("kind"); // links from /groups/, /serve/ pre-select the form
  const radio = kind && document.querySelector(`input[name=kind][value="${CSS.escape(kind)}"]`);
  if (radio) radio.checked = true;
  getJSON("/slovo-zhizni-himki/data/sermons.json").then(renderSermons).catch(() => { $("sermons").hidden = true; });
  pollLive();
  setInterval(pollLive, LIVE_POLL_MS);
}
if ($("request-form")) setupForm();
if ($("show-map")) setupMap();
if ($("copy-req")) setupCopy();
setupMenu();
setupReveal();
getJSON("/slovo-zhizni-himki/data/site.json").then(renderSite).catch(() => {});
