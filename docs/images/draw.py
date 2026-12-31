"""Draws the animation in the README: `python3 -I docs/images/draw.py`.

It is an SVG file that moves with CSS, drawn once for each of GitHub's themes. A reader who has turned motion off sees
the last picture, standing still.
"""

from html import escape
from pathlib import Path

HERE = Path(__file__).parent
SANS = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SECONDS = 15
WIDTH, HEIGHT = 840, 352
# GitHub's own colours, so that the picture sits on the page.
THEMES = {
    "light": {"ink": "#1f2328", "quiet": "#59636e", "line": "#d1d9e0", "card": "#f6f8fa", "bad": "#cf222e",
              "good": "#1a7f37", "bad_fill": "#ffebe9", "good_fill": "#dafbe1"},
    "dark": {"ink": "#f0f6fc", "quiet": "#9198a1", "line": "#3d444d", "card": "#151b23", "bad": "#f85149",
             "good": "#3fb950", "bad_fill": "#3c1618", "good_fill": "#12331c"},
}

RENAMED, REFUSED, FIXED = 3.0, 8.0, 11.2
# The files before and after, one row each. None is a file the command deletes.
FILES = [
    ("src/repo_template/app/", "src/order_desk/app/"),
    ("src/repo_template/adapters/", "src/order_desk/adapters/"),
    ("src/repo_template/core/", "src/order_desk/core/"),
    ("tests/", "tests/"),
    ("scripts/check", "scripts/check"),
    ("web/src/", None),
    ("package.json", None),
]


def picture(theme: str) -> str:
    colour = THEMES[theme]
    styles: list[str] = []
    shapes: list[str] = []

    def shown(start: float, end: float | None = None) -> str:
        """A class that is visible from start to end, or to the end of the round."""
        name = f"m{len(styles)}"
        stop = SECONDS - 0.5 if end is None else end
        frames = [(0, 0), (start, 0), (start + 0.4, 1), (stop, 1), (stop + 0.4, 0), (SECONDS, 0)]
        steps = "".join(f"{100 * at / SECONDS:.2f}%{{opacity:{value}}}" for at, value in frames)
        still = 1 if end is None else 0
        styles.append(f"@keyframes {name}{{{steps}}}.{name}{{opacity:{still};animation:{name} {SECONDS}s linear infinite}}")
        return name

    def text(x: float, y: float, words: str, fill: str = "ink", weight: int = 400, font: str = MONO, size: float = 14) -> str:
        return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
                f'fill="{colour[fill]}" xml:space="preserve">{escape(words)}</text>')

    def box(x: float, y: float, w: float, h: float, fill: str, stroke: str = "none", r: float = 8) -> str:
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{colour[fill]}" '
                f'stroke="{colour.get(stroke, stroke)}"/>')

    def group(css_class: str, *inside: str) -> None:
        shapes.append(f'<g class="{css_class}">{"".join(inside)}</g>')

    group(shown(0.8), text(24, 30, "$ python3 scripts/init.py order-desk --stack python", weight=600))

    shapes.append(box(20, 48, 330, 236, "card", "line"))
    for row, (before, after) in enumerate(FILES):
        y = 78 + 30 * row
        if before == after:
            shapes.append(text(40, y, before))
            continue
        group(shown(0.1, RENAMED), text(40, y, before))
        if after:
            group(shown(RENAMED + 0.3), box(30, y - 19, 310, 27, "good_fill", r=4), text(40, y, after))
        else:
            group(shown(RENAMED + 0.3, RENAMED + 1.6), box(30, y - 19, 310, 27, "bad_fill", r=4), text(40, y, before, "bad"))

    shapes.append(box(370, 48, 450, 236, "card", "line"))
    group(shown(5.2), text(390, 78, "src/order_desk/core/pricing.py", "quiet", 600, SANS, 13))
    group(shown(5.6, FIXED), text(390, 114, "import httpx"), text(390, 154, "def price(order: Order) -> Decimal:"),
          text(390, 180, "    rate = Decimal(httpx.get(RATE_URL).text)"), text(390, 206, "    return order.total * rate"))
    group(shown(REFUSED, FIXED), box(380, 95, 430, 27, "bad_fill", r=4), text(390, 114, "import httpx"))
    group(shown(FIXED + 0.3), box(380, 135, 430, 27, "good_fill", r=4),
          text(390, 154, "def price(order: Order, rate: Decimal) -> Decimal:", size=13.5), text(390, 180, "    return order.total * rate"))

    group(shown(6.8), text(24, 314, "$ git commit", weight=600))
    group(shown(REFUSED, FIXED), text(24, 340, "\u2717 order_desk.core is not allowed to import httpx", "bad", 600))
    group(shown(FIXED + 0.8), text(24, 340, "\u2713 Committed", "good", 600))

    still = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    title = "A setup command renames the template and removes one language. A commit that calls an API from core is refused."
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img"><title>{title}</title>'
            f"<style>{''.join(styles)}{still}</style>\n" + "\n".join(shapes) + "\n</svg>\n")


if __name__ == "__main__":
    for theme in THEMES:
        (HERE / f"start-{theme}.svg").write_text(picture(theme), encoding="utf-8")
