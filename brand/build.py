"""Draws the logo, the cover and the board from the pointer and the fonts of this folder.   python3 brand/build.py

It needs fontTools, Pillow with Raqm and Chromium. Only who changes the brand runs it: its results are in the repository."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import ImageFont

HERE = Path(__file__).parent
COLOURS = {name: f"#{value}" for name, value in re.findall(r"const (\w+): u32 = 0x(\w{6})", (HERE.parent / "ui/theme.blood").read_text())}  # the same ones that the program draws with
APRICOT, ROSE, LILAC, NIGHT, GRAPHITE, WHITE, MINT, AMBER = (COLOURS[name] for name in "APRICOT ROSE LILAC NIGHT GRAPHITE WHITE MINT AMBER".split())
PAPER = "#f7f3ee"  # only on pages: the program has no light ground
NAME, LINE = "Sayhop", "Say it, and it hops to it."
TRACKING = -.02  # of the size of the letter
POINTER = re.search(r"(<defs>.*)</svg>", (HERE / "pointer.svg").read_text(), re.S)[1]
SHAPE = re.search(r'<path d="([^"]+)"', POINTER)[1]


# --- letters of the screens
def cut(source, file, name, tracking=0, **axes):
    """One weight in a file of its own: the screens cannot ask a font for a weight. The licence of Mona Sans reserves the name "Mona", so a changed copy needs another name."""
    font = instantiateVariableFont(TTFont(HERE / f"fonts/{source}.ttf"), axes); names = font["name"]
    closer = round(tracking * font["head"].unitsPerEm)
    font["hmtx"].metrics = {glyph: (max(0, wide + closer) if wide else 0, left) for glyph, (wide, left) in font["hmtx"].metrics.items()}
    for i in (16, 17, 21, 22, 25): names.removeNames(nameID=i)
    for i, text in {1: name, 2: "Regular", 3: f"{file}-{axes['wght']}", 4: name, 6: file}.items(): names.removeNames(nameID=i); names.setName(text, i, 3, 1, 0x409)
    font.save(HERE / f"fonts/{file}.ttf")


# --- logo
def outline(text, size):
    """The path of `text` in Funnel Display Bold with its kerning, its width and the height of its capitals. The baseline is y = 0."""
    file = HERE / "fonts/FunnelDisplay.ttf"
    font = instantiateVariableFont(TTFont(file), dict(wght=700)); glyphs, names, k = font.getGlyphSet(), font.getBestCmap(), size / font["head"].unitsPerEm
    ruler = ImageFont.truetype(str(file), 1000, layout_engine=ImageFont.Layout.RAQM); ruler.set_variation_by_axes([700])
    pen = SVGPathPen(glyphs, lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for i, letter in enumerate(text):
        before = ruler.getlength(text[:i + 1]) - ruler.getlength(letter); x = before / 1000 * size + i * TRACKING * size
        glyphs[names[ord(letter)]].draw(TransformPen(pen, (k, 0, 0, -k, x, 0)))
    return pen.getCommands(), (ruler.getlength(text) / 1000 + (len(text) - 1) * TRACKING) * size, font["OS/2"].sCapHeight * k


def logo(ink, size=100, margin=8):
    """The pointer is a little taller than the capitals and shares their middle."""
    path, width, capital = outline(NAME, size); k = capital * 1.13 / 17.4; tall = 17.4 * k; top = 3.3 * k; y = margin + tall / 2 + capital / 2; x = margin + tall + size * .2
    w, h = x + width + margin, y + size * .22 + margin
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.1f} {h:.1f}" role="img" aria-label="{NAME}"><g transform="translate({margin - top:.2f} {margin - top:.2f}) scale({k:.3f})">{POINTER}</g><path transform="translate({x:.1f} {y:.2f})" d="{path}" fill="{ink}"/></svg>\n'


# --- board
def contrast(a, b):
    def light(h): return sum(w * (v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]))
    hi, lo = sorted((light(a), light(b)), reverse=True); return (hi + .05) / (lo + .05)


def arrow(size, ink=None, style=""):
    inside = POINTER if not ink else f'<path d="{SHAPE}" fill="{ink}" stroke="{ink}" stroke-width="3.4" stroke-linejoin="round"/>'
    return f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" style="flex:none;{style}">{inside}</svg>'


def pill(text, ink=WHITE, halo=0, move=0):
    glow = f'<b style="width:{halo}px;height:{halo}px"></b>' if halo else ""
    return f'<div class="pill"><span class="mark">{glow}{arrow(27, style=f"position:relative;left:{move}px")}</span><span style="color:{ink}">{text}</span><i></i></div>'


def swatch(name, colour, use, ink, border=""): return f'<div class="swatch" style="background:{colour};color:{ink};{border}"><strong>{name}</strong><span>{colour.upper()}<br>{use}</span></div>'


STYLE = f"""@font-face{{font-family:Display;src:url({HERE.resolve().as_uri()}/fonts/FunnelDisplay.ttf);font-weight:300 800}}@font-face{{font-family:Sans;src:url({HERE.resolve().as_uri()}/fonts/MonaSans.ttf);font-weight:200 900}}
*{{box-sizing:border-box;margin:0}}body{{background:{PAPER};color:#22222a;font:400 21px/1.45 Sans}}h2,h3,.display{{font-family:Display;letter-spacing:-.02em}}h2{{font-size:26px;font-weight:600;margin-bottom:24px}}h3{{font-size:32px;font-weight:600;line-height:1.2}}
.board{{width:1800px;padding:36px;display:grid;grid-template-columns:repeat(12,1fr);gap:22px}}.box{{border-radius:36px;padding:38px 42px;background:#fff;position:relative;overflow:hidden}}.night{{background:{NIGHT};color:{WHITE}}}.soft{{color:#6a6a75}}.night .soft{{color:#b9b9c4}}.row{{display:flex;align-items:center}}
.pill{{display:inline-flex;align-items:center;gap:13px;background:{NIGHT};border-radius:99px;padding:9px 11px 9px 13px;font-weight:550;box-shadow:0 8px 24px #0003;white-space:nowrap}}.pill i{{width:33px;height:33px;border-radius:50%;background:{GRAPHITE};position:relative}}.pill i:after{{content:"";position:absolute;inset:11px;border-radius:3px;background:{WHITE}}}.mark{{width:36px;height:36px;display:grid;place-items:center;position:relative}}.mark b{{position:absolute;border-radius:50%;background:{ROSE}66}}
.tab{{width:68px;height:41px;background:{NIGHT};border-radius:0 0 20px 20px;display:grid;place-items:center}}.swatch{{border-radius:24px;padding:20px 22px;height:178px;flex:1;display:flex;flex-direction:column;justify-content:space-between;font-size:17px;line-height:1.35}}.swatch strong{{font:600 22px Display}}
.dawn{{position:absolute;right:-60px;bottom:-330px;width:900px;height:700px;border-radius:50%;background:radial-gradient(closest-side,{ROSE}55,{LILAC}22 55%,transparent)}}"""


def cover(w, h, logo_h, line, zoom):
    return f'<div class="night" style="position:relative;overflow:hidden;width:{w}px;height:{h}px;padding:0 {w // 18}px;display:flex;align-items:center;justify-content:space-between"><div class="dawn"></div><div style="position:relative">{logo(WHITE).replace("<svg ", f"<svg height={logo_h} ")}<div class="soft" style="font-size:{line}px;margin:{line // 3}px 0 0 {line // 3}px">{LINE}</div></div><div style="position:relative;zoom:{zoom}">{pill("Te escucho", halo=34)}</div></div>'


def board():
    line = "border:1px solid #e8e4de;"; sunset = f"linear-gradient(110deg,{APRICOT},{ROSE} 50%,{LILAC})"
    icons = "".join(f'<div style="width:{s}px;height:{s}px;border-radius:{s * .235}px;background:{NIGHT};display:grid;place-items:center">{arrow(s * .73)}</div>' for s in (190, 96, 56, 32))
    grounds = "".join(f'<div style="flex:1;height:120px;border-radius:24px;display:grid;place-items:center;background:{ground}">{arrow(70, ink)}</div>' for ground, ink in ((PAPER, None), (NIGHT, WHITE), (f"#fff;{line}", NIGHT), (sunset, NIGHT)))
    colours = "".join((swatch("Night", NIGHT, "Piece and icon", WHITE), swatch("Graphite", GRAPHITE, "Buttons", WHITE), swatch("White", WHITE, "Text on night", NIGHT, line), swatch("Paper", PAPER, "Light grounds", NIGHT), swatch("Mint", MINT, "It is done", NIGHT), swatch("Amber", AMBER, "It asks", NIGHT)))
    states = (("At rest", f'<div class="tab">{arrow(25)}</div>', "Hangs from the top"), ("Listens", pill("Te escucho", halo=34), "The halo grows with your voice"), ("Works", pill("Abriendo la calculadora", move=3), "The pointer moves in a circle"), ("Done", pill("Listo", MINT), "Mint, then it goes back up"), ("Asks", pill("¿Toco «Pagar»? Di «sí»", AMBER), "Amber, until you answer"))
    piece = "".join(f'<div><div style="height:72px;display:flex;align-items:{"flex-start" if name == "At rest" else "center"}">{drawing}</div><div class="display" style="font-weight:600;font-size:24px;margin-top:14px">{name}</div><div class="soft" style="font-size:18px">{what}</div></div>' for name, drawing, what in states)
    never = "".join(f'<div style="flex:1;text-align:center" class="soft"><div style="height:104px;border-radius:22px;background:{NIGHT};display:grid;place-items:center;margin-bottom:10px">{drawing}</div>{what}</div>' for drawing, what in ((arrow(62, style="transform:rotate(130deg)"), "turn it"), (arrow(62, "#4fd1c5"), "recolour it"), (arrow(62, style="transform:scaleX(1.7)"), "stretch it")))
    sample = "".join(f'<span class="soft">{role}</span><span class="{face}" style="font-size:{size}px;font-weight:{weight};line-height:1.2">{text}</span>' for role, face, size, weight, text in (("Title 40", "display", 40, 700, "Your voice moves the mouse"), ("Subtitle 24", "display", 24, 600, "It works in any program"), ("Text 18", "", 18, 400, "Talk as you always do. Sayhop opens, finds and types for you: áéíóú ñ ¿? ¡! 0123456789")))
    return f"""<div class="board"><div style="grid-column:span 12;border-radius:36px;overflow:hidden">{cover(1728, 430, 190, 32, 1.45)}</div>
<div class="box" style="grid-column:span 7"><h2>Letter</h2><div class="row" style="gap:46px;align-items:flex-start"><div class="display" style="font-size:190px;font-weight:700;line-height:.85">Aa</div><div><div class="display" style="font-size:46px;font-weight:700;line-height:1.1">Funnel Display</div><div class="soft">Name and titles. Bold, spacing −2 %.</div><div style="font-size:34px;font-weight:550;margin-top:20px;line-height:1.2">Mona Sans</div><div class="soft">Everything else. Weight 550 on the piece, 400 to read.</div></div></div><div style="border-top:1px solid #e8e4de;margin-top:30px;padding-top:24px;display:grid;grid-template-columns:130px 1fr;gap:12px 20px;align-items:baseline">{sample}</div></div>
<div class="box" style="grid-column:span 5"><h2>Pointer</h2><div class="row" style="gap:26px;align-items:flex-end">{icons}</div><div class="row" style="gap:16px;margin-top:30px">{grounds}</div><div class="soft" style="margin-top:22px">It always points up and to the left, as a real pointer does. Leave half a pointer free around it.</div></div>
<div class="box" style="grid-column:span 12"><h2>Colour</h2><div class="row" style="gap:14px"><div class="swatch" style="flex:2.3;background:{sunset};color:{NIGHT}"><strong>Sunset</strong><span>{APRICOT.upper()} → {ROSE.upper()} → {LILAC.upper()}<br>The pointer, its glow and the covers</span></div>{colours}</div><div class="soft" style="margin-top:20px">Contrast on night: white {contrast(WHITE, NIGHT):.0f} to 1, mint {contrast(MINT, NIGHT):.0f} to 1, amber {contrast(AMBER, NIGHT):.0f} to 1. Text needs at least 4.5 to 1.</div></div>
<div class="box" style="grid-column:span 12;background:linear-gradient(120deg,#d9e4ec,#e9dfe9)"><h2>The piece on the desktop</h2><div style="display:grid;grid-template-columns:.62fr 1fr 1.35fr .8fr 1.35fr;gap:18px">{piece}</div></div>
<div class="box night" style="grid-column:span 7"><h2>Movement and voice</h2><div style="display:grid;grid-template-columns:1fr 1fr;gap:40px"><div><h3>Soft drop, no bounce</h3><div class="soft">It comes down when you talk and goes back up at the end.</div></div><div><h3>Few words</h3><div class="soft">«Listo», «Me detuve», «Abrí Firefox». It says what it did, and no more.</div></div></div></div>
<div class="box" style="grid-column:span 5"><h2>Never</h2><div class="row" style="gap:16px">{never}</div></div></div>"""


def picture(html, name, w, h, scale=1):
    browser = shutil.which("chromium") or shutil.which("google-chrome")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        page = Path(d, "page.html"); page.write_text(f"<!doctype html><meta charset=utf8><style>{STYLE}</style>{html}")
        subprocess.run([browser, "--headless=new", f"--user-data-dir={d}/profile", "--hide-scrollbars", f"--force-device-scale-factor={scale}", f"--window-size={w},{h}", f"--screenshot={HERE / name}", page.as_uri()], check=True, capture_output=True, timeout=60)


if __name__ == "__main__":
    cut("MonaSans", "SayhopSans", "Sayhop Sans", wght=550, wdth=100); cut("FunnelDisplay", "SayhopTitle", "Sayhop Title", TRACKING, wght=700)
    (HERE / "logo.svg").write_text(logo(NIGHT)); (HERE / "logo-on-dark.svg").write_text(logo(WHITE))
    picture(cover(1280, 640, 158, 32, 1.25), "cover.png", 1280, 640); picture(board(), "board.png", 1800, 2084)
