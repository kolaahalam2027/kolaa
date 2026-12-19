"""Vector Kolaa glyph (bull-calf head with horns) for the Android status bar and web-push badge.
Single colour, transparent background, eyes and nostrils cut out so it reads as Kolaa at 24dp."""
import cairocffi as cairo, math


def draw(ctx):
    # everything on a 100x100 grid
    ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
    # horns: tapered crescents
    for s in (-1, 1):
        cx = 50 + s * 22
        ctx.move_to(50 + s * 14, 38)
        ctx.curve_to(50 + s * 30, 36, 50 + s * 40, 26, 50 + s * 38, 6)        # outer edge up to tip
        ctx.curve_to(50 + s * 33, 20, 50 + s * 26, 27, 50 + s * 12, 30)        # inner edge back
        ctx.close_path()
        ctx.fill()
    # ears
    for s in (-1, 1):
        ctx.save(); ctx.translate(50 + s * 31, 48); ctx.rotate(s * -0.45); ctx.scale(12, 6.5)
        ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    # head + muzzle as one path, with holes (even-odd)
    ctx.save(); ctx.translate(50, 50); ctx.scale(25, 24); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()
    ctx.new_sub_path()
    ctx.save(); ctx.translate(50, 70); ctx.scale(19, 15); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()
    ctx.fill()
    # hair tuft
    for x, y, r in ((44, 27, 6), (51, 24, 6.5), (58, 27, 5.5)):
        ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill()
    # holes: eyes, nostrils, mouth (clear operator)
    ctx.set_operator(cairo.OPERATOR_CLEAR)
    for x in (40, 60):
        ctx.arc(x, 50, 5.6, 0, 2 * math.pi); ctx.fill()
    for x in (44, 56):
        ctx.save(); ctx.translate(x, 67); ctx.scale(2.6, 2); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    ctx.set_line_width(3); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.arc(50, 72, 7, math.radians(25), math.radians(155)); ctx.stroke()
    ctx.set_operator(cairo.OPERATOR_OVER)


def render(n, path, pad=0.04, rgb=(1, 1, 1)):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n)
    ctx = cairo.Context(surf)
    k = n * (1 - 2 * pad) / 100
    ctx.translate(n * pad, n * pad + n * .02); ctx.scale(k, k)
    ctx.set_source_rgb(*rgb)
    draw(ctx)
    surf.write_to_png(path)


if __name__ == '__main__':
    import sys
    render(int(sys.argv[1]), sys.argv[2])
