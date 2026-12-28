from pathlib import Path

def read(p):
    return Path(p).read_text(encoding="utf-8")

def check(text, marker):
    if text.count(marker) != 1:
        raise SystemExit(f"Nothing changed. Expected exactly one: {marker}")

def before(text, marker, block):
    check(text, marker)
    i = text.rfind("\n", 0, text.index(marker)) + 1
    return text[:i] + block + text[i:]

def after(text, marker, block):
    check(text, marker)
    i = text.index("\n", text.index(marker)) + 1
    return text[:i] + block + text[i:]

def swap(text, old, new):
    check(text, old)
    return text.replace(old, new)

app = read("app.py")
html = read("templates/index.html")
if 'name="prepaid"' in html:
    raise SystemExit("Prepaid is already added.")
old_app, old_html = app, html

# ---------- app.py ----------
app = after(app, "delivery = int(request.form['delivery'])",
'''        prepaid = int(to_float(request.form.get('prepaid', '')) + 0.5)
''')

app = after(app, "payable = total - total_discount",
'''
        if prepaid < 0 or prepaid > payable:
            return jsonify({
                "success": False,
                "error": f"Prepaid must be between 0 and {payable:,} MMK"
            }), 400

        balance = payable - prepaid
''')

app = before(app, "calculated_y += 20 + 50 + 60 + 100",
'''        if prepaid > 0:
            calculated_y += 70 * 2

''')

app = before(app, "for idx, (label, amount, bold) in enumerate(summary_lines):",
'''        if prepaid > 0:
            summary_lines = [(l, a, 0) for l, a, _ in summary_lines]
            summary_lines += [
                ("预付(Prepaid)", prepaid, 0),
                ("剩余应付(Balance Due)", balance, 1),
            ]

''')

# ---------- index.html ----------
html = before(html, '<div class="total-box mb-4">',
'''            <div class="mb-4">
                <label class="form-label-custom">Prepaid Amount / 预付金额 (MMK)</label>
                <input type="number" name="prepaid" placeholder="0" min="0" step="1" class="form-control">
            </div>

''')

start, end = "if (!response.ok) {", "// Fetch the actual JPG"
check(html, start)
check(html, end)
a, b = html.index(start), html.index(end)
html = html[:a] + '''const data = await response.json().catch(() => ({}));

        if (!response.ok || !data.success || !data.file_url) {
            throw new Error(data.error || 'Could not generate voucher (HTTP ' + response.status + ').');
        }

        ''' + html[b:]
html = swap(html, "const data = await response.json();\n", "") if "const data = await response.json();\n" in html else html

html = after(html, "let delivery = 0;", "    let prepaid = 0;\n")
html = swap(html, "if (/车费",
"""if (/预付|已付|定金|订金|押金|prepaid|deposit/i.test(name)) {
            prepaid = price;
        } else if (/车费""")
html = swap(html, "return { items, delivery };", "return { items, delivery, prepaid };")
html = swap(html, "function applyOrder({ items, delivery }) {",
            "function applyOrder({ items, delivery, prepaid }) {")
html = after(html, """document.querySelector('[name="delivery"]').value = delivery || 0;""",
"""    document.querySelector('[name="prepaid"]').value = prepaid || '';
""")
html = swap(html, "applyOrder({ items, delivery });", "applyOrder(parseOrder(finalText));")

# save backups, then write
Path("app.py.bak").write_text(old_app, encoding="utf-8")
Path("templates/index.html.bak").write_text(old_html, encoding="utf-8")
Path("app.py").write_text(app, encoding="utf-8")
Path("templates/index.html").write_text(html, encoding="utf-8")
print("Done. Prepaid feature added.")
