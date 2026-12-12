#!/usr/bin/env python3
"""Slide decks and finished events' YouTube thumbnails served from the small per-year file sites, just before the
main site is published.

The main site re-uploads every file on every publish, and GitHub Pages supports 1 GB; SREday was at 1.8 GB
(2026-12-12). Slide decks never change once uploaded, so each year's decks live on their own small GitHub Pages
site (repository files-<year> next to this one, which fills itself from this repository's <event>/slides/ folders).

For every deck in the built site this step asks the year's file site what it holds (manifest.json: path -> sha256).
A deck goes out of the main site only when the file site serves the very same bytes; its link on the talk page then
points there. A deck the file site does not have yet (uploaded today, site down, any doubt) stays on the main site
exactly as before and moves at a later build. Nothing in the repo changes.

The same goes for the YouTube thumbnails (<event>/teasers/<speaker>.png) of finished events (the folders under
past/): 331 MB on SREday. Only the download link on the event's teasers page names them, and that page fetches the
picture itself, so the link simply points at the file site. Upcoming events keep theirs on the main site. The video
factory asks the main site first and the file site second (live-factory/live_factory/youtube.py).

  FILE_SITES=https://sreday.github.io/files-{year}  python3 _build/file_sites.py static
To switch off: remove FILE_SITES from the workflow (the decks then go out with the main site again).
"""
import hashlib, html, json, os, re, sys, urllib.parse, urllib.request

EVENT = re.compile(r'^(20\d\d)-')
TEXT = {'html', 'js', 'json', 'xml', 'txt', 'css'}


def manifest(base):
    try:
        req = urllib.request.Request(base + '/manifest.json?t=%d' % os.getpid(), headers={'User-Agent': 'site-build'})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r).get('files') or {}
    except Exception as e:   # no file site for that year, or it is not answering: every deck stays where it is
        print('  %s: no list (%s) - its decks stay on the main site' % (base, type(e).__name__))
        return {}


def main():
    site = sys.argv[1]
    pattern = os.environ.get('FILE_SITES', '').strip().rstrip('/')
    if not pattern:
        print('FILE_SITES is not set: slide decks go out with the main site')
        return
    lists, moved, freed, stayed = {}, 0, 0, 0
    for ev in sorted(os.listdir(site)):
        m = EVENT.match(ev)
        folder = os.path.join(site, ev, 'slides')
        if not m or not os.path.isdir(folder):
            continue
        base = pattern.replace('{year}', m.group(1))
        if base not in lists:
            lists[base] = manifest(base)
        have = lists[base]
        decks = [n for n in sorted(os.listdir(folder)) if n.lower().endswith('.pdf')]
        ready = {}
        for name in decks:
            path = os.path.join(folder, name)
            with open(path, 'rb') as f:
                same = have.get('%s/slides/%s' % (ev, name)) == hashlib.sha256(f.read()).hexdigest()
            if same:
                ready[name] = path
            else:
                stayed += 1
        if not ready:
            continue
        # every way a page can spell the link: plain, URL-encoded, HTML-escaped
        pages = []
        for root, _, names in os.walk(os.path.join(site, ev)):
            for n in names:
                if n.rsplit('.', 1)[-1].lower() in TEXT:
                    pages.append(os.path.join(root, n))
        for p in pages:
            with open(p, encoding='utf-8', errors='surrogateescape') as f:
                text = f.read()
            if 'slides/' not in text:
                continue
            new = text
            depth = os.path.relpath(os.path.dirname(p), os.path.join(site, ev))
            prefix = '' if depth == '.' else '../' * (depth.count(os.sep) + 1)
            for name in ready:
                target = '%s/%s/slides/%s' % (base, ev, urllib.parse.quote(name))
                for spelled in {name, urllib.parse.quote(name), html.escape(name), html.escape(urllib.parse.quote(name))}:
                    for lead in ('"', "'"):
                        for rel in (prefix + 'slides/', './' + prefix + 'slides/'):
                            new = new.replace(lead + rel + spelled, lead + target)
            if new != text:
                with open(p, 'w', encoding='utf-8', errors='surrogateescape') as f:
                    f.write(new)
        # a deck leaves only when no page of the event still asks for the local copy
        left = ''
        for p in pages:
            with open(p, encoding='utf-8', errors='surrogateescape') as f:
                left += f.read() + '\n'
        left = re.sub(re.escape(base) + r'/[^"\'\s<>]*', '', left)
        for name, path in ready.items():
            if any(s in left for s in {name, urllib.parse.quote(name), html.escape(name)}):
                stayed += 1
                continue
            freed += os.path.getsize(path)
            os.remove(path)
            moved += 1
        if not os.listdir(folder):
            os.rmdir(folder)
    print('Slide decks: %d served from the file sites (%d MB off the main site), %d still on the main site' % (moved, freed >> 20, stayed))
    thumbnails(site, pattern, lists)


def thumbnails(site, pattern, lists):
    finished = set(os.listdir('past')) if os.path.isdir('past') else set()
    attr = re.compile(r'(?:src|href|poster|srcset|data-src)\s*=\s*["\'](?:\./)?([^"\'?#]+\.png)', re.I)
    moved = freed = stayed = 0
    for ev in sorted(os.listdir(site)):
        m = EVENT.match(ev)
        folder = os.path.join(site, ev, 'teasers')
        page = os.path.join(folder, 'index.html')
        if not m or ev not in finished or not os.path.isfile(page):
            continue
        base = pattern.replace('{year}', m.group(1))
        if base not in lists:
            lists[base] = manifest(base)
        have = lists[base]
        ready = {}
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not name.lower().endswith('.png') or not os.path.isfile(path):
                continue
            with open(path, 'rb') as f:
                if have.get('%s/teasers/%s' % (ev, name)) == hashlib.sha256(f.read()).hexdigest():
                    ready[name] = path
                else:
                    stayed += 1
        if not ready:
            continue
        with open(page, encoding='utf-8', errors='surrogateescape') as f:
            text = f.read()
        new = text
        for name in ready:
            target = '%s/%s/teasers/%s' % (base, ev, urllib.parse.quote(name))
            for spelled in {urllib.parse.quote(name), html.escape(urllib.parse.quote(name)), name, html.escape(name)}:
                new = new.replace('href="./' + spelled + '?', 'href="' + target + '?').replace('href="./' + spelled + '"', 'href="' + target + '"')
        if new != text:
            with open(page, 'w', encoding='utf-8', errors='surrogateescape') as f:
                f.write(new)
        # a thumbnail leaves only when its download link was moved and nothing else on the event asks for the local file
        local = {urllib.parse.unquote(html.unescape(x)) for x in attr.findall(new) if '/' not in x}
        others = ''
        for root, _, names in os.walk(os.path.join(site, ev)):
            for n in names:
                p = os.path.join(root, n)
                if p != page and n.rsplit('.', 1)[-1].lower() in TEXT:
                    with open(p, encoding='utf-8', errors='surrogateescape') as f:
                        others += f.read() + '\n'
        others = re.sub(re.escape(base) + r'/[^"\'\s<>]*', '', others)
        for name, path in ready.items():
            linked = ('%s/%s/teasers/%s' % (base, ev, urllib.parse.quote(name))) in new
            named = any(('teasers/' + s2) in others for s2 in {name, urllib.parse.quote(name), html.escape(name)})
            if not linked or name in local or named:
                stayed += 1
                continue
            freed += os.path.getsize(path)
            os.remove(path)
            moved += 1
    print('Thumbnails of finished events: %d served from the file sites (%d MB off the main site), %d still on the main site' % (moved, freed >> 20, stayed))


if __name__ == '__main__':
    main()
