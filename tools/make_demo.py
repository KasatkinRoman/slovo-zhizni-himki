"""Builds docs/ for GitHub Pages: a copy of site/ whose root-absolute paths get the repo prefix.

Usage: python3 tools/make_demo.py [/repo-prefix]     (default /slovo-zhizni-himki)
The demo is a PROTOTYPE snapshot: noindex, request forms and live player do not work without the server.
site/ itself is not touched.
"""
import os
import re
import shutil
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC, DST = os.path.join(ROOT, "site"), os.path.join(ROOT, "docs")
NOTE = '<div class="banner" role="note">Прототип сайта: формы заявок и прямой эфир работают только на настоящем сервере.</div>'


def rewrite_html(text, prefix):
    text = re.sub(r'((?:href|src|poster)=")/(?!/)', lambda m: m.group(1) + prefix + "/", text)
    text = text.replace('<link rel="stylesheet"', '<meta name="robots" content="noindex">\n<link rel="stylesheet"', 1)
    return text.replace('<div id="banner" class="banner" role="status" hidden></div>', '<div id="banner" class="banner" role="status" hidden></div>\n' + NOTE, 1)


def rewrite_js(text, prefix):
    for old in ('"/data/', "`/events/"):
        text = text.replace(old, old[0] + prefix + old[1:])
    return text


def main(prefix="/slovo-zhizni-himki"):
    shutil.rmtree(DST, ignore_errors=True)  # docs/ is generated only
    shutil.copytree(SRC, DST, ignore=shutil.ignore_patterns("content", "changes.jsonl", ".DS_Store", "robots.txt", "sitemap.xml"))
    for folder, _, files in os.walk(DST):
        for name in files:
            path = os.path.join(folder, name)
            if name.endswith((".html", ".js")):
                with open(path, encoding="utf-8") as f:
                    text = f.read()
                with open(path, "w", encoding="utf-8") as f:
                    f.write(rewrite_html(text, prefix) if name.endswith(".html") else rewrite_js(text, prefix))
    with open(os.path.join(DST, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nDisallow: /\n")
    open(os.path.join(DST, ".nojekyll"), "w").close()
    print(f"demo built in {DST} with prefix {prefix}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
