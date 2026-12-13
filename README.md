# Сайт церкви «Слово жизни» Химки — прототип

Статичный сайт без админ-панели + Telegram-бот, который единственный пишет данные сайта.
Стек: HTML/CSS/JS и Python 3 (только стандартная библиотека, ничего устанавливать не нужно).

## Структура
- `site/` — сайт. Данные в `site/data/*.json` (события, расписание, плашка, проповеди).
- `bot/store.py` — единственное место, где пишутся данные сайта (атомарно, с журналом изменений).
- `bot/bot.py` — бот для админов + приём заявок с формы сайта (`POST /api/request`).
- `tools/sync_sermons.py` — подтягивает проповеди из YouTube RSS (запускать по cron).
- Брендбук: из `/Volumes/z11/projects/church-brandbook` (шрифты и логотипы скопированы в `site/assets`).

## Посмотреть сайт локально
    cd site && python3 -m http.server 8099   # открыть http://127.0.0.1:8099

## Тесты бота
    cd bot && python3 -m unittest discover -s tests

## Запуск бота (когда будет токен)
    BOT_TOKEN=... ADMIN_IDS=111,222 python3 bot/bot.py
Токен выдаёт @BotFather. ADMIN_IDS — Telegram-ID админов; остальным бот не отвечает.
Бот слушает форму на 127.0.0.1:8081; на сервере nginx должен проксировать `/api/` туда.

## Команды бота
/banner Текст · /banner (убрать) · /live ссылка · /live off · /cancel. События бот больше не добавляет: их источник — календарь.
Каждое изменение сначала показывается и требует кнопки «Да».

## Что ещё не сделано (TODO до запуска)
- Реквизиты и оферта для пожертвований; политика обработки персональных данных (152-ФЗ).
- День недели молитвенного вечера; описания служений от пасторов; страница «О церкви».
- Домен, хостинг, nginx, HTTPS, cron для `sync_sermons.py`.
- Веб-лицензия на Halvar (в брендбуке сказано «купили», но для сайта нужна веб-версия шрифта).
- Обложки проповедей грузятся с серверов YouTube (i.ytimg.com): решить, устраивает ли это по приватности.
- События берутся из публичного календаря (Apple Календарь «Слово жизни Химки»), см. раздел «Calendar».
- Ответы пасторов на 8 вопросов (формат встречи, дресс-код, длительность, дети, призывы выйти вперёд, пожертвования гостей, встреча у входа, кто отвечает на заявки): после них дописать FAQ в «Что будет в воскресенье».
- Фото людей (зал, дети, пастор) с согласием: сейчас сайт держится на типографике и свечениях.
- SEO: домен, canonical и Open Graph URL, sitemap.xml, Яндекс.Метрика, Вебмастер, карточка в Яндекс.Бизнесе; шрифты в WOFF2.
- Политика обработки персональных данных (ссылка у галочки согласия).


## Live broadcast

- `site/data/live.json` is written only by the bot (`/live <link>`, `/live off`, `/live`) and by `tools/check_live.py`.
- The site polls it every 30 s; when `on` and `until` is in the future, a player appears above the hero.
- YouTube: `tools/check_live.py` (cron, every minute on Sundays 10:00-14:00 MSK, every 10 min otherwise). Not verified against a real live stream yet.
- VK: send `/live <link>` to the bot. For an embedded player use the address from VK "Share -> Export" (contains `hash=`); a plain `vkvideo.ru/video-OID_ID` link shows a "watch on VK" button instead.
- A manual link expires after 4 hours.


## Calendar (single source of events)

Events come from the published iCloud calendar; nobody edits the site for events.
Pipeline, run on the server every 10 minutes (cron):

```
python3 tools/sync_calendar.py "<webcal or https calendar link>"   # -> site/data/calendar.json (public events only)
SITE_URL=https://<domain> python3 tools/build_site.py              # -> site/calendar/, site/events/, home block, sitemap.xml
```

- Default is DENY: only titles starting with a public word (see `PUBLIC_PREFIXES` in `tools/sync_calendar.py`) are published; birthdays and internal meetings are never published. A new kind of event needs its word added there.
- Weekly services and all-day labels (e.g. "3 Адвент") appear in the calendar but get no own page.
- The calendar link is NOT stored in the repo: pass it from the cron line / environment.
- Generated (do not edit): `site/calendar/`, `site/events/`, `site/sitemap.xml`, `site/data/schedule.json`, the block between `<!--SLIDES-->` markers in `site/index.html`.
- Tests: `cd tools && python3 -I -m unittest discover -s .`

## Photo placeholders (TODO: replace with real photos)

Elements `class="ph"` with a `data-photo` caption are placeholders (hero welcome slide, "about" block). Find them: `grep -n 'class="ph"' site/index.html`.

## Site brandbook

`brandbook/index.html` — design rules (colours with checked contrast, type, layout, live components from `site/style.css`) and the wolrus.ru comparison. Open it by double click. Keep it in sync when `site/style.css` tokens change.

## Demo (GitHub Pages)

Prototype snapshot for review: https://kasatkinroman.github.io/slovo-zhizni-himki/ (noindex; forms and live player do not work without the server).
Rebuild: `python3 tools/make_demo.py` (writes `docs/`), commit, push.
