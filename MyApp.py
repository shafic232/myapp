import html
import json
import tempfile
import tkinter as tk
import webbrowser
from datetime import date
from pathlib import Path
from tkinter import messagebox, ttk

APP_DIR = Path.home() / "Documents" / "DeliveryNotes"
DATA_FILE = APP_DIR / "data.json"


# ---------------------------------------------------------------- storage
def default_data():
    return {
        "company": {"name": "", "address": "", "phone": ""},
        "next_no": 1,
        "notes": [],
    }


def load_data():
    data = default_data()
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            saved = json.load(f)
        data.update({k: saved[k] for k in data if k in saved})
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    return data


def save_data(data):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(DATA_FILE)


def note_label(no):
    return f"DN-{int(no):04d}"


# ------------------------------------------------------------ print page
CSS = """
@page { size: A4; margin: 12mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; color: #111; margin: 0; font-size: 13px; }
.head { display: flex; justify-content: space-between; align-items: flex-start;
        border-bottom: 3px solid #111; padding-bottom: 10px; }
.co h1 { margin: 0 0 4px; font-size: 22px; }
.title { text-align: right; }
.title h2 { margin: 0 0 6px; font-size: 24px; letter-spacing: 2px; }
.meta { border-collapse: collapse; margin-left: auto; }
.meta th { text-align: left; padding: 2px 10px 2px 0; color: #555; font-weight: 600; }
.meta td { padding: 2px 0; font-weight: 700; }
.info { display: flex; gap: 20px; margin: 16px 0; }
.box { flex: 1; border: 1px solid #999; border-radius: 4px; padding: 8px 10px; min-height: 80px; }
.box h3 { margin: 0 0 6px; font-size: 11px; text-transform: uppercase; color: #555; letter-spacing: 1px; }
table.items { width: 100%; border-collapse: collapse; }
table.items th { background: #eee; border: 1px solid #777; padding: 6px 8px; text-align: left; }
table.items td { border: 1px solid #777; padding: 7px 8px; height: 28px; }
.c { text-align: center; }
.w-no { width: 44px; }
.w-q { width: 90px; }
.w-u { width: 90px; }
.notes { margin-top: 14px; border: 1px solid #999; border-radius: 4px; padding: 8px 10px; min-height: 50px; }
.notes h3 { margin: 0 0 6px; font-size: 11px; text-transform: uppercase; color: #555; letter-spacing: 1px; }
.sign { display: flex; gap: 20px; margin-top: 46px; }
.sign div { flex: 1; border-top: 1px solid #111; padding-top: 6px; text-align: center;
            font-size: 12px; color: #333; }
@media print { body { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
"""


def esc(text):
    return html.escape(str(text or "")).replace("\n", "<br>")


def build_html(company, note):
    rows = []
    for i, item in enumerate(note["items"], 1):
        rows.append(
            f"<tr><td class='c'>{i}</td><td>{esc(item['desc'])}</td>"
            f"<td class='c'>{esc(item['qty'])}</td><td class='c'>{esc(item['unit'])}</td></tr>"
        )
    for _ in range(len(rows), 10):  # blank lines so the paper looks like a form
        rows.append("<tr><td class='c'>&nbsp;</td><td></td><td></td><td></td></tr>")

    co_lines = ""
    if company.get("address"):
        co_lines += f"<div>{esc(company['address'])}</div>"
    if company.get("phone"):
        co_lines += f"<div>Tel: {esc(company['phone'])}</div>"

    to_lines = f"<b>{esc(note['customer'])}</b>"
    if note.get("address"):
        to_lines += f"<br>{esc(note['address'])}"
    if note.get("phone"):
        to_lines += f"<br>Tel: {esc(note['phone'])}"

    notes_box = ""
    if note.get("notes"):
        notes_box = f"<div class='notes'><h3>Notes</h3>{esc(note['notes'])}</div>"

    vehicle_box = ""
    if note.get("vehicle"):
        vehicle_box = f"<div class='box'><h3>Vehicle / Driver</h3>{esc(note['vehicle'])}</div>"

    label = note_label(note["no"])
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>Delivery Note {label}</title><style>{CSS}</style></head><body>"
        "<div class='head'>"
        f"<div class='co'><h1>{esc(company.get('name'))}</h1>{co_lines}</div>"
        "<div class='title'><h2>DELIVERY NOTE</h2><table class='meta'>"
        f"<tr><th>No.</th><td>{label}</td></tr>"
        f"<tr><th>Date</th><td>{esc(note['date'])}</td></tr></table></div></div>"
        "<div class='info'>"
        f"<div class='box'><h3>Deliver to</h3>{to_lines}</div>{vehicle_box}</div>"
        "<table class='items'><tr><th class='c w-no'>No.</th><th>Description</th>"
        "<th class='c w-q'>Quantity</th><th class='c w-u'>Unit</th></tr>"
        + "".join(rows)
        + "</table>"
        + notes_box
        + "<div class='sign'><div>Delivered by</div><div>Received by (name and signature)</div>"
        "<div>Date received</div></div>"
        "<script>window.onload = function () { window.print(); };</script>"
        "</body></html>"
    )


def print_note(company, note):
    path = Path(tempfile.gettempdir()) / f"delivery_note_{note_label(note['no'])}.html"
    path.write_text(build_html(company, note), encoding="utf-8")
    webbrowser.open(path.as_uri())
    return path


# -------------------------------------------------------------------- GUI
def field(parent, label, row, var, width=36):
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
    entry = ttk.Entry(parent, textvariable=var, width=width)
    entry.grid(row=row, column=1, sticky="ew", pady=3)
    return entry


class App:
    def __init__(self, root):
        self.root = root
        root.title("Delivery Note Maker")
        root.geometry("1140x780")
        root.minsize(1000, 740)

        self.data = load_data()
        self.current_no = None
        self.items = []

        self.v_co_name = tk.StringVar(value=self.data["company"].get("name", ""))
        self.v_co_phone = tk.StringVar(value=self.data["company"].get("phone", ""))
        self.v_co_address = tk.StringVar(value=self.data["company"].get("address", ""))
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
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---- layout
    def build_ui(self):
        root = self.root
        root.columnconfigure(0, weight=3)
        root.columnconfigure(1, weight=2)
        root.rowconfigure(0, weight=1)

        left = ttk.Frame(root, padding=10)
        left.grid(row=0, column=0, sticky="nsew")
        left.columnconfigure(0, weight=1)
        left.rowconfigure(2, weight=1)

        # company
        co = ttk.LabelFrame(left, text="Your company (printed at the top)", padding=8)
        co.grid(row=0, column=0, sticky="ew")
        co.columnconfigure(1, weight=1)
        field(co, "Company name", 0, self.v_co_name)
        field(co, "Address", 1, self.v_co_address)
        field(co, "Phone", 2, self.v_co_phone)

        # note details
        nf = ttk.LabelFrame(left, text="Delivery note", padding=8)
        nf.grid(row=1, column=0, sticky="ew", pady=8)
        nf.columnconfigure(1, weight=1)
        self.no_label = ttk.Label(nf, text="", font=("Segoe UI", 11, "bold"))
        self.no_label.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        field(nf, "Date", 1, self.v_date, width=18)
        field(nf, "Customer *", 2, self.v_customer)
        field(nf, "Customer phone", 3, self.v_phone)
        ttk.Label(nf, text="Delivery address").grid(row=4, column=0, sticky="nw", pady=3)
        self.address = tk.Text(nf, height=3, width=36, font=("Segoe UI", 10))
        self.address.grid(row=4, column=1, sticky="ew", pady=3)
        field(nf, "Vehicle / driver", 5, self.v_vehicle)
        ttk.Label(nf, text="Notes").grid(row=6, column=0, sticky="nw", pady=3)
        self.notes = tk.Text(nf, height=2, width=36, font=("Segoe UI", 10))
        self.notes.grid(row=6, column=1, sticky="ew", pady=3)

        # items
        itf = ttk.LabelFrame(left, text="Items *", padding=8)
        itf.grid(row=2, column=0, sticky="nsew")
        itf.columnconfigure(0, weight=1)
        itf.rowconfigure(1, weight=1)

        entry_row = ttk.Frame(itf)
        entry_row.grid(row=0, column=0, columnspan=2, sticky="ew")
        entry_row.columnconfigure(0, weight=1)
        self.desc_entry = ttk.Entry(entry_row, textvariable=self.v_desc)
        self.desc_entry.grid(row=0, column=0, sticky="ew")
        ttk.Entry(entry_row, textvariable=self.v_qty, width=8).grid(row=0, column=1, padx=4)
        ttk.Entry(entry_row, textvariable=self.v_unit, width=8).grid(row=0, column=2)
        ttk.Button(entry_row, text="Add item", command=self.add_item).grid(row=0, column=3, padx=(6, 0))
        ttk.Label(entry_row, text="Description").grid(row=1, column=0, sticky="w")
        ttk.Label(entry_row, text="Qty").grid(row=1, column=1)
        ttk.Label(entry_row, text="Unit").grid(row=1, column=2)
        for w in entry_row.winfo_children():
            if isinstance(w, ttk.Entry):
                w.bind("<Return>", lambda e: self.add_item())

        self.tree = ttk.Treeview(itf, columns=("no", "desc", "qty", "unit"),
                                 show="headings", height=6)
        for col, text, width in (("no", "#", 40), ("desc", "Description", 300),
                                 ("qty", "Qty", 70), ("unit", "Unit", 70)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w" if col == "desc" else "center")
        self.tree.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        sb = ttk.Scrollbar(itf, orient="vertical", command=self.tree.yview)
        sb.grid(row=1, column=1, sticky="ns", pady=(6, 0))
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<Double-1>", lambda e: self.edit_item())
        self.tree.bind("<Delete>", lambda e: self.remove_item())

        item_btns = ttk.Frame(itf)
        item_btns.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(item_btns, text="Edit selected", command=self.edit_item).pack(side="left")
        ttk.Button(item_btns, text="Remove selected", command=self.remove_item).pack(side="left", padx=6)

        # buttons
        bar = ttk.Frame(left)
        bar.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(bar, text="New note", command=self.new_note).pack(side="left")
        ttk.Button(bar, text="Save", command=self.save_note).pack(side="left", padx=6)
        ttk.Button(bar, text="Save and Print", command=self.save_and_print).pack(side="left")
        ttk.Button(bar, text="Delete note", command=self.delete_note).pack(side="right")

        # saved notes
        right = ttk.LabelFrame(root, text="Saved delivery notes", padding=8)
        right.grid(row=0, column=1, sticky="nsew", padx=(0, 10), pady=10)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)
        ttk.Entry(right, textvariable=self.v_search).grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(right, text="Search by number or customer. Double-click a note to open it.",
                  foreground="#666").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 6))
        self.list = ttk.Treeview(right, columns=("no", "date", "customer"), show="headings")
        for col, text, width in (("no", "No.", 80), ("date", "Date", 90), ("customer", "Customer", 180)):
            self.list.heading(col, text=text)
            self.list.column(col, width=width, anchor="w")
        self.list.grid(row=2, column=0, sticky="nsew")
        lsb = ttk.Scrollbar(right, orient="vertical", command=self.list.yview)
        lsb.grid(row=2, column=1, sticky="ns")
        self.list.configure(yscrollcommand=lsb.set)
        self.list.bind("<Double-1>", lambda e: self.open_selected())
        self.list.bind("<Return>", lambda e: self.open_selected())
        ttk.Label(right, text=f"Data is saved in:\n{DATA_FILE}", foreground="#666",
                  wraplength=360, justify="left").grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))

    # ---- items
    def refresh_items(self):
        self.tree.delete(*self.tree.get_children())
        for i, it in enumerate(self.items, 1):
            self.tree.insert("", "end", iid=str(i - 1), values=(i, it["desc"], it["qty"], it["unit"]))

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

    # ---- notes
    def update_no_label(self):
        if self.current_no is None:
            self.no_label.config(text=f"New note: {note_label(self.data['next_no'])}")
        else:
            self.no_label.config(text=f"Editing: {note_label(self.current_no)}")

    def new_note(self):
        self.current_no = None
        self.items = []
        self.v_date.set(date.today().strftime("%d/%m/%Y"))
        for v in (self.v_customer, self.v_phone, self.v_vehicle, self.v_desc, self.v_qty):
            v.set("")
        self.v_unit.set("pcs")
        self.address.delete("1.0", "end")
        self.notes.delete("1.0", "end")
        self.refresh_items()
        self.update_no_label()

    def load_note(self, note):
        self.current_no = note["no"]
        self.items = [dict(i) for i in note["items"]]
        self.v_date.set(note.get("date", ""))
        self.v_customer.set(note.get("customer", ""))
        self.v_phone.set(note.get("phone", ""))
        self.v_vehicle.set(note.get("vehicle", ""))
        self.address.delete("1.0", "end")
        self.address.insert("1.0", note.get("address", ""))
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", note.get("notes", ""))
        self.refresh_items()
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
        for note in sorted(self.data["notes"], key=lambda n: n["no"], reverse=True):
            label = note_label(note["no"])
            if query and query not in label.lower() and query not in note["customer"].lower():
                continue
            self.list.insert("", "end", iid=str(note["no"]),
                             values=(label, note.get("date", ""), note["customer"]))

    def save_company(self):
        self.data["company"] = {
            "name": self.v_co_name.get().strip(),
            "address": self.v_co_address.get().strip(),
            "phone": self.v_co_phone.get().strip(),
        }

    def save_note(self):
        if self.v_desc.get().strip() and self.v_qty.get().strip():
            self.add_item()  # item typed but not added yet
        customer = self.v_customer.get().strip()
        if not customer:
            messagebox.showwarning("Missing customer", "Please enter the customer name.")
            return None
        if not self.items:
            messagebox.showwarning("No items", "Please add at least one item.")
            return None

        note = {
            "date": self.v_date.get().strip(),
            "customer": customer,
            "phone": self.v_phone.get().strip(),
            "address": self.address.get("1.0", "end").strip(),
            "vehicle": self.v_vehicle.get().strip(),
            "notes": self.notes.get("1.0", "end").strip(),
            "items": [dict(i) for i in self.items],
        }
        self.save_company()
        is_new = self.current_no is None
        if is_new:
            note["no"] = self.data["next_no"]
            self.data["notes"].append(note)
            self.data["next_no"] += 1
        else:
            note["no"] = self.current_no
            self.data["notes"] = [note if n["no"] == note["no"] else n for n in self.data["notes"]]
        try:
            save_data(self.data)
        except OSError as err:
            messagebox.showerror("Could not save", str(err))
            return None
        self.current_no = note["no"]
        self.update_no_label()
        self.refresh_list()
        return note

    def save_and_print(self):
        note = self.save_note()
        if note is None:
            return
        try:
            print_note(self.data["company"], note)
        except Exception as err:  # noqa: BLE001
            messagebox.showerror("Print error", str(err))

    def delete_note(self):
        if self.current_no is None:
            messagebox.showinfo("Delete", "Open a saved note first (double-click it in the list).")
            return
        label = note_label(self.current_no)
        if not messagebox.askyesno("Delete note", f"Delete {label}? This cannot be undone."):
            return
        self.data["notes"] = [n for n in self.data["notes"] if n["no"] != self.current_no]
        try:
            save_data(self.data)
        except OSError as err:
            messagebox.showerror("Could not save", str(err))
        self.new_note()
        self.refresh_list()

    def on_close(self):
        self.save_company()
        try:
            save_data(self.data)
        except OSError:
            pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
