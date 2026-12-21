"""Builds every Kolaa app image: launcher icons, PWA icons, Android adaptive + notification icons, web-push badge,
and per-event Kolaa pose pictures used as the notification thumbnail."""
import os, json, base64, io, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glyph
import fix_horn
fix_horn.run()          # full right horn (no-op once fixed)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
os.makedirs(OUT, exist_ok=True)
K = Image.open(os.path.join(HERE, 'kolaa_notail.png')).convert('RGBA')  # 283x345 cut-out
NAVY = (27, 43, 66)


def bg_cream(n):
    y, x = np.mgrid[0:n, 0:n] / n
    d = np.sqrt((x - .5) ** 2 + (y - .42) ** 2)
    c0, c1 = np.array([253, 250, 238]), np.array([233, 222, 190])
    t = np.clip(d / 0.75, 0, 1)[..., None]
    return Image.fromarray((c0 * (1 - t) + c1 * t).astype(np.uint8), 'RGB').convert('RGBA')


BUST_H = 254   # horns (full right tip) down to the top of the bandana

def bust(width):
    b = K.crop((0, 0, K.width, BUST_H))
    f = width / b.width
    b = b.resize((round(b.width * f), round(b.height * f)), Image.LANCZOS)
    # soft fade at the bottom so the bust doesn't end in a hard cut line
    a = np.array(b.getchannel('A')).astype(float); h = a.shape[0]; k = max(1, int(h * .16))
    a[h - k:, :] *= np.linspace(1, 0, k)[:, None]
    b.putalpha(Image.fromarray(a.clip(0, 255).astype(np.uint8), 'L'))
    if f > 1.2:
        b = b.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    return b


def place(im, b, x, y, n):
    sh = Image.new('RGBA', b.size, NAVY + (0,))
    sh.putalpha(b.getchannel('A').point(lambda v: int(v * .22)))
    sh = sh.filter(ImageFilter.GaussianBlur(max(1, n * .012)))
    im.alpha_composite(sh, (x, y + max(1, round(n * .012))))
    im.alpha_composite(b, (x, y))


def fit_in_circle(n, radius, cy=.5):
    """Largest bust whose every visible pixel (both horn tips included) sits inside a circle of `radius`·n."""
    lo, hi = .2, 1.0
    for _ in range(18):
        mid = (lo + hi) / 2
        bb = bust(round(mid * n)); al = np.array(bb.getchannel('A')) > 40
        ys, xs = np.nonzero(al)
        x0 = (n - bb.width) / 2; y0 = cy * n - bb.height / 2
        d = np.sqrt((xs + x0 - n / 2) ** 2 + (ys + y0 - cy * n) ** 2).max()
        if d <= radius * n: lo = mid
        else: hi = mid
    bb = bust(round(lo * n))
    return bb, round((n - bb.width) / 2), round(cy * n - bb.height / 2)


def icon(n, radius=.46):
    """Square / rounded / round launcher icons: whole head with both horns, never clipped by the phone's mask."""
    im = bg_cream(n)
    bb, x, y = fit_in_circle(n, radius, .52)
    place(im, bb, x, y, n)
    return im


def maskable(n):            # PWA maskable: safe zone = circle of radius 40%
    im = bg_cream(n)
    bb, x, y = fit_in_circle(n, .38, .52)
    place(im, bb, x, y, n)
    return im


def fg(n):                  # Android adaptive foreground: visible circle ≈ 33% of the 108dp canvas
    im = Image.new('RGBA', (n, n), (0, 0, 0, 0))
    bb, x, y = fit_in_circle(n, .30, .51)
    place(im, bb, x, y, n)
    return im


def pose_card(img, n=256):
    """A Kolaa pose on a soft cream rounded square (notification thumbnail)."""
    im = bg_cream(n)
    p = img.convert('RGBA')
    f = min(n * .84 / p.width, n * .86 / p.height)
    p = p.resize((round(p.width * f), round(p.height * f)), Image.LANCZOS)
    place(im, p, (n - p.width) // 2, n - p.height - round(n * .04), n)
    m = Image.new('L', (n, n), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, n - 1, n - 1), radius=round(n * .22), fill=255)
    out = Image.new('RGBA', (n, n), (0, 0, 0, 0)); out.paste(im, (0, 0), m)
    return out


if __name__ == '__main__':
    os.makedirs(f'{OUT}/web/icons', exist_ok=True)
    os.makedirs(f'{OUT}/web/kolaa', exist_ok=True)
    icon(1024).save(f'{OUT}/icon-1024.png')
    for s in (512, 192, 180, 167, 152, 120, 96, 64, 32):
        icon(s).save(f'{OUT}/web/icons/icon-{s}.png')
    maskable(512).save(f'{OUT}/web/icons/maskable-512.png')
    maskable(192).save(f'{OUT}/web/icons/maskable-192.png')
    glyph.render(96, f'{OUT}/web/icons/badge-96.png', .04)
    glyph.render(256, f'{OUT}/web/icons/glyph-256.png', .04)
    # Android resources
    dens = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
    for d, f in dens.items():
        os.makedirs(f'{OUT}/android/mipmap-{d}', exist_ok=True)
        os.makedirs(f'{OUT}/android/drawable-{d}', exist_ok=True)
        n = round(48 * f)
        icon(n).save(f'{OUT}/android/mipmap-{d}/ic_launcher.png')
        r = icon(n); m = Image.new('L', (n, n), 0); ImageDraw.Draw(m).ellipse((0, 0, n - 1, n - 1), fill=255)
        rr = Image.new('RGBA', (n, n), (0, 0, 0, 0)); rr.paste(r, (0, 0), m); rr.save(f'{OUT}/android/mipmap-{d}/ic_launcher_round.png')
        fg(round(108 * f)).save(f'{OUT}/android/mipmap-{d}/ic_launcher_foreground.png')
        glyph.render(round(24 * f), f'{OUT}/android/drawable-{d}/ic_stat_kolaa.png', .02)
    # splash (Android 12+ uses the launcher icon; this is the in-app/legacy splash)
    # Poses for notifications
    poses = json.load(open(os.path.join(HERE, 'poses.json')))
    for name, uri in poses.items():
        img = Image.open(io.BytesIO(base64.b64decode(uri.split(',', 1)[1])))
        pose_card(img).save(f'{OUT}/web/kolaa/{name}.png')
    from PIL import Image as _I
    _I.open(os.path.join(HERE, 'kolaa_full.png')).save(f'{OUT}/web/kolaa/hero.png')
    print('art built')
