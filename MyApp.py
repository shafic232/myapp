import tkinter as tk
from tkinter import messagebox

FONT = "Nirmala UI"  # Windows font that supports Malayalam

root = tk.Tk()
root.title("എന്റെ പിസി സോഫ്റ്റ്‌വെയർ")
root.geometry("440x340")
root.resizable(False, False)

title = tk.Label(root, text="എന്റെ പിസി സോഫ്റ്റ്‌വെയർ", font=(FONT, 18, "bold"))
title.pack(pady=15)

tk.Label(root, text="നിങ്ങളുടെ പേര് ടൈപ്പ് ചെയ്യുക:", font=(FONT, 12)).pack()
name_entry = tk.Entry(root, font=(FONT, 12), width=25)
name_entry.pack(pady=5)

result = tk.Label(root, text="", font=(FONT, 13), fg="#0a6")
result.pack(pady=15)

def say_hello():
    name = name_entry.get().strip()
    if not name:
        messagebox.showwarning("പേര് ഇല്ല", "ദയവായി ആദ്യം നിങ്ങളുടെ പേര് ടൈപ്പ് ചെയ്യുക.")
        return
    result.config(text=f"നമസ്കാരം, {name}!")

def clear():
    name_entry.delete(0, tk.END)
    result.config(text="")

tk.Button(root, text="നമസ്കാരം പറയുക", font=(FONT, 12), width=16, command=say_hello).pack(pady=4)
tk.Button(root, text="മായ്ക്കുക", font=(FONT, 12), width=16, command=clear).pack(pady=4)
tk.Button(root, text="പുറത്തുകടക്കുക", font=(FONT, 12), width=16, command=root.destroy).pack(pady=4)

root.mainloop()
