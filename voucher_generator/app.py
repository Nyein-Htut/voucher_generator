from flask import Flask, render_template, request, jsonify, url_for, send_from_directory
from PIL import Image, ImageDraw, ImageFont, ImageChops
from datetime import datetime
from zoneinfo import ZoneInfo
import os
import uuid

app = Flask(__name__)

GENERATED_FOLDER = "/tmp/generated"

if not os.path.exists(GENERATED_FOLDER):
    os.makedirs(GENERATED_FOLDER)

# ---------------- KPay QR settings ----------------
KPAY_PATH = "static/kpay.jpg"
QR_MAX_W, QR_MAX_H = 340, 340
QR_PAD = 14
QR_GAP_ABOVE = 80


# ---------------- Discount helper ----------------
def to_float(v):
    try:
        return float(v) if str(v).strip() else 0.0
    except (ValueError, TypeError):
        return 0.0


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/generate', methods=['POST'])
def generate():
    try:
        customer = request.form.get('customer', '').strip() or '-'

        items = request.form.getlist('item[]')
        qtys = request.form.getlist('qty[]')
        prices = request.form.getlist('price[]')
        disc_pcts = request.form.getlist('disc_pct[]')
        disc_amts = request.form.getlist('disc_amt[]')
        delivery = int(request.form['delivery'])
        prepaid = int(to_float(request.form.get('prepaid', '')) + 0.5)

        invoice_rows = []
        subtotal = 0
        total_discount = 0

        # ---------------- Calculate item totals and discounts ----------------
        for i in range(len(items)):
            qty_val = int(qtys[i])
            unit_price_val = int(prices[i])

            orig_total = qty_val * unit_price_val

            pct = to_float(disc_pcts[i]) if i < len(disc_pcts) else 0.0
            amt = to_float(disc_amts[i]) if i < len(disc_amts) else 0.0

            pct = min(max(pct, 0), 100)
            amt = max(amt, 0)

            if pct > 0:
                discount = int(orig_total * pct / 100 + 0.5)
            else:
                discount = int(amt + 0.5)
                pct = 0

            discount = min(discount, orig_total)

            final_total = orig_total - discount
            subtotal += orig_total
            total_discount += discount

            invoice_rows.append({
                "item": items[i],
                "qty": str(qty_val),
                "unit": f"{unit_price_val:,} MMK",
                "orig_total": orig_total,
                "discount": discount,
                "pct": pct,
                "final": final_total
            })

        # ---------------- Delivery row ----------------
        invoice_rows.append({
            "item": "车费 (Delivery)",
            "qty": "1",
            "unit": f"{delivery:,} MMK",
            "orig_total": delivery,
            "discount": 0,
            "pct": 0,
            "final": delivery
        })

        total = subtotal + delivery
        payable = total - total_discount

        if prepaid < 0 or prepaid > payable:
            return jsonify({
                "success": False,
                "error": f"Prepaid must be between 0 and {payable:,} MMK"
            }), 400

        balance = payable - prepaid

        # ---------------- Logo ----------------
        logo_w, logo_h = 600, 150
        logo_exists = False

        if os.path.exists("static/logo.jpg"):
            try:
                with Image.open("static/logo.jpg") as temp_logo:
                    orig_w, orig_h = temp_logo.size
                    logo_h = int((600 / orig_w) * orig_h)
                    logo_exists = True
            except Exception as e:
                print(f"Error reading logo image: {e}")

        # ---------------- KPay QR ----------------
        kpay_img = None

        if os.path.exists(KPAY_PATH):
            try:
                kpay_img = Image.open(KPAY_PATH).convert("RGB")
                kpay_img.thumbnail(
                    (QR_MAX_W, QR_MAX_H),
                    Image.Resampling.LANCZOS
                )
            except Exception as e:
                print(f"Error reading KPay image: {e}")
                kpay_img = None

        kpay_box_w = (
            kpay_img.width + QR_PAD * 2 if kpay_img else 0
        )

        kpay_box_h = (
            kpay_img.height + QR_PAD * 2 if kpay_img else 0
        )

        # ---------------- Canvas and luxury color palette ----------------
        W = 1200

        BG = "#F7F1E8"
        INK = "#2F221C"
        MUTED = "#8A6E45"

        GOLD = "#B38E55"
        LINE = "#E3D7C5"
        PANEL = "#FBF7F0"

        img = Image.new(
            "RGB",
            (W, 2800 + logo_h + len(invoice_rows) * 240),
            BG
        )

        draw = ImageDraw.Draw(img)

        CJK = "static/fonts/NotoSerifSC.ttf"

        def load(path, size, weight):
            font = ImageFont.truetype(path, size)
            font.set_variation_by_axes([weight])
            return font

        def pair(size, weight=500):
            font = load(CJK, size, weight)
            return font, font

        font_sm, font_reg, font_med = pair(25), pair(27), pair(27)
        font_lg = pair(30)
        font_lg_bold, font_wc = pair(30, 800), pair(27, 600)

        def runs(value, font):
            out = []

            for ch in value:
                f = font[0] if ord(ch) < 0x2E80 else font[1]

                if out and out[-1][1] is f:
                    out[-1][0] += ch
                else:
                    out.append([ch, f])

            return out

        def measure(value, font):
            return sum(
                draw.textlength(t, font=f)
                for t, f in runs(value, font)
            )

        def text(x, y, value, font, fill=INK, align="left"):
            width = measure(value, font)

            if align == "right":
                x -= width
            elif align == "center":
                x -= width / 2

            baseline = y + round(font[1].size * 1.1)

            for t, f in runs(value, font):
                draw.text(
                    (x, baseline),
                    t,
                    font=f,
                    fill=fill,
                    anchor="ls"
                )
                x += measure(t, font)

        def diamond(x, y, r=7):
            draw.polygon(
                [
                    (x, y - r),
                    (x + r, y),
                    (x, y + r),
                    (x - r, y)
                ],
                fill=GOLD
            )

        def divider(y):
            draw.line(
                (140, y, 1100, y),
                fill=LINE,
                width=2
            )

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
            ("ADDRESS", [
                "F-20/ Shwe Sapal 2 Street/",
                "FMI City/ Hlaing Thar Yar",
                "Township/ Yangon"
            ]),
            ("DATE / TIME", [
                mm_time.strftime("%d %B %Y — %H:%M:%S")
            ]),
            ("CLIENT", wrap(customer.upper(), font_reg, 470)),
        ]

        y = 105

        for label, lines in meta_items:
            text(485, y + 1, label, font_sm, MUTED)

            for line in lines:
                text(680, y, line, font_reg)
                y += 46

            y += 28

        # ---------------- Logo on the left ----------------
        middle = (105 + y - 28) // 2

        if logo_exists:
            logo = Image.open("static/logo.jpg").convert("RGB")

            ink = logo.convert("L").point(
                lambda p: 255 if p < 225 else 0
            )

            logo = logo.crop(
                ink.getbbox() or (0, 0) + logo.size
            )

            logo.thumbnail(
                (270, 300),
                Image.Resampling.LANCZOS
            )

            logo = logo.point(
                lambda p: 255 if p > 242 else p
            )

            # Moved logo slightly right for better spacing
            left = 260 - logo.width // 2
            top = middle - logo.height // 2

            box = (
                left,
                top,
                left + logo.width,
                top + logo.height
            )

            img.paste(
                ImageChops.multiply(img.crop(box), logo),
                box
            )

        else:
            text(
                260,
                middle - 20,
                "MEMORY CAKE",
                font_lg,
                align="center"
            )

        # ---------------- Table header ----------------
        y += 18
        divider(y)
        y += 22

        text(140, y + 18, "ITEM DESCRIPTION", font_sm, MUTED)
        text(535, y + 18, "QTY", font_sm, MUTED)
        text(610, y + 18, "UNIT PRICE", font_sm, MUTED)
        text(1100, y + 18, "TOTAL AMOUNT", font_sm, MUTED, "right")

        y += 72

        draw.line(
            (140, y, 1100, y),
            fill=LINE,
            width=2
        )

        y += 16

        # ---------------- Invoice rows ----------------
        for n, r in enumerate(invoice_rows):
            y += 30

            names = wrap(r["item"], font_med, 370)

            text(540, y, r["qty"], font_reg)
            text(610, y, r["unit"], font_reg)

            text(
                1100,
                y,
                f"{r['orig_total']:,} MMK",
                font_reg,
                align="right"
            )

            for name in names:
                text(140, y, name, font_med)
                y += 48

            y += 30

            if n < len(invoice_rows) - 1:
                draw.line(
                    (140, y, 1100, y),
                    fill=LINE,
                    width=2
                )

        y += 8
        # Only show this divider when there are summary details
        if prepaid > 0 or total_discount > 0:
            divider(y)

        y += 48

        # ---------------- Summary ----------------
        if total_discount > 0:
            lines = [
                ("共计(Total)", total),
                ("优惠(Discount)", total_discount)
            ]
        else:
            lines = [
                ("总计(Total)", total)
            ]

        final_label, final_amount = lines[0]

        if total_discount > 0:
            final_label, final_amount = "应付(Payable)", payable

        if prepaid > 0:
            if total_discount > 0:
                lines.append(("应付(Payable)", payable))

            lines.append(("预付(Prepaid)", prepaid))

            final_label, final_amount = "剩余应付(Balance Due)", balance

        elif total_discount == 0:
            lines = []

        for label, amount in lines:
            text(140, y, label, font_lg)

            text(
                1100,
                y,
                f"{amount:,} MMK",
                font_lg,
                align="right"
            )

            y += 80

        y += 20

        draw.line(
            (140, y, 1100, y),
            fill=LINE,
            width=2
        )

        text(140, y + 33, final_label, font_lg_bold)

        text(
            1100,
            y + 33,
            f"{final_amount:,} MMK",
            font_lg_bold,
            "#7A5A28",
            "right"
        )

        y += 100

        # ---------------- KPay block ----------------
        if kpay_img:
            y += 70
            divider(y)
            y += 65

            source = Image.open(KPAY_PATH).convert("RGB")

            r_, g_, b_ = source.split()

            brightest = ImageChops.lighter(
                ImageChops.lighter(r_, g_),
                b_
            )

            dark = brightest.point(
                lambda p: 255 if p < 110 else 0
            )

            code = source.crop(
                dark.getbbox() or (0, 0) + source.size
            )

            side = max(code.size)

            square = Image.new(
                "RGB",
                (side, side),
                "white"
            )

            square.paste(
                code,
                (
                    (side - code.width) // 2,
                    (side - code.height) // 2
                )
            )

            square = square.resize(
                (320, 320),
                Image.Resampling.LANCZOS
            )

            draw.rounded_rectangle(
                [744, y, 1100, y + 356],
                radius=20,
                fill="white",
                outline=GOLD,
                width=2
            )

            img.paste(
                square.resize(
                    (300, 300),
                    Image.Resampling.LANCZOS
                ),
                (772, y + 28)
            )

            text(
                922,
                y + 372,
                "kyawzinaung",
                font_med,
                align="center"
            )

            text(
                140,
                y + 45,
                "请扫描此 KPay 二维码完成付款",
                font_med
            )

            text(
                140,
                y + 100,
                "Please scan this KPay QR code",
                font_sm,
                MUTED
            )

            text(
                140,
                y + 135,
                "to make payment.",
                font_sm,
                MUTED
            )

            text(
                140,
                y + 215,
                "温馨提示：麻烦转账后提供转账截图",
                font_wc,
                "#A8432F"
            )

            text(
                140,
                y + 270,
                "非常感谢！",
                font_wc,
                "#A8432F"
            )

            y += 420

        # ---------------- Crop and frame ----------------
        height = y + 75

        img = img.crop(
            (0, 0, W, height)
        )

        draw = ImageDraw.Draw(img)

        draw.rectangle(
            [34, 34, W - 34, height - 34],
            outline=GOLD,
            width=3
        )

        draw.rectangle(
            [47, 47, W - 47, height - 47],
            outline=GOLD,
            width=1
        )

        # ---------------- Save voucher ----------------
        filename = f"{uuid.uuid4()}.jpg"

        filepath = os.path.join(
            GENERATED_FOLDER,
            filename
        )

        img.save(
            filepath,
            quality=95
        )

        file_url = url_for(
            'serve_generated',
            filename=filename
        )

        return jsonify({
            "success": True,
            "file_url": file_url
        })

    except Exception as server_error:
        print(
            f"Voucher generation failed: {server_error}"
        )

        return jsonify({
            "success": False,
            "error": str(server_error)
        }), 500


@app.route('/generated/<filename>')
def serve_generated(filename):
    return send_from_directory(
        GENERATED_FOLDER,
        filename
    )


@app.route('/health')
def health():
    return "OK", 200


if __name__ == '__main__':
    app.run(debug=True)
