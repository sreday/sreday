"""Set an event card from nothing: brand ground, brand lettering, city and quarter, day, FREE disc, city drawing (Marek 2026-12-24: every past card up to the standard of the coming ones).

    python _assets/city-art/set_card.py <out folder> <repo> <event> [event ...]      repo = the folder of sreday/website, llmday or platformday; event = 2025-cologne-q2
    ... --city seattle     another drawing than the one that carries the city's name       ... --free / --paid   with or without the FREE disc (else: as the card is now)
    ... --top 60 --widest 420   where the lettering starts, and how wide the title may get             ... --scale 1.05 --left 30 --down 0   place the drawing by hand

City, quarter and day come from the event itself (home/metadata.yml, <event>/metadata.yml), so a card cannot say something else than its page. The drawing is <city>.png here, white on black.
Without --scale the drawing is placed by itself: as low as it takes for the words to stay clear (24 pixels under the date, 22 around every line), as little enlarged as possible.
A card whose own drawing is good: take the drawing out of it first, then set the card with it as --city <path>:
    python _assets/city-art/set_card.py --cut <card> <out.png> "l,t,r,b l,t,r,b"      the boxes hold what is not drawing (words, FREE disc)
A card that only needs a smaller title, because the drawing comes too close:
    python _assets/city-art/set_card.py --title <out folder> <repo> <event> <width in pixels> ["l,t,r,b ..."]      the boxes hold leftovers that go with the old title
LOOK AT THE RESULT before copying it over the card, then make its two layers: _assets/event-cards/split_cards.py.
Needs pillow, numpy, pyyaml. Type: Lato (fonts/, Open Font License). Lettering: the cut-outs of the real logos in home/assets/images, never a font that looks like them.
"""
import argparse, os, re, sys
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, SS = 800, 400, 4                       # the card, and how much bigger the type is drawn before it is brought down
UNDER_DATE, AROUND = 24, 22
INK = .92                                    # the drawing is a touch quieter than the words
WHOLE = ('london.png', 'seattle.png', 'bangalore.png', 'hamburg.png')      # a landmark at the edge that is never cut off (Marek 2026-12-20: Big Ben large on the right)
# ground: r, g and b as a + bx + cy + dx2 + exy + fy2 (x and y from 0 to 1), measured on the 2027 cards
BRANDS = {
    'sreday': dict(letters=('sreday_sre.png', 'sreday_day.png'), letters_h=50, gap=16, top=76, title=(46, 69), date=(26, 127), free=(118, 84, 100), widest=560),
    'llmday': dict(letters=('llmday_llm.png', 'llmday_day.png'), letters_h=35, gap=1.5, top=116, title=(40, 52), date=(23, 102), free=(33, 138, 97), widest=500),
}
MONTHS = 'JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER NOVEMBER DECEMBER'.split()


def font(face, size):
    return ImageFont.truetype(os.path.join(HERE, 'fonts', 'Lato-%s.ttf' % face), round(size * SS))


def words(repo, event):
    """City and quarter, and the day, as the card writes them."""
    home = yaml.safe_load(open(os.path.join(repo, 'home', 'metadata.yml'), encoding='utf-8'))
    e = next(e for k in ('events', 'events_past') for e in home.get(k) or [] if str(e.get('url')).strip('./').rstrip('/') == event)
    name = str(e['name']).split(' ', 1)[1].upper()
    name = re.sub(r'\bNYC\b', 'NEW YORK CITY', name)
    folder = next(d for d in (os.path.join(repo, event), os.path.join(repo, 'past', event)) if os.path.isdir(d))
    day = str(yaml.safe_load(open(os.path.join(folder, 'metadata.yml'), encoding='utf-8'))['date_string']).split(',')[0].upper()
    m, d = day.split(' ', 1)
    return name, '%s %s' % (next(x for x in MONTHS if x.startswith(m[:3])), d), os.path.join(repo, 'home', e['photo_url'])


def ground(card):
    """The brand's ground, measured on a clean card: a surface through the colours where nothing is drawn."""
    a = np.asarray(Image.open(card).convert('RGB')).astype(float)
    yy, xx = np.mgrid[0:H, 0:W]; x, y = xx / W, yy / H
    A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1)
    clean = (yy < H * .18) | (((xx < W * .12) | (xx > W * .88)) & (yy < H * .34))
    out = np.zeros_like(a)
    for c in range(3):
        m = clean
        for _ in range(5):
            with np.errstate(all='ignore'):
                k, *_ = np.linalg.lstsq(A[m], a[..., c][m], rcond=None)
                out[..., c] = A @ k
            m = clean & (np.abs(a[..., c] - out[..., c]) < 8)
    return out


def line(text, face, size, widest):
    """One line of type as a mask, cut to its ink, and how far its ink reaches above the baseline."""
    while True:
        f = font(face, size)
        l, t, r, b = f.getbbox(text, anchor='ls')
        if (r - l) / SS <= widest:
            break
        size -= .25
    im = Image.new('L', (r - l + 4 * SS, b - t + 4 * SS), 0)
    ImageDraw.Draw(im).text((2 * SS - l, 2 * SS - t), text, font=f, fill=255, anchor='ls')
    return im, 2 * SS - t, size


def type_layer(repo, brand, title, date, top):
    """The words as one mask, and the boxes of the three lines."""
    b = BRANDS[brand]; big = Image.new('L', (W * SS, H * SS), 0); boxes = []
    im = [Image.open(os.path.join(repo, 'home', 'assets', 'images', n)).convert('RGBA') for n in b['letters']]
    im = [i.crop(i.getbbox()).getchannel('A') for i in im]
    k = b['letters_h'] * SS / max(i.height for i in im)
    im = [i.resize((round(i.width * k), round(i.height * k)), Image.LANCZOS) for i in im]
    x = (W * SS - sum(i.width for i in im) - round(b['gap'] * SS)) // 2; x0 = x
    for i in im:
        big.paste(255, (x, top * SS), i); x += i.width + round(b['gap'] * SS)
    boxes.append((x0 / SS, top, W - x0 / SS, top + b['letters_h']))
    for text, face, (size, under) in ((title, 'Bold', b['title']), (date, 'Regular', b['date'])):
        m, up, got = line(text, face, size, b['widest'])
        cap = font(face, size).getbbox('H', anchor='ls')[1]           # the cap height: lines are placed by it, not by a Q's tail
        base = (top + under) * SS - cap - (0 if got == size else round((font(face, size).getbbox('H', anchor='ls')[1] - font(face, got).getbbox('H', anchor='ls')[1]) / -2))
        x = (W * SS - m.width) // 2; y = base - up
        big.paste(255, (x, y), m)
        l, t, r, bt = m.getbbox(); boxes.append(((x + l) / SS, (y + t) / SS, (x + r) / SS, (y + bt) / SS))
    return np.asarray(big.resize((W, H), Image.LANCZOS)).astype(float) / 255, boxes


def drawing(src, scale):
    im = Image.open(src).convert('L')
    a = np.asarray(im.resize((round(W * scale), round(im.height * W * scale / im.width)), Image.LANCZOS)).astype(float) / 255
    return np.clip((a - .10) / .85, 0, 1)


def low_enough(art, boxes, x0):
    """The highest place at which the drawing, cut at x0, leaves the words alone."""
    part = art[:, x0:x0 + W]; inked = part > .18
    off = H - art.shape[0]                                            # never above the bottom edge
    for n, (l, t, r, b) in enumerate(boxes):
        air = UNDER_DATE if n == len(boxes) - 1 else AROUND
        rows = np.where(inked[:, max(0, round(l - AROUND)):min(W, round(r + AROUND))].any(1))[0]
        if len(rows):
            off = max(off, round(b + air) - rows[0])
    return off


def place(src, boxes, scale=None, left=None, down=None):
    best = None; whole = os.path.basename(src) in WHOLE
    for s in ([scale] if scale else (1,) if whole else (1, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3)):
        art = drawing(src, s)
        for x0 in ([left or 0] if scale else range(0, art.shape[1] - W + 1, 10)):
            off = H - art.shape[0] + down if down is not None else low_enough(art, boxes, x0)
            score = H - off - 300 * (s - 1)
            if best is None or score > best[0]:
                best = (score, s, x0, off, art)
    _, s, x0, off, art = best
    canvas = np.zeros((H, W)); y0 = max(0, off); part = art[y0 - off:H - off, x0:x0 + W]
    canvas[y0:y0 + part.shape[0]] = part
    return canvas, dict(scale=s, left=x0, top=off, cut_below=off + art.shape[0] - H)


def cut(card, out, boxes):
    """The drawing of a finished card, white on black: what is brighter than the card's own ground, without the grain of the sky."""
    a = np.asarray(Image.open(card).convert('RGB')).astype(float); g = ground(card)
    ink = np.clip((a - g).sum(-1) / (255 - g).sum(-1), 0, 1)
    for b in boxes.split():
        l, t, r, bt = (int(v) for v in b.split(',')); ink[t:bt, l:r] = 0
    ink = np.clip((ink - .03) / .97, 0, 1)
    # the city hangs together; grain does not: keep what is near something large
    near = Image.fromarray((ink > .16).astype(np.uint8) * 255)
    for _ in range(2):
        near = near.filter(ImageFilter.MaxFilter(5))
    near = np.asarray(near) > 0
    keep = np.zeros_like(near); seen = np.zeros_like(near)
    for y0 in range(H - 1, -1, -1):
        for x0 in np.where(near[y0] & ~seen[y0])[0]:
            if seen[y0, x0]:
                continue
            stack = [(y0, x0)]; seen[y0, x0] = True; blob = []
            while stack:
                y, x = stack.pop(); blob.append((y, x))
                for v, w in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= v < H and 0 <= w < W and near[v, w] and not seen[v, w]:
                        seen[v, w] = True; stack.append((v, w))
            if len(blob) > 1500:
                keep[tuple(np.array(blob).T)] = True
    soft = np.asarray(Image.fromarray(keep.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(3))).astype(float) / 255
    ink *= np.clip(soft * 1.6, 0, 1)
    # drawing() takes .10 off the bottom and calls .95 white: give it that room
    Image.fromarray(np.clip((ink / INK * .85 + .10) * 255 * (ink > 0), 0, 255).astype(np.uint8)).save(out, optimize=True)


def smaller_title(out, repo, event, width, gone=''):
    """The card as it is, with its title taken out and set again no wider than `width`."""
    title, date, now = words(repo, event); b = BRANDS[os.path.basename(now).split('-')[0]]
    a = np.asarray(Image.open(now).convert('RGB')).astype(float)
    lit = a.min(-1); rows = np.where((lit[H // 3:H * 6 // 10, W // 3:W * 2 // 3] > 215).sum(1) > 40)[0] + H // 3
    top, bottom = rows[0], rows[0] + round(b['title'][0] * .7165)               # the capitals of the title
    old, _, _ = line(title, 'Bold', b['title'][0], b['widest']); old = old.getbbox()
    half = (old[2] - old[0]) / SS / 2 + 4
    zone = np.zeros((H, W), bool); zone[top - 3:bottom + 10, round(W / 2 - half):round(W / 2 + half) + 1] = True
    base = np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.uint8)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(9))).astype(float) for c in range(3)], -1)
    hole = Image.fromarray(((a - base).max(-1) > 26).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))
    hole = (np.asarray(hole) > 0) & zone
    for g in gone.split():
        l, t, r, bt = (int(v) for v in g.split(',')); hole[t:bt, l:r] = True
    out_a = a.copy(); out_a[hole] = base[hole]
    for _ in range(600):                                                       # the ground closes over the hole from its edges
        m = (np.roll(out_a, 1, 0) + np.roll(out_a, -1, 0) + np.roll(out_a, 1, 1) + np.roll(out_a, -1, 1)) / 4
        out_a[hole] = m[hole]
    m, up, _ = line(title, 'Bold', b['title'][0], int(width)); l, t, r, bt = m.getbbox(); cap = up - t
    big = Image.new('L', (W * SS, H * SS), 0); big.paste(255, ((W * SS - m.width) // 2, round((top + bottom) / 2 * SS + cap / 2 - up)), m)
    ink = np.asarray(big.resize((W, H), Image.LANCZOS)).astype(float)[..., None] / 255
    f = os.path.join(out, os.path.splitext(os.path.basename(now))[0] + '.png'); os.makedirs(out, exist_ok=True)
    Image.fromarray(np.clip(np.rint(out_a * (1 - ink) + 255 * ink), 0, 255).astype(np.uint8)).save(f, optimize=True)
    print(os.path.basename(f), title, 'capitals at', top, bottom, 'now', round((r - l) / SS), 'wide')


def gaps(canvas, boxes):
    """How close the drawing comes to each line of words, in pixels."""
    yy, xx = np.where(canvas > .18); out = []
    for l, t, r, b in boxes:
        dx = np.maximum(np.maximum(l - xx, xx - r), 0); dy = np.maximum(np.maximum(t - yy, yy - b), 0)
        out.append(round(float(np.sqrt(dx * dx + dy * dy).min()), 1))
    return out


def disc(colour):
    """The FREE disc in the top right corner, as on every free event's card."""
    big = Image.new('L', (W * SS, H * SS), 0); d = ImageDraw.Draw(big)
    d.ellipse([v * SS for v in (742 - 76.5, 42 - 76.5, 742 + 76.5, 42 + 76.5)], fill=255)
    ink = Image.new('L', big.size, 0); ImageDraw.Draw(ink).text((739 * SS, 48.5 * SS), 'FREE', font=font('Bold', 41), fill=255, anchor='mm')
    f = lambda i: np.asarray(i.resize((W, H), Image.LANCZOS)).astype(float)[..., None] / 255
    return f(big), f(ink), np.array(colour, float)


def main():
    if sys.argv[1:2] == ['--cut']:
        return cut(*sys.argv[2:5])
    if sys.argv[1:2] == ['--title']:
        return smaller_title(*sys.argv[2:7])
    p = argparse.ArgumentParser(); a = p.add_argument
    a('out'); a('repo'); a('events', nargs='+'); a('--city'); a('--free', action='store_true'); a('--paid', action='store_true')
    a('--name', help='the title, when the card has said it differently from the start'); a('--top', type=int); a('--widest', type=int, help='the title gets smaller until it is no wider than this'); a('--scale', type=float); a('--left', type=int); a('--down', type=int); a('--ground', help='the clean card the ground is measured on')
    o = p.parse_args(); os.makedirs(o.out, exist_ok=True)
    for event in o.events:
        title, date, now = words(o.repo, event); title = o.name or title
        brand = os.path.basename(now).split('-')[0]
        if o.widest:
            BRANDS[brand]['widest'] = o.widest
        clean = o.ground or os.path.join(o.repo, 'home/assets/images/events/%s-2027-nyc-q1.png' % brand)
        city = o.city or re.sub(r'^\d{4}-|-q\d$', '', event)
        src = city if os.path.isfile(city) else os.path.join(HERE, city + '.png')
        text, boxes = type_layer(o.repo, brand, title, date, BRANDS[brand]['top'] if o.top is None else o.top)
        canvas, how = place(src, boxes, o.scale, o.left, o.down)
        ink = (canvas * INK)[..., None]
        out = ground(clean) * (1 - ink) + 255 * ink
        old = np.asarray(Image.open(now).convert('RGB').resize((W, H))) if os.path.exists(now) else None
        free = o.free or (not o.paid and old is not None and old[6, W - 4].min() > 240)
        if free:
            d, i, c = disc(BRANDS[brand]['free']); out = out * (1 - d) + 255 * d; out = out * (1 - i) + c * i
        out = out * (1 - text[..., None]) + 255 * text[..., None]
        f = os.path.join(o.out, os.path.splitext(os.path.basename(now))[0] + '.png')
        Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8)).save(f, optimize=True)
        print('%-34s %s | %s%s  %s  gaps %s' % (os.path.basename(f), title, date, ' | FREE' if free else '', how, gaps(canvas, boxes)))


if __name__ == '__main__':
    main()
