"""Bundle the site into one HTML file with no network dependencies."""

import base64
import json
from pathlib import Path
import re
import sys

base = Path(__file__).resolve().parent / "web"
out = Path(sys.argv[1]) if len(sys.argv) > 1 else base.parent / "Madar-Offline.html"
mime = {".svg": "image/svg+xml", ".woff2": "font/woff2", ".webp": "image/webp"}


def text(name):
    return (base / name).read_text(encoding="utf-8")


def inline(path):
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime[path.suffix]};base64,{data}"


assets = {
    x.relative_to(base).as_posix(): inline(x)
    for x in (base / "assets").rglob("*")
    if x.suffix in mime
}
html = text("index.html")
scripts = []
for item in re.findall(r'<script src="([^"]+)" defer></script>', html):
    src = text(item)
    src = src.replace(
        'src="assets/flags/${c.code.toLowerCase()}.svg"',
        'src="${media["assets/flags/"+c.code.toLowerCase()+".svg"]}"',
    )
    src = src.replace('src="assets/${k}.svg"', 'src="${media["assets/"+k+".svg"]}"')
    src = src.replace("</script", r"<\/script")
    src = re.sub(r"//# sourceMappingURL=.*", "", src)
    scripts.append("<script>\n" + src + "\n</script>")
    html = html.replace(f'<script src="{item}" defer></script>', "")
for item in re.findall(r'<link rel="stylesheet" href="([^"]+)">', html):
    html = html.replace(
        f'<link rel="stylesheet" href="{item}">',
        "<style>\n" + text(item) + "\n</style>",
    )
for key in list(assets):
    if key in html:
        html = html.replace(key, assets.pop(key))
credits = "\n".join(
    f.read_text(encoding="utf-8") for f in (base / "assets").glob("*LICENSE.txt")
)
scripts.insert(0, "<script>const media=" + json.dumps(assets) + "</script>")
html = html.replace(
    "</body>",
    "\n".join(scripts) + "\n<!-- " + credits.replace("--", "- -") + " -->\n</body>",
)
out.write_text(html, encoding="utf-8")
print(out, out.stat().st_size)
