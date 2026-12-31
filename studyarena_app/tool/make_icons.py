"""Draws every app icon and launch picture from the StudyArena fan.

    python3 tool/make_icons.py          (needs Pillow)

If the logo changes, change FEATHER / ANGLES / COLOURS here and in
lib/widgets/brand.dart, then run this again.
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

APP = Path(__file__).resolve().parent.parent
RES = APP / 'android/app/src/main/res'
IOS = APP / 'ios/Runner/Assets.xcassets'
NAVY, WHITE, UNLIT = (16, 29, 77), (255, 255, 255), (43, 58, 114)
ANGLES = (-172, -149, -125, -101.5, -78.5, -55, -31, -8)
COLOURS = ('#1769e8', '#1f86ee', '#22a3e0', '#2bbcc0', '#55c98f', '#8ed468', '#b5da52', '#d2dd47')
FEATHER = [((126, 150), (146, 137), (172, 132), (188, 150)), ((188, 150), (172, 168), (146, 163), (126, 150))]
CX, CY, WIDTH, HEIGHT = 100, 110, 184, 116  # the fan's box, as in web/templatetags/brand.py


def _feather(angle):
    a, pts = math.radians(angle), []
    for p0, p1, p2, p3 in FEATHER:
        for i in range(41):
            t = i / 40
            x, y = (sum(c * p[k] for c, p in zip(((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3),
                                                 (p0, p1, p2, p3))) for k in (0, 1))
            x, y = x - 100, y - 150
            pts.append((100 + x * math.cos(a) - y * math.sin(a), 150 + x * math.sin(a) + y * math.cos(a)))
    return pts


def _dome():
    # The arc of radius 22 from (78,156) to (122,156), closed flat.
    return [(100 + 22 * math.cos(math.radians(d)), 156 + 22 * math.sin(math.radians(d))) for d in range(180, 361, 4)]


def draw(size, fan, background=None, colours=COLOURS, head=WHITE, corner=0, box=None):
    """A picture `size` px square (or (w, h)) with the fan `fan` px wide in the middle."""
    w, h = size if isinstance(size, tuple) else (size, size)
    s = max(4, min(8, 4096 // max(w, h)))
    im = Image.new('RGBA', (w * s, h * s), (*(background or NAVY), 0))
    d = ImageDraw.Draw(im)
    if background:
        d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), corner * s, fill=background)
    k = fan * s / WIDTH
    place = lambda pts: [(w * s / 2 + (x - CX) * k, h * s / 2 + (y - CY) * k) for x, y in pts]
    for angle, colour in zip(ANGLES, colours):
        d.polygon(place(_feather(angle)), fill=colour)
    d.polygon(place(_dome()), fill=head)
    return im.resize((w, h), Image.LANCZOS)


def save(im, path, opaque=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    (im.convert('RGB') if opaque else im).save(path, optimize=True)


def ios():
    # iOS rounds the corners itself and refuses see-through icons.
    folder = IOS / 'AppIcon.appiconset'
    for item in json.loads((folder / 'Contents.json').read_text())['images']:
        px = round(float(item['size'].split('x')[0]) * int(item['scale'][0]))
        save(draw(px, px * .86, NAVY), folder / item['filename'], opaque=True)
    for scale, name in ((1, ''), (2, '@2x'), (3, '@3x')):
        save(draw((160 * scale, 101 * scale), 160 * scale, colours=(UNLIT,) * 8),
             IOS / f'LaunchImage.imageset/LaunchImage{name}.png')


def android():
    for name, k in (('mdpi', 1), ('hdpi', 1.5), ('xhdpi', 2), ('xxhdpi', 3), ('xxxhdpi', 4)):
        px = lambda dp: round(dp * k)
        save(draw(px(48), px(41), NAVY, corner=px(10)), RES / f'mipmap-{name}/ic_launcher.png')
        # Adaptive icon: 108dp, of which the phone shows a circle or square about 72dp wide.
        save(draw(px(108), 65 * k), RES / f'mipmap-{name}/ic_launcher_foreground.png')
        save(draw(px(108), 65 * k, colours=(WHITE,) * 8), RES / f'mipmap-{name}/ic_launcher_monochrome.png')
        # Start-up picture: unlit, so the app can light the feathers in the same place.
        save(draw((px(160), px(101)), 160 * k, colours=(UNLIT,) * 8), RES / f'drawable-{name}/launch_fan.png')
        save(draw(px(288), 160 * k, colours=(UNLIT,) * 8), RES / f'drawable-{name}/splash_fan.png')


def web():
    for px in (192, 512):
        save(draw(px, px * .8, NAVY, corner=round(px * .2)), APP / f'web/icons/Icon-{px}.png')
        save(draw(px, px * .62, NAVY), APP / f'web/icons/Icon-maskable-{px}.png', opaque=True)
    save(draw(32, 28, NAVY, corner=6), APP / 'web/favicon.png')


if __name__ == '__main__':
    ios(), android(), web()
    print('Icons and launch pictures drawn.')
