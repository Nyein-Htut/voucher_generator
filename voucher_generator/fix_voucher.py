from pathlib import Path
from urllib.request import urlopen

app_file = Path("app.py")
app = app_file.read_text(encoding="utf-8")

# "features" needs an extra system library (libraqm/fribidi) that many servers lack
bits = [
    ', features=["lnum"] if f is font[0] else None',
    ',\n                  features=["lnum"] if f is font[0] else None',
]
for bit in bits:
    app = app.replace(bit, "")
if 'features=["lnum"]' in app:
    raise SystemExit("Nothing changed: send me the draw.text lines in app.py.")
compile(app, "app.py", "exec")
app_file.write_text(app, encoding="utf-8")

font = Path("static/fonts/NotoSerifSC.ttf")
if not font.exists() or font.stat().st_size < 1_000_000:
    font.parent.mkdir(parents=True, exist_ok=True)
    font.write_bytes(urlopen("https://raw.githubusercontent.com/google/fonts/main/"
                             "ofl/notoserifsc/NotoSerifSC%5Bwght%5D.ttf").read())
print("Done.")
