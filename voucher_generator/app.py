
from flask import Flask, render_template, request, jsonify, url_for, send_from_directory
from PIL import Image, ImageDraw, ImageFont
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

        invoice_rows = []
        subtotal = 0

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

            # Discount cannot exceed original item total
            discount = min(discount, orig_total)

            final_total = orig_total - discount
            subtotal += final_total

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

        # ---------------- Canvas height ----------------
        calculated_y = 100 + logo_h + 80
        calculated_y += (65 * 3) + (42 * 2) + 20
        calculated_y += 40 + 50
        calculated_y += 65 + 45
        calculated_y += len(invoice_rows) * 70

        # Extra space for discount details
        calculated_y += sum(
            40 for r in invoice_rows if r["discount"] > 0
        )

        calculated_y += 20 + 50 + 60 + 100

        if kpay_img:
            # Total -> gap -> QR box -> name below -> bottom margin
            calculated_y += QR_GAP_ABOVE + kpay_box_h + 12 + 32 - 40

        canvas_width = 1200
        canvas_height = calculated_y

        img = Image.new(
            "RGB",
            (canvas_width, canvas_height),
            "white"
        )

        draw = ImageDraw.Draw(img)

        TEXT_COLOR = "#1C1B1A"
        MUTED_COLOR = "#6E6D6A"
        BORDER_COLOR = "#E0DDD5"

        font_path = "static/fonts/NotoSansSC-Regular.ttf"

        if os.path.exists(font_path):
            font_sm = ImageFont.truetype(font_path, 26)
            font_reg = ImageFont.truetype(font_path, 28)
            font_med = ImageFont.truetype(font_path, 32)
            font_lg = ImageFont.truetype(font_path, 38)
        else:
            font_sm = font_reg = font_med = font_lg = (
                ImageFont.load_default()
            )

        # ---------------- Framed borders ----------------
        draw.rectangle(
            [40, 40, canvas_width - 40, canvas_height - 40],
            outline=BORDER_COLOR,
            width=1
        )

        draw.rectangle(
            [50, 50, canvas_width - 50, canvas_height - 50],
            outline=BORDER_COLOR,
            width=2
        )

        # ---------------- Logo placement ----------------
        if logo_exists:
            logo = Image.open("static/logo.jpg").convert("RGB")

            logo = logo.resize(
                (600, logo_h),
                Image.Resampling.LANCZOS
            )

            logo_x = (canvas_width - 600) // 2

            img.paste(logo, (logo_x, 100))

        else:
            draw.text(
                (canvas_width // 2 - 130, 130),
                "MEMORY CAKE",
                fill=TEXT_COLOR,
                font=font_lg
            )

        y = 100 + logo_h + 80

        label_col_x = 120
        val_col_x = 420

        mm_time = datetime.now(ZoneInfo("Asia/Yangon"))

        meta_items = [
            ("TELEPHONE", "09684875920 / 09261244508"),
            (
                "ADDRESS",
                "F-20/ Shwe Sapal 2 Street/ FMI City/\n"
                "Hlaing Thar Yar Township/ Yangon"
            ),
            (
                "DATE / TIME",
                mm_time.strftime("%d %B %Y — %H:%M:%S")
            ),
            ("CLIENT", customer.upper())
        ]

        # ---------------- Customer information ----------------
        for label, val in meta_items:
            draw.text(
                (label_col_x, y),
                label,
                fill=MUTED_COLOR,
                font=font_sm
            )

            if "\n" in val:
                for line in val.split("\n"):
                    draw.text(
                        (val_col_x, y),
                        line,
                        fill=TEXT_COLOR,
                        font=font_reg
                    )

                    y += 42

                y += 20

            else:
                draw.text(
                    (val_col_x, y),
                    val,
                    fill=TEXT_COLOR,
                    font=font_reg
                )

                y += 65

        # ---------------- Invoice separator ----------------
        y += 40

        draw.line(
            (100, y, canvas_width - 100, y),
            fill=BORDER_COLOR,
            width=1
        )

        y += 50

        col_item_x = 100
        col_unit_x = 550
        col_price_x = 680
        col_total_x = 1100

        # ---------------- Table headers ----------------
        draw.text(
            (col_item_x, y),
            "ITEM DESCRIPTION",
            fill=MUTED_COLOR,
            font=font_sm
        )

        draw.text(
            (col_unit_x, y),
            "QTY",
            fill=MUTED_COLOR,
            font=font_sm
        )

        draw.text(
            (col_price_x, y),
            "UNIT PRICE",
            fill=MUTED_COLOR,
            font=font_sm
        )

        total_header_txt = "TOTAL AMOUNT"

        w_th = draw.textlength(
            total_header_txt,
            font=font_sm
        )

        draw.text(
            (col_total_x - w_th, y),
            total_header_txt,
            fill=MUTED_COLOR,
            font=font_sm
        )

        y += 65

        draw.line(
            (100, y, canvas_width - 100, y),
            fill=BORDER_COLOR,
            width=1
        )

        y += 45

        # ---------------- Invoice rows ----------------
        for r in invoice_rows:

            draw.text(
                (col_item_x, y),
                r["item"],
                fill=TEXT_COLOR,
                font=font_med
            )

            draw.text(
                (col_unit_x, y),
                r["qty"],
                fill=TEXT_COLOR,
                font=font_reg
            )

            draw.text(
                (col_price_x, y),
                r["unit"],
                fill=TEXT_COLOR,
                font=font_reg
            )

            # Final discounted amount
            final_str = f"{r['final']:,} MMK"

            w_tr = draw.textlength(
                final_str,
                font=font_reg
            )

            draw.text(
                (col_total_x - w_tr, y),
                final_str,
                fill=TEXT_COLOR,
                font=font_reg
            )

            # ---------------- Discount details ----------------
            if r["discount"] > 0:

                sub_y = y + 42

                if r["pct"] > 0:
                    disc_label = (
                        f"折扣 Discount {r['pct']:g}% "
                        f"(-{r['discount']:,} MMK)"
                    )
                else:
                    disc_label = (
                        f"折扣 Discount "
                        f"(-{r['discount']:,} MMK)"
                    )

                w_disc = draw.textlength(
                    disc_label,
                    font=font_sm
                )

                draw.text(
                    (col_total_x - w_disc, sub_y),
                    disc_label,
                    fill=MUTED_COLOR,
                    font=font_sm
                )

                # Original amount
                orig_label = f"{r['orig_total']:,} MMK"

                w_orig = draw.textlength(
                    orig_label,
                    font=font_sm
                )

                orig_x = (
                    col_total_x - w_disc - 28 - w_orig
                )

                draw.text(
                    (orig_x, sub_y),
                    orig_label,
                    fill=MUTED_COLOR,
                    font=font_sm
                )

                # Strike-through on original price
                strike_y = sub_y + 15

                draw.line(
                    (
                        orig_x - 2,
                        strike_y,
                        orig_x + w_orig + 2,
                        strike_y
                    ),
                    fill=MUTED_COLOR,
                    width=2
                )

                y += 40

            y += 70

        # ---------------- Grand total ----------------
        y += 20

        draw.line(
            (100, y, canvas_width - 100, y),
            fill=TEXT_COLOR,
            width=1
        )

        y += 50

        draw.text(
            (col_item_x, y),
            "总计(Total)",
            fill=TEXT_COLOR,
            font=font_lg
        )

        grand_total_str = f"{total:,} MMK"

        w_gt = draw.textlength(
            grand_total_str,
            font=font_lg
        )

        draw.text(
            (col_total_x - w_gt, y),
            grand_total_str,
            fill=TEXT_COLOR,
            font=font_lg
        )

        # ---------------- KPay block (bottom-right) ----------------
        if kpay_img:

            box_x = col_total_x - kpay_box_w
            box_y = y + QR_GAP_ABOVE

            # Soft rounded frame around QR
            draw.rounded_rectangle(
                [
                    box_x,
                    box_y,
                    box_x + kpay_box_w,
                    box_y + kpay_box_h
                ],
                radius=18,
                outline=BORDER_COLOR,
                width=2,
                fill="white"
            )

            img.paste(
                kpay_img,
                (box_x + QR_PAD, box_y + QR_PAD)
            )

            # ---------------- Name underneath QR ----------------
            name_text = "kyawzinaung"

            name_bbox = draw.textbbox(
                (0, 0),
                name_text,
                font=font_med
            )

            name_w = draw.textlength(
                name_text,
                font=font_med
            )

            name_h = name_bbox[3] - name_bbox[1]
            name_gap = 12

            qr_center_x = box_x + (kpay_box_w / 2)
            name_x = qr_center_x - (name_w / 2)

            name_y = (
                box_y + kpay_box_h + name_gap - name_bbox[1]
            )

            draw.text(
                (name_x, name_y),
                name_text,
                fill=TEXT_COLOR,
                font=font_med
            )

            # ---------------- Payment instructions ----------------
            cn_text = "请扫描此 KPay 二维码完成付款"

            en_text = (
                "Please scan this KPay QR code to make payment."
            )

            wc_lines = [
                "温馨提示：麻烦转账后提供转账截图",
                "非常感谢！",
            ]

            WC_COLOR = "#cf5b4e"
            WC_SIZE = 35

            wc_bold_path = "static/fonts/NotoSansSC.ttf"

            if os.path.exists(wc_bold_path):
                font_wc = ImageFont.truetype(
                    wc_bold_path,
                    WC_SIZE
                )

                wc_stroke = 0

            elif os.path.exists(font_path):
                font_wc = ImageFont.truetype(
                    font_path,
                    WC_SIZE
                )

                wc_stroke = 1

            else:
                font_wc = font_med
                wc_stroke = 0

            cn_bbox = draw.textbbox(
                (0, 0),
                cn_text,
                font=font_med
            )

            en_bbox = draw.textbbox(
                (0, 0),
                en_text,
                font=font_sm
            )

            cn_h = cn_bbox[3] - cn_bbox[1]
            en_h = en_bbox[3] - en_bbox[1]

            line_gap = 16
            wc_gap_above = 28
            wc_line_gap = 12

            wc_boxes = [
                draw.textbbox(
                    (0, 0),
                    t,
                    font=font_wc,
                    stroke_width=wc_stroke
                )
                for t in wc_lines
            ]

            wc_hs = [
                b[3] - b[1] for b in wc_boxes
            ]

            wc_block_h = (
                sum(wc_hs)
                + wc_line_gap * (len(wc_lines) - 1)
            )

            # Text block sits to the left of QR
            text_right = box_x - 40

            block_h = (
                cn_h
                + line_gap
                + en_h
                + wc_gap_above
                + wc_block_h
            )

            ty = box_y + (kpay_box_h - block_h) // 2

            cn_w = draw.textlength(
                cn_text,
                font=font_med
            )

            en_w = draw.textlength(
                en_text,
                font=font_sm
            )

            draw.text(
                (text_right - cn_w, ty - cn_bbox[1]),
                cn_text,
                fill=TEXT_COLOR,
                font=font_med
            )

            en_y = ty + cn_h + line_gap

            draw.text(
                (text_right - en_w, en_y - en_bbox[1]),
                en_text,
                fill=MUTED_COLOR,
                font=font_sm
            )

            # ---------------- Bold reminder ----------------
            wy = en_y + en_h + wc_gap_above

            for t, b, h in zip(
                wc_lines,
                wc_boxes,
                wc_hs
            ):
                w = draw.textlength(
                    t,
                    font=font_wc
                )

                draw.text(
                    (text_right - w, wy - b[1]),
                    t,
                    fill=WC_COLOR,
                    font=font_wc,
                    stroke_width=wc_stroke,
                    stroke_fill=WC_COLOR
                )

                wy += h + wc_line_gap

            # Small accent line tying text to QR
            accent_y = box_y + kpay_box_h // 2

            draw.line(
                (
                    text_right + 12,
                    accent_y,
                    box_x - 12,
                    accent_y
                ),
                fill=BORDER_COLOR,
                width=2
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
