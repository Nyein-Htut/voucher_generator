from pathlib import Path
from textwrap import indent

NEW = r'''
# ---------------- Canvas height ----------------
from PIL import ImageChops

W = 1200
BG, INK, MUTED = "#FFFDF9", "#2F221C", "#967A4E"
GOLD, LINE, PANEL = "#B38E55", "#EBE1D0", "#F8F1E6"

# draw on a tall canvas, then crop to fit
img = Image.new("RGB", (W, 2800 + logo_h + len(invoice_rows) * 240), BG)
draw = ImageDraw.Draw(img)

CJK = "static/fonts/NotoSerifSC.ttf"


def load(path, size, weight):
    font = ImageFont.truetype(path, size)
    font.set_variation_by_axes([weight])
    return font


def pair(size, weight=500):
    # one family for English, numbers and Chinese
    font = load(CJK, size, weight)
    return font, font


font_sm, font_reg, font_med = pair(28), pair(30), pair(30)
font_lg = pair(33)
font_lg_bold, font_wc = pair(33, 800), pair(30, 600)


def runs(value, font):
    # Latin characters use Cormorant, Chinese characters use Noto Serif
    out = []
    for ch in value:
        f = font[0] if ord(ch) < 0x2E80 else font[1]
        if out and out[-1][1] is f:
            out[-1][0] += ch
        else:
            out.append([ch, f])
    return out


def measure(value, font):
    return sum(draw.textlength(t, font=f, features=["lnum"] if f is font[0] else None)
               for t, f in runs(value, font))


def text(x, y, value, font, fill=INK, align="left"):
    width = measure(value, font)
    if align == "right":
        x -= width
    elif align == "center":
        x -= width / 2
    baseline = y + round(font[1].size * 1.1)
    for t, f in runs(value, font):
        draw.text((x, baseline), t, font=f, fill=fill, anchor="ls",
                  features=["lnum"] if f is font[0] else None)
        x += measure(t, font)


def diamond(x, y, r=7):
    draw.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], fill=GOLD)


def divider(y):
    draw.line((120, y, 1080, y), fill=LINE, width=2)


def wrap(value, font, max_w):
    lines, line = [], ""
    for ch in value:
        if line and measure(line + ch, font) > max_w:
            cut = line.rfind(" ")
            if cut > 0 and ch != " ":
                lines.append(line[:cut])
                line = line[cut + 1:]
            else:
                lines.append(line)
                line = ""
        line += ch
    return lines + [line.strip()]


# ---------------- Customer information ----------------
mm_time = datetime.now(ZoneInfo("Asia/Yangon"))
meta_items = [
    ("TELEPHONE", ["09684875920 / 09261244508"]),
    ("ADDRESS", ["F-20/ Shwe Sapal 2 Street/",
                 "FMI City/ Hlaing Thar Yar",
                 "Township/ Yangon"]),
    ("DATE / TIME", [mm_time.strftime("%d %B %Y — %H:%M:%S")]),
    ("CLIENT", wrap(customer.upper(), font_reg, 470)),
]
y = 105
for label, lines in meta_items:
    text(415, y + 1, label, font_sm, MUTED)
    for line in lines:
        text(610, y, line, font_reg)
        y += 46
    y += 28

# ---------------- Logo on the left ----------------
middle = (105 + y - 28) // 2
if logo_exists:
    logo = Image.open("static/logo.jpg").convert("RGB")
    ink = logo.convert("L").point(lambda p: 255 if p < 225 else 0)
    logo = logo.crop(ink.getbbox() or (0, 0) + logo.size)
    logo.thumbnail((270, 300), Image.Resampling.LANCZOS)
    # push near-white to pure white, then blend so no white box shows
    logo = logo.point(lambda p: 255 if p > 242 else p)
    left, top = 225 - logo.width // 2, middle - logo.height // 2
    box = (left, top, left + logo.width, top + logo.height)
    img.paste(ImageChops.multiply(img.crop(box), logo), box)
else:
    text(225, middle - 20, "MEMORY CAKE", font_lg, align="center")

# ---------------- Table header ----------------
y += 18
divider(y)
y += 22
text(120, y + 18, "ITEM DESCRIPTION", font_sm, MUTED)
text(515, y + 18, "QTY", font_sm, MUTED)
text(590, y + 18, "UNIT PRICE", font_sm, MUTED)
text(1080, y + 18, "TOTAL AMOUNT", font_sm, MUTED, "right")
y += 72
draw.line((120, y, 1080, y), fill=LINE, width=2)
y += 16

# ---------------- Invoice rows ----------------
for n, r in enumerate(invoice_rows):
    y += 30
    names = wrap(r["item"], font_med, 370)
    text(520, y, r["qty"], font_reg)
    text(590, y, r["unit"], font_reg)
    text(1080, y, f"{r['orig_total']:,} MMK", font_reg, align="right")
    for name in names:
        text(120, y, name, font_med)
        y += 48
    y += 30
    if n < len(invoice_rows) - 1:
        draw.line((120, y, 1080, y), fill=LINE, width=2)

y += 8
divider(y)
y += 48

# ---------------- Summary ----------------
if total_discount > 0:
    lines = [("共计(Total)", total), ("优惠(Discount)", total_discount)]
else:
    lines = [("总计(Total)", total)]

final_label, final_amount = lines[0]
if total_discount > 0:
    final_label, final_amount = "应付(Payable)", payable
if prepaid > 0:
    if total_discount > 0:
        lines.append(("应付(Payable)", payable))
    lines.append(("预付(Prepaid)", prepaid))
    final_label, final_amount = "剩余应付(Balance Due)", balance
elif total_discount == 0:
    lines = []  # the total goes straight into the dark band

for label, amount in lines:
    text(120, y, label, font_lg)
    text(1080, y, f"{amount:,} MMK", font_lg, align="right")
    y += 80

y += 20
draw.line((120, y, 1080, y), fill=LINE, width=2)
text(120, y + 33, final_label, font_lg_bold)
text(1080, y + 33, f"{final_amount:,} MMK", font_lg_bold, "#7A5A28", "right")
y += 100

# ---------------- KPay block ----------------
if kpay_img:
    y += 70
    divider(y)
    y += 65
    source = Image.open(KPAY_PATH).convert("RGB")
    dark = source.convert("L").point(lambda p: 255 if p < 110 else 0)
    code = source.crop(dark.getbbox() or (0, 0) + source.size)
    side = max(code.size)
    square = Image.new("RGB", (side, side), "white")
    square.paste(code, ((side - code.width) // 2, (side - code.height) // 2))
    square = square.resize((320, 320), Image.Resampling.LANCZOS)

    draw.rounded_rectangle([724, y, 1080, y + 356], radius=20,
                           fill="white", outline=GOLD, width=2)
    img.paste(square.resize((300, 300), Image.Resampling.LANCZOS),
              (752, y + 28))
    text(902, y + 372, "kyawzinaung", font_med, align="center")
    text(120, y + 45, "请扫描此 KPay 二维码完成付款", font_med)
    text(120, y + 100, "Please scan this KPay QR code", font_sm, MUTED)
    text(120, y + 135, "to make payment.", font_sm, MUTED)
    text(120, y + 215, "温馨提示：麻烦转账后提供转账截图", font_wc, "#A8432F")
    text(120, y + 270, "非常感谢！", font_wc, "#A8432F")
    y += 420

# ---------------- Crop and frame ----------------
height = y + 75
img = img.crop((0, 0, W, height))
draw = ImageDraw.Draw(img)
draw.rectangle([34, 34, W - 34, height - 34], outline=GOLD, width=3)
draw.rectangle([47, 47, W - 47, height - 47], outline=GOLD, width=1)
'''

START = "# ---------------- Canvas height"
END = "# ---------------- Save voucher"

app_file = Path("app.py")
from urllib.request import urlopen
REPO = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONTS = {
    "NotoSerifSC.ttf": "notoserifsc/NotoSerifSC%5Bwght%5D.ttf",
}
app = app_file.read_text(encoding="utf-8")

if app.count(START) != 1 or app.count(END) != 1 or "balance = payable - prepaid" not in app:
    raise SystemExit("Nothing changed: app.py doesn't match what I expected.")

a = app.rfind("\n", 0, app.index(START)) + 1
b = app.rfind("\n", 0, app.index(END)) + 1
updated = app[:a] + indent(NEW.lstrip("\n"), "        ") + "\n" + app[b:]
compile(updated, "app.py", "exec")

Path("static/fonts").mkdir(parents=True, exist_ok=True)
for name, remote in FONTS.items():
    Path("static/fonts", name).write_bytes(urlopen(REPO + remote).read())

Path("app.py.bak2").write_text(app, encoding="utf-8")
app_file.write_text(updated, encoding="utf-8")
print("Done. New voucher design applied.")
