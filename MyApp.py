import html
import json
import os
import shutil
import tempfile
import tkinter as tk
import webbrowser
import zipfile
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_DIR = Path.home() / "Documents" / "DeliveryNotes"
DATA_FILE = APP_DIR / "data.json"
ATTACH_DIR = APP_DIR / "attachments"
BACKUP_DIR = APP_DIR / "backups"

ACCENTS = {
    "Blue": "#2563eb",
    "Green": "#15803d",
    "Red": "#dc2626",
    "Orange": "#ea580c",
    "Purple": "#7c3aed",
    "Black": "#111827",
}
DESIGNS = ("Modern", "Classic", "Minimal")


# ================================================================ storage
def default_data():
    return {
        "company": {"name": "", "address": "", "phone": "", "email": ""},
        "settings": {"design": "Modern", "accent": "Blue",
                     "footer": "Thank you for your business."},
        "next_no": 1,
        "notes": [],
    }


def normalize_note(n):
    for key in ("date", "customer", "phone", "address", "vehicle", "notes"):
        n[key] = str(n.get(key) or "")
    n["items"] = [
        {"desc": str(i.get("desc", "")), "qty": str(i.get("qty", "")), "unit": str(i.get("unit", ""))}
        for i in n.get("items", []) if isinstance(i, dict)
    ]
    n["attachments"] = [str(a) for a in n.get("attachments", [])]
    return n


def parse_data(saved):
    """Turn whatever was read from disk into a complete, safe data dict."""
    data = default_data()
    if not isinstance(saved, dict):
        return data
    for key in ("company", "settings"):
        if isinstance(saved.get(key), dict):
            data[key].update({k: str(v) for k, v in saved[key].items()})
    notes = []
    for n in saved.get("notes", []):
        try:
            if isinstance(n, dict):
                n["no"] = int(n["no"])
                notes.append(normalize_note(n))
        except (KeyError, TypeError, ValueError):
            continue
    data["notes"] = notes
    top = max((n["no"] for n in notes), default=0)
    try:
        data["next_no"] = max(int(saved.get("next_no", 1)), top + 1)
    except (TypeError, ValueError):
        data["next_no"] = top + 1
    return data


def load_data():
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            return parse_data(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default_data()


def save_data(data):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(DATA_FILE)


def note_label(no):
    return f"DN-{int(no):04d}"


# ----------------------------------------------------------- attachments
def attach_folder(no):
    return ATTACH_DIR / note_label(no)


def unique_path(folder, name):
    path = folder / name
    stem, suffix, i = path.stem, path.suffix, 2
    while path.exists():
        path = folder / f"{stem} ({i}){suffix}"
        i += 1
    return path


# ---------------------------------------------------------------- backup
def make_backup(zip_path):
    """Zip everything: notes, company details, settings and all attachments."""
    zip_path = Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        if DATA_FILE.exists():
            z.write(DATA_FILE, "data.json")
        if ATTACH_DIR.exists():
            for p in sorted(ATTACH_DIR.rglob("*")):
                if p.is_file():
                    z.write(p, "attachments/" + p.relative_to(ATTACH_DIR).as_posix())
    return zip_path


def make_auto_backup(force=False, tag="auto", keep=15):
    """Automatic copy in Documents/DeliveryNotes/backups (once a day, or when forced)."""
    if not DATA_FILE.exists():
        return None
    now = datetime.now()
    if not force and any(BACKUP_DIR.glob(f"{tag}_{now:%Y%m%d}_*.zip")):
        return None
    path = make_backup(BACKUP_DIR / f"{tag}_{now:%Y%m%d_%H%M%S}.zip")
    for old in sorted(BACKUP_DIR.glob(f"{tag}_*.zip"))[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass
    return path


def restore_backup(zip_path):
    """Replace the current notes and settings with the ones inside a backup zip."""
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if "data.json" not in names:
            raise ValueError("This is not a Delivery Notes backup (data.json is missing).")
        raw = z.read("data.json")
        saved = json.loads(raw.decode("utf-8"))
        if not isinstance(saved, dict) or not isinstance(saved.get("notes"), list):
            raise ValueError("This backup file is damaged or in the wrong format.")
        make_auto_backup(force=True, tag="before_restore")  # safety copy of current data
        APP_DIR.mkdir(parents=True, exist_ok=True)
        tmp = DATA_FILE.with_suffix(".tmp")
        tmp.write_bytes(raw)
        tmp.replace(DATA_FILE)
        base = ATTACH_DIR.resolve()
        for name in names:
            if not name.startswith("attachments/") or name.endswith("/"):
                continue
            target = (APP_DIR / name).resolve()
            if base not in target.parents:  # ignore anything that tries to escape the folder
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)


def open_path(path):
    try:
        if hasattr(os, "startfile"):
            os.startfile(str(path))  # Windows: opens with the default program
        else:
            webbrowser.open(Path(path).as_uri())
    except OSError as err:
        messagebox.showerror("Open", str(err))


# ============================================================ print design
COMMON_CSS = """
@page { size: A4; margin: 12mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; color: #1f2937; margin: 0; font-size: 13px;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.head { display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; }
.co h1 { margin: 0 0 4px; }
.co div { color: #4b5563; }
.title { text-align: right; }
.title h2 { margin: 0 0 8px; text-transform: uppercase; }
.meta { border-collapse: collapse; margin-left: auto; }
.meta th { text-align: left; padding: 2px 14px 2px 0; color: #6b7280; font-weight: 600; }
.meta td { padding: 2px 0; font-weight: 700; text-align: right; }
.info { display: flex; gap: 16px; margin: 18px 0; }
.box { flex: 1; padding: 10px 12px; min-height: 84px; line-height: 1.5; }
.box h3, .notes h3 { margin: 0 0 6px; font-size: 10.5px; text-transform: uppercase; letter-spacing: 1px; }
table.items { width: 100%; border-collapse: collapse; }
table.items th { text-align: left; }
tr { page-break-inside: avoid; }
.c { text-align: center !important; }
.w-no { width: 48px; }
.w-q { width: 90px; }
.w-u { width: 90px; }
.notes { margin-top: 16px; padding: 10px 12px; min-height: 52px; line-height: 1.5; page-break-inside: avoid; }
.sign { display: flex; gap: 24px; margin-top: 54px; page-break-inside: avoid; }
.sign div { flex: 1; text-align: center; padding-top: 6px; font-size: 12px; color: #374151; }
.foot { text-align: center; margin-top: 26px; color: #6b7280; }
@media screen {
  body { background: #d9dee7; }
  .toolbar { position: fixed; top: 0; left: 0; right: 0; height: 52px; background: #111827; color: #fff;
             display: flex; align-items: center; gap: 18px; padding: 0 22px; z-index: 10; font-size: 14px; }
  .toolbar .tt { font-weight: 700; }
  .toolbar .hint { color: #9ca3af; font-size: 12px; }
  .toolbar button { margin-left: auto; background: var(--accent); color: #fff; border: 0; border-radius: 6px;
                    padding: 9px 26px; font-size: 14px; font-weight: 600; cursor: pointer; }
  .paper { width: 210mm; min-height: 297mm; margin: 76px auto 30px; background: #fff; padding: 14mm;
           box-shadow: 0 6px 26px rgba(0,0,0,.28); }
}
@media print {
  .toolbar { display: none; }
  .paper { padding: 0; margin: 0; box-shadow: none; }
}
"""

MODERN_CSS = """
.head { padding-bottom: 16px; border-bottom: 4px solid var(--accent); }
.co h1 { font-size: 25px; color: var(--accent); }
.title h2 { font-size: 30px; font-weight: 800; letter-spacing: 1px; color: var(--accent); }
.box { background: #f5f7fb; border-left: 4px solid var(--accent); border-radius: 6px; }
.box h3, .notes h3 { color: var(--accent); }
table.items th { background: var(--accent); color: #fff; padding: 10px 12px; }
table.items th:first-child { border-radius: 6px 0 0 0; }
table.items th:last-child { border-radius: 0 6px 0 0; }
table.items td { padding: 10px 12px; height: 34px; border-bottom: 1px solid #e5e7eb; }
table.items tr:nth-child(even) td { background: #f8fafc; }
.notes { background: #fffbeb; border: 1px solid #fde68a; border-radius: 6px; }
.sign div { border-top: 2px solid var(--accent); }
.foot { color: var(--accent); font-weight: 600; }
"""

CLASSIC_CSS = """
.head { padding-bottom: 12px; border-bottom: 3px solid #111; }
.co h1 { font-size: 22px; color: #111; }
.title h2 { font-size: 25px; letter-spacing: 2px; color: #111; }
.box { border: 1px solid #777; }
.box h3, .notes h3 { color: #555; }
table.items th { background: #eeeeee; border: 1px solid #777; padding: 7px 9px; }
table.items td { border: 1px solid #777; padding: 8px 9px; height: 30px; }
.notes { border: 1px solid #777; }
.sign div { border-top: 1px solid #111; }
"""

MINIMAL_CSS = """
.head { padding-bottom: 18px; border-bottom: 1px solid #d1d5db; }
.co h1 { font-size: 20px; font-weight: 600; color: #111; }
.title h2 { font-size: 14px; font-weight: 500; letter-spacing: 5px; color: var(--accent); }
.box { padding-left: 0; border-top: 1px solid #e5e7eb; }
.box h3, .notes h3 { color: #9ca3af; }
table.items th { border-bottom: 2px solid var(--accent); padding: 9px 6px; color: #4b5563; font-weight: 600; }
table.items td { border-bottom: 1px solid #eceef2; padding: 9px 6px; height: 32px; }
.notes { padding-left: 0; border-top: 1px solid #e5e7eb; }
.sign div { border-top: 1px solid #9ca3af; }
"""

DESIGN_CSS = {"Modern": MODERN_CSS, "Classic": CLASSIC_CSS, "Minimal": MINIMAL_CSS}


def esc(text):
    return html.escape(str(text or "")).replace("\n", "<br>")


def build_html(company, note, settings, autoprint=False):
    accent = ACCENTS.get(settings.get("accent"), ACCENTS["Blue"])
    design_css = DESIGN_CSS.get(settings.get("design"), MODERN_CSS)
    css = ":root { --accent: " + accent + "; }" + COMMON_CSS + design_css

    rows = []
    for i, item in enumerate(note.get("items", []), 1):
        rows.append(
            f"<tr><td class='c'>{i}</td><td>{esc(item['desc'])}</td>"
            f"<td class='c'>{esc(item['qty'])}</td><td class='c'>{esc(item['unit'])}</td></tr>"
        )
    for _ in range(len(rows), 10):  # blank lines so the page looks like a proper form
        rows.append("<tr><td class='c'>&nbsp;</td><td></td><td></td><td></td></tr>")

    co_lines = ""
    if company.get("address"):
        co_lines += f"<div>{esc(company['address'])}</div>"
    if company.get("phone"):
        co_lines += f"<div>Tel: {esc(company['phone'])}</div>"
    if company.get("email"):
        co_lines += f"<div>{esc(company['email'])}</div>"

    to_lines = f"<b>{esc(note.get('customer'))}</b>"
    if note.get("address"):
        to_lines += f"<br>{esc(note['address'])}"
    if note.get("phone"):
        to_lines += f"<br>Tel: {esc(note['phone'])}"

    vehicle_box = ""
    if note.get("vehicle"):
        vehicle_box = f"<div class='box'><h3>Vehicle / Driver</h3>{esc(note['vehicle'])}</div>"
    notes_box = ""
    if note.get("notes"):
        notes_box = f"<div class='notes'><h3>Notes</h3>{esc(note['notes'])}</div>"
    footer = f"<div class='foot'>{esc(settings.get('footer'))}</div>" if settings.get("footer") else ""

    label = note_label(note["no"])
    page = (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>Delivery Note {label}</title><style>{css}</style></head><body>"
        f"<div class='toolbar'><span class='tt'>Print preview &middot; {label}</span>"
        "<span class='hint'>Tip: choose &quot;Save as PDF&quot; as the printer to make a PDF file.</span>"
        "<button onclick='window.print()'>Print</button></div>"
        "<div class='paper'>"
        "<div class='head'>"
        f"<div class='co'><h1>{esc(company.get('name'))}</h1>{co_lines}</div>"
        "<div class='title'><h2>Delivery Note</h2><table class='meta'>"
        f"<tr><th>No.</th><td>{label}</td></tr>"
        f"<tr><th>Date</th><td>{esc(note.get('date'))}</td></tr></table></div></div>"
        f"<div class='info'><div class='box'><h3>Deliver to</h3>{to_lines}</div>{vehicle_box}</div>"
        "<table class='items'><tr><th class='c w-no'>No.</th><th>Description</th>"
        "<th class='c w-q'>Quantity</th><th class='c w-u'>Unit</th></tr>"
        + "".join(rows)
        + "</table>"
        + notes_box
        + "<div class='sign'><div>Delivered by</div><div>Received by (name and signature)</div>"
        "<div>Date received</div></div>"
        + footer
        + "</div>"
    )
    if autoprint:
        page += "<script>window.onload = function () { window.print(); };</script>"
    return page + "</body></html>"


def write_html(company, note, settings, autoprint=False, preview=False):
    name = "delivery_note_preview.html" if preview else f"delivery_note_{note_label(note['no'])}.html"
    path = Path(tempfile.gettempdir()) / name
    path.write_text(build_html(company, note, settings, autoprint), encoding="utf-8")
    return path


# ================================================================== style
BG = "#eef1f6"
CARD = "#ffffff"
BORDER = "#dfe4ec"
TEXT = "#1f2937"
MUTED = "#6b7280"
BLUE = "#2563eb"
BLUE_DARK = "#1d4ed8"
DANGER = "#dc2626"
HEADER = "#0f172a"
F = "Segoe UI"


def setup_style(root, scale=1.0):
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", font=(F, 10))
    s.configure("TEntry", padding=6, fieldbackground="white", foreground=TEXT,
                bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
    s.map("TEntry", bordercolor=[("focus", BLUE)], lightcolor=[("focus", BLUE)],
          darkcolor=[("focus", BLUE)])
    s.configure("TCombobox", padding=5, fieldbackground="white", background="white",
                foreground=TEXT, arrowcolor=MUTED, bordercolor=BORDER,
                lightcolor=BORDER, darkcolor=BORDER)
    s.map("TCombobox", fieldbackground=[("readonly", "white")], bordercolor=[("focus", BLUE)])
    s.configure("TButton", padding=(14, 8), background="#e7ebf3", foreground=TEXT,
                borderwidth=0, relief="flat", focuscolor="#e7ebf3")
    s.map("TButton", background=[("active", "#d9dfeb"), ("pressed", "#cfd6e4")])
    s.configure("Accent.TButton", background=BLUE, foreground="white", focuscolor=BLUE)
    s.map("Accent.TButton", background=[("active", BLUE_DARK), ("pressed", BLUE_DARK)])
    s.configure("Danger.TButton", background="#fee2e2", foreground=DANGER, focuscolor="#fee2e2")
    s.map("Danger.TButton", background=[("active", "#fecaca")])
    s.configure("Header.TButton", background="#1e293b", foreground="white",
                padding=(12, 7), focuscolor="#1e293b")
    s.map("Header.TButton", background=[("active", "#334155")])
    s.configure("Treeview", rowheight=int(28 * scale), background="white", fieldbackground="white",
                foreground=TEXT, borderwidth=0)
    s.map("Treeview", background=[("selected", "#dbeafe")], foreground=[("selected", TEXT)])
    s.configure("Treeview.Heading", background="#f1f4f9", foreground=MUTED, relief="flat",
                padding=(8, 6), font=(F, 9, "bold"))
    s.map("Treeview.Heading", background=[("active", "#e7ebf3")])
    s.configure("TNotebook", background=BG, borderwidth=0)
    s.configure("TNotebook.Tab", padding=(20, 9), background="#dfe4ec", foreground=MUTED,
                font=(F, 10, "bold"), borderwidth=0)
    s.map("TNotebook.Tab", background=[("selected", BG)], foreground=[("selected", BLUE)])


def card(parent, title):
    outer = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
    tk.Label(outer, text=title, bg=CARD, fg=TEXT, font=(F, 11, "bold")).pack(
        anchor="w", padx=14, pady=(10, 6))
    inner = tk.Frame(outer, bg=CARD)
    inner.pack(fill="both", expand=True, padx=14, pady=(0, 12))
    return outer, inner


def lab(parent, text, muted=False):
    return tk.Label(parent, text=text, bg=CARD, fg=MUTED if muted else TEXT,
                    font=(F, 9 if muted else 10), anchor="w", justify="left")


def text_box(parent, height):
    return tk.Text(parent, height=height, width=18, font=(F, 10), relief="flat", bg="white",
                   fg=TEXT, wrap="word", padx=6, pady=5, highlightthickness=1,
                   highlightbackground=BORDER, highlightcolor=BLUE)


# ===================================================================== GUI
class App:
    def __init__(self, root, scale=1.0):
        self.root = root
        self.scale = scale
        root.title("Delivery Notes")
        root.configure(bg=BG)

        self.data = load_data()
        self.current_no = None
        self.items = []
        self.attachments = []
        self.dirty = False

        co, st = self.data["company"], self.data["settings"]
        self.v_co_name = tk.StringVar(value=co.get("name", ""))
        self.v_co_address = tk.StringVar(value=co.get("address", ""))
        self.v_co_phone = tk.StringVar(value=co.get("phone", ""))
        self.v_co_email = tk.StringVar(value=co.get("email", ""))
        self.v_design = tk.StringVar(value=st.get("design", "Modern"))
        self.v_accent = tk.StringVar(value=st.get("accent", "Blue"))
        self.v_footer = tk.StringVar(value=st.get("footer", ""))
        self.v_date = tk.StringVar()
        self.v_customer = tk.StringVar()
        self.v_phone = tk.StringVar()
        self.v_vehicle = tk.StringVar()
        self.v_desc = tk.StringVar()
        self.v_qty = tk.StringVar()
        self.v_unit = tk.StringVar(value="pcs")
        self.v_search = tk.StringVar()
        self.v_search.trace_add("write", lambda *_: self.refresh_list())

        self.build_ui()
        self.new_note()
        self.refresh_list()
        try:
            make_auto_backup()  # one automatic backup per day
        except OSError:
            pass
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------ layout
    def build_ui(self):
        root = self.root

        header = tk.Frame(root, bg=HEADER)
        header.pack(fill="x")
        tk.Label(header, text="Delivery Notes", bg=HEADER, fg="white",
                 font=(F, 16, "bold")).pack(side="left", padx=20, pady=12)
        ttk.Button(header, text="Restore backup", style="Header.TButton",
                   command=self.restore).pack(side="right", padx=(0, 16), pady=10)
        ttk.Button(header, text="Backup everything", style="Header.TButton",
                   command=self.backup).pack(side="right", padx=8, pady=10)

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=14)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=2, minsize=int(340 * self.scale))
        body.rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        right = tk.Frame(body, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")

        nb = ttk.Notebook(left)
        nb.pack(fill="both", expand=True)
        tab_note = tk.Frame(nb, bg=BG)
        tab_design = tk.Frame(nb, bg=BG)
        nb.add(tab_note, text="Delivery note")
        nb.add(tab_design, text="Company and print design")

        self.build_note_tab(tab_note)
        self.build_design_tab(tab_design)

        bar = tk.Frame(left, bg=BG)
        bar.pack(fill="x", pady=(12, 0))
        ttk.Button(bar, text="New note", command=self.new_note).pack(side="left")
        ttk.Button(bar, text="Save", command=self.save_note).pack(side="left", padx=8)
        ttk.Button(bar, text="Print preview", command=self.preview).pack(side="left")
        ttk.Button(bar, text="Save and Print", style="Accent.TButton",
                   command=self.save_and_print).pack(side="left", padx=8)
        ttk.Button(bar, text="Delete note", style="Danger.TButton",
                   command=self.delete_note).pack(side="right")

        self.build_list(right)

    def build_note_tab(self, tab):
        # details
        c1, inner = card(tab, "Delivery details")
        c1.pack(fill="x", pady=(12, 10))
        inner.columnconfigure(1, weight=1, uniform="cols")
        inner.columnconfigure(3, weight=1, uniform="cols")
        self.no_label = tk.Label(inner, text="", bg=CARD, fg=BLUE, font=(F, 11, "bold"))
        self.no_label.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))

        lab(inner, "Date").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Entry(inner, textvariable=self.v_date).grid(row=1, column=1, sticky="ew", padx=(0, 18), pady=4)
        lab(inner, "Customer *").grid(row=1, column=2, sticky="w", padx=(0, 10), pady=4)
        ttk.Entry(inner, textvariable=self.v_customer).grid(row=1, column=3, sticky="ew", pady=4)

        lab(inner, "Customer phone").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=4)
        ttk.Entry(inner, textvariable=self.v_phone).grid(row=2, column=1, sticky="ew", padx=(0, 18), pady=4)
        lab(inner, "Vehicle / driver").grid(row=2, column=2, sticky="w", padx=(0, 10), pady=4)
        ttk.Entry(inner, textvariable=self.v_vehicle).grid(row=2, column=3, sticky="ew", pady=4)

        lab(inner, "Delivery address").grid(row=3, column=0, sticky="nw", padx=(0, 10), pady=4)
        self.address = text_box(inner, 2)
        self.address.grid(row=3, column=1, sticky="ew", padx=(0, 18), pady=4)
        lab(inner, "Notes").grid(row=3, column=2, sticky="nw", padx=(0, 10), pady=4)
        self.notes = text_box(inner, 2)
        self.notes.grid(row=3, column=3, sticky="ew", pady=4)

        # attachments (packed first at the bottom so the items card gets the free space)
        c3, att = card(tab, "Attachments (photos, signed copies, PDFs)")
        c3.pack(fill="x", side="bottom", pady=(10, 0))
        att.columnconfigure(0, weight=1)
        self.att_list = tk.Listbox(att, height=2, font=(F, 10), relief="flat", activestyle="none",
                                   highlightthickness=1, highlightbackground=BORDER,
                                   selectbackground="#dbeafe", selectforeground=TEXT)
        self.att_list.grid(row=0, column=0, rowspan=2, sticky="nsew")
        self.att_list.bind("<Double-1>", lambda e: self.open_attachment())
        ttk.Button(att, text="Attach files...", command=self.attach_files).grid(
            row=0, column=1, padx=(10, 0), sticky="ew")
        btns = tk.Frame(att, bg=CARD)
        btns.grid(row=1, column=1, padx=(10, 0), sticky="ew", pady=(4, 0))
        ttk.Button(btns, text="Open", command=self.open_attachment).pack(side="left")
        ttk.Button(btns, text="Remove", command=self.remove_attachment).pack(side="left", padx=(6, 0))

        # items
        c2, itf = card(tab, "Items *")
        c2.pack(fill="both", expand=True)
        entry_row = tk.Frame(itf, bg=CARD)
        entry_row.pack(fill="x")
        entry_row.columnconfigure(0, weight=1)
        self.desc_entry = ttk.Entry(entry_row, textvariable=self.v_desc)
        self.desc_entry.grid(row=0, column=0, sticky="ew")
        qty_entry = ttk.Entry(entry_row, textvariable=self.v_qty, width=8)
        qty_entry.grid(row=0, column=1, padx=6)
        unit_entry = ttk.Entry(entry_row, textvariable=self.v_unit, width=8)
        unit_entry.grid(row=0, column=2)
        ttk.Button(entry_row, text="Add item", style="Accent.TButton",
                   command=self.add_item).grid(row=0, column=3, padx=(8, 0))
        lab(entry_row, "Description", muted=True).grid(row=1, column=0, sticky="w")
        lab(entry_row, "Qty", muted=True).grid(row=1, column=1)
        lab(entry_row, "Unit", muted=True).grid(row=1, column=2)
        for e in (self.desc_entry, qty_entry, unit_entry):
            e.bind("<Return>", lambda ev: self.add_item())

        item_btns = tk.Frame(itf, bg=CARD)
        item_btns.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(item_btns, text="Edit selected", command=self.edit_item).pack(side="left")
        ttk.Button(item_btns, text="Remove selected", command=self.remove_item).pack(side="left", padx=8)

        table = tk.Frame(itf, bg=CARD)
        table.pack(fill="both", expand=True, pady=(8, 0))
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table, columns=("no", "desc", "qty", "unit"),
                                 show="headings", height=4)
        for col, text, width, anchor in (("no", "#", 44, "center"), ("desc", "Description", 320, "w"),
                                         ("qty", "Qty", 80, "center"), ("unit", "Unit", 80, "center")):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor=anchor, stretch=(col == "desc"))
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<Double-1>", lambda e: self.edit_item())
        self.tree.bind("<Delete>", lambda e: self.remove_item())

    def build_design_tab(self, tab):
        c1, inner = card(tab, "Your company (printed at the top of every note)")
        c1.pack(fill="x", pady=(12, 10))
        inner.columnconfigure(1, weight=1)
        for r, (text, var) in enumerate((("Company name", self.v_co_name), ("Address", self.v_co_address),
                                         ("Phone", self.v_co_phone), ("Email", self.v_co_email))):
            lab(inner, text).grid(row=r, column=0, sticky="w", padx=(0, 12), pady=4)
            ttk.Entry(inner, textvariable=var).grid(row=r, column=1, sticky="ew", pady=4)

        c2, d = card(tab, "Print design")
        c2.pack(fill="x")
        d.columnconfigure(1, weight=1)
        lab(d, "Design").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=4)
        ttk.Combobox(d, textvariable=self.v_design, values=DESIGNS, state="readonly",
                     width=18).grid(row=0, column=1, sticky="w", pady=4)
        lab(d, "Colour").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=4)
        ttk.Combobox(d, textvariable=self.v_accent, values=list(ACCENTS), state="readonly",
                     width=18).grid(row=1, column=1, sticky="w", pady=4)
        lab(d, "Footer text").grid(row=2, column=0, sticky="w", padx=(0, 12), pady=4)
        ttk.Entry(d, textvariable=self.v_footer).grid(row=2, column=1, sticky="ew", pady=4)
        lab(d, "Press 'Print preview' to see exactly how the page will look before printing.",
            muted=True).grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(d, text="Print preview", style="Accent.TButton",
                   command=self.preview).grid(row=4, column=0, columnspan=2, sticky="w", pady=(10, 0))

    def build_list(self, parent):
        c, inner = card(parent, "Saved delivery notes")
        c.pack(fill="both", expand=True)
        ttk.Entry(inner, textvariable=self.v_search).pack(fill="x")
        lab(inner, "Search by number or customer. Double-click a note to open it.",
            muted=True).pack(anchor="w", pady=(3, 8))

        foot = tk.Frame(inner, bg=CARD)
        foot.pack(side="bottom", fill="x", pady=(10, 0))
        self.count_label = lab(foot, "", muted=True)
        self.count_label.pack(anchor="w")
        lab(foot, f"Saved in: {APP_DIR}", muted=True).pack(anchor="w", pady=(2, 6))
        ttk.Button(foot, text="Open data folder", command=self.open_data_folder).pack(anchor="w")

        table = tk.Frame(inner, bg=CARD)
        table.pack(fill="both", expand=True)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.list = ttk.Treeview(table, columns=("no", "date", "customer", "items"), show="headings")
        for col, text, width, anchor in (("no", "No.", 80, "w"), ("date", "Date", 90, "w"),
                                         ("customer", "Customer", 150, "w"), ("items", "Items", 50, "center")):
            self.list.heading(col, text=text)
            self.list.column(col, width=width, anchor=anchor, stretch=(col == "customer"))
        self.list.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(table, orient="vertical", command=self.list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.list.configure(yscrollcommand=sb.set)
        self.list.bind("<Double-1>", lambda e: self.open_selected())
        self.list.bind("<Return>", lambda e: self.open_selected())

    # ------------------------------------------------------------- items
    def refresh_items(self):
        self.tree.delete(*self.tree.get_children())
        for i, it in enumerate(self.items):
            self.tree.insert("", "end", iid=str(i), values=(i + 1, it["desc"], it["qty"], it["unit"]))

    def add_item(self):
        desc, qty = self.v_desc.get().strip(), self.v_qty.get().strip()
        if not desc or not qty:
            messagebox.showwarning("Item", "Please enter a description and a quantity.")
            return False
        self.items.append({"desc": desc, "qty": qty, "unit": self.v_unit.get().strip()})
        self.v_desc.set("")
        self.v_qty.set("")
        self.refresh_items()
        self.desc_entry.focus_set()
        return True

    def flush_pending_item(self):
        if self.v_desc.get().strip() and self.v_qty.get().strip():
            self.add_item()  # an item was typed but "Add item" was not pressed

    def selected_item_index(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def edit_item(self):
        idx = self.selected_item_index()
        if idx is None:
            return
        item = self.items.pop(idx)
        self.v_desc.set(item["desc"])
        self.v_qty.set(item["qty"])
        self.v_unit.set(item["unit"])
        self.refresh_items()
        self.desc_entry.focus_set()

    def remove_item(self):
        idx = self.selected_item_index()
        if idx is not None:
            del self.items[idx]
            self.refresh_items()

    # ------------------------------------------------------- attachments
    def attach_no(self):
        return self.current_no if self.current_no is not None else self.data["next_no"]

    def refresh_attachments(self):
        self.att_list.delete(0, "end")
        for name in self.attachments:
            self.att_list.insert("end", name)

    def commit_attachments(self):
        """For an already-saved note, remember attachment changes straight away."""
        if self.current_no is None:
            return
        for n in self.data["notes"]:
            if n["no"] == self.current_no:
                n["attachments"] = list(self.attachments)
        try:
            save_data(self.data)
        except OSError:
            pass

    def attach_files(self):
        paths = filedialog.askopenfilenames(title="Choose files to attach")
        if not paths:
            return
        folder = attach_folder(self.attach_no())
        try:
            folder.mkdir(parents=True, exist_ok=True)
            for p in paths:
                src = Path(p)
                dest = unique_path(folder, src.name)
                shutil.copy2(src, dest)
                self.attachments.append(dest.name)
        except OSError as err:
            messagebox.showerror("Attach files", str(err))
        self.refresh_attachments()
        self.commit_attachments()
        self.dirty = True

    def selected_attachment(self):
        sel = self.att_list.curselection()
        return self.attachments[sel[0]] if sel else None

    def open_attachment(self):
        name = self.selected_attachment()
        if name:
            open_path(attach_folder(self.attach_no()) / name)

    def remove_attachment(self):
        name = self.selected_attachment()
        if not name:
            return
        if not messagebox.askyesno("Remove attachment", f"Remove '{name}' from this note?"):
            return
        try:
            (attach_folder(self.attach_no()) / name).unlink()
        except OSError:
            pass
        self.attachments.remove(name)
        self.refresh_attachments()
        self.commit_attachments()
        self.dirty = True

    # ------------------------------------------------------------- notes
    def update_no_label(self):
        if self.current_no is None:
            self.no_label.config(text=f"New note  {note_label(self.data['next_no'])}")
        else:
            self.no_label.config(text=f"Editing  {note_label(self.current_no)}")

    def new_note(self):
        self.current_no = None
        self.items = []
        self.attachments = []
        self.v_date.set(date.today().strftime("%d/%m/%Y"))
        for v in (self.v_customer, self.v_phone, self.v_vehicle, self.v_desc, self.v_qty):
            v.set("")
        self.v_unit.set("pcs")
        self.address.delete("1.0", "end")
        self.notes.delete("1.0", "end")
        self.refresh_items()
        self.refresh_attachments()
        self.update_no_label()

    def load_note(self, note):
        self.current_no = note["no"]
        self.items = [dict(i) for i in note["items"]]
        self.attachments = list(note.get("attachments", []))
        self.v_date.set(note.get("date", ""))
        self.v_customer.set(note.get("customer", ""))
        self.v_phone.set(note.get("phone", ""))
        self.v_vehicle.set(note.get("vehicle", ""))
        self.address.delete("1.0", "end")
        self.address.insert("1.0", note.get("address", ""))
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", note.get("notes", ""))
        self.refresh_items()
        self.refresh_attachments()
        self.update_no_label()

    def open_selected(self):
        sel = self.list.selection()
        if not sel:
            return
        no = int(sel[0])
        for note in self.data["notes"]:
            if note["no"] == no:
                self.load_note(note)
                return

    def refresh_list(self):
        if not hasattr(self, "list"):
            return
        query = self.v_search.get().strip().lower()
        self.list.delete(*self.list.get_children())
        shown = 0
        for note in sorted(self.data["notes"], key=lambda n: n["no"], reverse=True):
            label = note_label(note["no"])
            if query and query not in label.lower() and query not in note["customer"].lower():
                continue
            self.list.insert("", "end", iid=str(note["no"]),
                             values=(label, note["date"], note["customer"], len(note["items"])))
            shown += 1
        total = len(self.data["notes"])
        self.count_label.config(text=f"{shown} of {total} notes" if query else f"{total} notes")

    def collect_note(self):
        return {
            "no": self.attach_no(),
            "date": self.v_date.get().strip(),
            "customer": self.v_customer.get().strip(),
            "phone": self.v_phone.get().strip(),
            "address": self.address.get("1.0", "end").strip(),
            "vehicle": self.v_vehicle.get().strip(),
            "notes": self.notes.get("1.0", "end").strip(),
            "items": [dict(i) for i in self.items],
            "attachments": list(self.attachments),
        }

    def sync_settings(self):
        self.data["company"] = {
            "name": self.v_co_name.get().strip(),
            "address": self.v_co_address.get().strip(),
            "phone": self.v_co_phone.get().strip(),
            "email": self.v_co_email.get().strip(),
        }
        self.data["settings"] = {
            "design": self.v_design.get(),
            "accent": self.v_accent.get(),
            "footer": self.v_footer.get().strip(),
        }

    def persist(self):
        self.sync_settings()
        try:
            save_data(self.data)
        except OSError:
            pass

    def save_note(self):
        self.flush_pending_item()
        note = self.collect_note()
        if not note["customer"]:
            messagebox.showwarning("Missing customer", "Please enter the customer name.")
            return None
        if not note["items"]:
            messagebox.showwarning("No items", "Please add at least one item.")
            return None

        self.sync_settings()
        if self.current_no is None:
            self.data["notes"].append(note)
            self.data["next_no"] = note["no"] + 1
        else:
            self.data["notes"] = [note if n["no"] == note["no"] else n for n in self.data["notes"]]
        try:
            save_data(self.data)
        except OSError as err:
            messagebox.showerror("Could not save", str(err))
            return None
        self.current_no = note["no"]
        self.dirty = True
        self.update_no_label()
        self.refresh_list()
        return note

    def preview(self):
        self.flush_pending_item()
        self.sync_settings()
        note = self.collect_note()
        try:
            path = write_html(self.data["company"], note, self.data["settings"], preview=True)
            webbrowser.open(path.as_uri())
        except Exception as err:  # noqa: BLE001
            messagebox.showerror("Print preview", str(err))

    def save_and_print(self):
        note = self.save_note()
        if note is None:
            return
        try:
            path = write_html(self.data["company"], note, self.data["settings"], autoprint=True)
            webbrowser.open(path.as_uri())
        except Exception as err:  # noqa: BLE001
            messagebox.showerror("Print error", str(err))

    def delete_note(self):
        if self.current_no is None:
            messagebox.showinfo("Delete", "Open a saved note first (double-click it in the list).")
            return
        label = note_label(self.current_no)
        if not messagebox.askyesno("Delete note",
                                   f"Delete {label} and its attachments? This cannot be undone.\n\n"
                                   "Tip: use 'Backup everything' first if you are not sure."):
            return
        no = self.current_no
        self.data["notes"] = [n for n in self.data["notes"] if n["no"] != no]
        try:
            save_data(self.data)
        except OSError as err:
            messagebox.showerror("Could not save", str(err))
        shutil.rmtree(attach_folder(no), ignore_errors=True)
        self.dirty = True
        self.new_note()
        self.refresh_list()

    # ----------------------------------------------------------- backup
    def backup(self):
        self.persist()
        path = filedialog.asksaveasfilename(
            title="Save backup", defaultextension=".zip",
            initialfile=f"DeliveryNotes_backup_{date.today():%Y%m%d}.zip",
            filetypes=[("Backup file (zip)", "*.zip")])
        if not path:
            return
        try:
            make_backup(path)
        except OSError as err:
            messagebox.showerror("Backup", str(err))
            return
        messagebox.showinfo("Backup saved",
                            f"Everything was saved to:\n{path}\n\n"
                            "It contains all notes, company details, print settings and attachments.\n"
                            "Keep a copy on a USB drive or cloud folder.")

    def restore(self):
        path = filedialog.askopenfilename(title="Choose a backup file",
                                          filetypes=[("Backup file (zip)", "*.zip")])
        if not path:
            return
        if not messagebox.askyesno("Restore backup",
                                   "This replaces the notes and settings in the app with the ones "
                                   "in the backup.\nA safety copy of your current data is made first.\n\n"
                                   "Continue?"):
            return
        self.persist()
        try:
            restore_backup(path)
        except (OSError, ValueError, zipfile.BadZipFile) as err:
            messagebox.showerror("Restore", str(err))
            return
        self.data = load_data()
        co, st = self.data["company"], self.data["settings"]
        self.v_co_name.set(co.get("name", ""))
        self.v_co_address.set(co.get("address", ""))
        self.v_co_phone.set(co.get("phone", ""))
        self.v_co_email.set(co.get("email", ""))
        self.v_design.set(st.get("design", "Modern"))
        self.v_accent.set(st.get("accent", "Blue"))
        self.v_footer.set(st.get("footer", ""))
        self.new_note()
        self.refresh_list()
        messagebox.showinfo("Restore", f"Backup restored. {len(self.data['notes'])} notes loaded.")

    def open_data_folder(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        open_path(APP_DIR)

    def on_close(self):
        self.persist()
        if self.dirty:
            try:
                make_auto_backup(force=True)
            except OSError:
                pass
        self.root.destroy()


def enable_dpi_awareness():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on Windows
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    enable_dpi_awareness()
    root = tk.Tk()
    scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
    setup_style(root, scale)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    w, h = min(int(1260 * scale), sw - 40), min(int(860 * scale), sh - 90)
    root.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")
    root.minsize(min(int(1050 * scale), w), min(int(660 * scale), h))
    App(root, scale)
    root.mainloop()
