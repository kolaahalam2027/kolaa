"""Kolaa phone check: turns the screen recordings into a colour timeline of the strips at the top and the bottom
of the screen, so a flash or a blink there shows up as numbers (summary.txt, timeline_*.csv) and as pictures
(changes_*.jpg: every moment one of those strips changed; film_*.jpg: the whole screen twice a second).

usage: python .github/phone_frames.py out
"""
import csv, json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
STRIP = 240     # pixels examined at the top and at the bottom of the screen
BAND = 20       # band height inside the strips


def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                        '-show_entries', 'frame=best_effort_timestamp_time', '-of', 'json', path], capture_output=True, text=True)
    d = json.loads(r.stdout or '{}')
    st = (d.get('streams') or [{}])[0]
    times = [float(f.get('best_effort_timestamp_time', 'nan')) for f in d.get('frames', [])]
    return st.get('width'), st.get('height'), times


def colour(a):
    """Typical colour of a band, ignoring icons and the gesture line (median over a sample of its pixels)."""
    px = a[:, ::3].reshape(-1, 3)
    return tuple(int(v) for v in np.median(px, axis=0))


def hexc(c):
    return '#%02X%02X%02X' % c


def dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** .5


def analyse(name):
    path = os.path.join(OUT, name + '.mp4')
    if not os.path.exists(path):
        return f'{name}: no recording\n'
    W, H, times = probe(path)
    if not W or not times:
        return f'{name}: unreadable recording\n'
    vf = f'split[a][b];[a]crop={W}:{STRIP}:0:0[t];[b]crop={W}:{STRIP}:0:{H - STRIP}[u];[t][u]vstack'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-filter_complex', vf, '-fps_mode', 'passthrough',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    size = W * STRIP * 2 * 3
    nb = STRIP // BAND
    names = [f'top{i * BAND:03d}' for i in range(nb)] + [f'bot{(i + 1) * BAND:03d}' for i in range(nb)]
    rows, keep, prev, i = [], [], None, 0
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        f = np.frombuffer(buf, np.uint8).reshape(STRIP * 2, W, 3)
        top, bot = f[:STRIP], f[STRIP:]
        cols = [colour(top[k * BAND:(k + 1) * BAND]) for k in range(nb)]
        cols += [colour(bot[STRIP - (k + 1) * BAND:STRIP - k * BAND]) for k in range(nb)]
        t = times[i] if i < len(times) else (rows[-1][0] + 1 / 60 if rows else 0)
        rows.append((t, cols))
        if prev is None or any(dist(a, b) > 12 for a, b in zip(cols, prev)):
            keep.append((t, np.vstack([top, np.full((12, W, 3), 255, np.uint8), bot])))
        prev = cols
        i += 1
    p.wait()
    if not rows:
        return f'{name}: no frames\n'

    with open(os.path.join(OUT, f'timeline_{name}.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['time_s'] + names)
        for t, cols in rows:
            w.writerow([f'{t:.3f}'] + [hexc(c) for c in cols])

    # run-length timeline for the bands that matter most
    lines = [f'{name}: {len(rows)} frames over {rows[-1][0] - rows[0][0]:.1f} s ({W}x{H})']
    for k in [0, 2, 4, 6, nb - 1, nb, nb + 2, nb + 4, 2 * nb - 1]:
        runs = []
        for t, cols in rows:
            c = cols[k]
            if runs and dist(c, runs[-1][1]) <= 12:
                runs[-1][2] = t
            else:
                runs.append([t, c, t])
        # a blink: a short run (< 0.3 s) between two runs of about the same colour
        blinks = sum(1 for a, b, c in zip(runs, runs[1:], runs[2:]) if b[2] - b[0] < .3 and dist(a[1], c[1]) <= 12 and dist(a[1], b[1]) > 12)
        late = [r for r in runs if r[0] > rows[0][0] + 6]
        shown = ' '.join(f'{r[0]:.2f}s {hexc(r[1])}' for r in runs[:40]) + (' …' if len(runs) > 40 else '')
        lines.append(f'  {names[k]}: {len(runs)} colour runs, {blinks} blinks, {len(late)} runs after 6 s | {shown}')
    summary = '\n'.join(lines) + '\n'

    # pictures: strips at every change (max 64), whole screen twice a second for the first 24 s
    sel = keep if len(keep) <= 64 else [keep[int(j * (len(keep) - 1) / 63)] for j in range(64)]
    tw = 540
    tiles = []
    for t, img in sel:
        im = Image.fromarray(img).resize((tw, int(img.shape[0] * tw / W)))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 92, 20], fill=(255, 255, 255))
        d.text((4, 4), f'{t:6.2f} s', fill=(200, 0, 0))
        tiles.append(im)
    if tiles:
        cols_n = 4
        th = tiles[0].height
        sheet = Image.new('RGB', (cols_n * (tw + 8), ((len(tiles) + cols_n - 1) // cols_n) * (th + 8)), (255, 255, 255))
        for j, im in enumerate(tiles):
            sheet.paste(im, ((j % cols_n) * (tw + 8), (j // cols_n) * (th + 8)))
        sheet.save(os.path.join(OUT, f'changes_{name}.jpg'), quality=82)
    fdir = os.path.join(OUT, f'.film_{name}')
    os.makedirs(fdir, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-t', '24', '-vf', 'fps=2,scale=216:-2', os.path.join(fdir, '%03d.png')])
    films = sorted(os.listdir(fdir))
    if films:
        ims = [Image.open(os.path.join(fdir, f)).convert('RGB') for f in films]
        w0, h0 = ims[0].size
        cols_n = 8
        sheet = Image.new('RGB', (cols_n * (w0 + 6), ((len(ims) + cols_n - 1) // cols_n) * (h0 + 22)), (255, 255, 255))
        d = ImageDraw.Draw(sheet)
        for j, im in enumerate(ims):
            x, y = (j % cols_n) * (w0 + 6), (j // cols_n) * (h0 + 22)
            sheet.paste(im, (x, y + 18))
            d.text((x + 2, y + 3), f'{j / 2:.1f} s', fill=(0, 0, 0))
        sheet.save(os.path.join(OUT, f'film_{name}.jpg'), quality=80)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-vf', 'scale=360:-2', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '30', '-an', os.path.join(OUT, f'small_{name}.mp4')])
    return summary


report = ''
for n in ['old', 'new', 'old_kb', 'new_kb', 'old_resume', 'new_resume']:
    try:
        report += analyse(n) + '\n'
    except Exception as e:      # keep going: the other recordings are still useful
        report += f'{n}: analysis failed: {e}\n\n'
open(os.path.join(OUT, 'summary.txt'), 'w').write(report)
print(report)
