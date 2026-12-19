import ast
import operator
import tkinter as tk

FONT = "Nirmala UI"  # Windows font that supports Malayalam

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def safe_eval(expr):
    """Calculate a math expression safely (numbers and + - * / only)."""
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.operand))
        raise ValueError("bad expression")
    return ev(ast.parse(expr, mode="eval"))


def format_result(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, float):
        return f"{value:.10g}"
    return str(value)


class Calculator:
    def __init__(self, root):
        self.root = root
        root.title("കാൽക്കുലേറ്റർ")
        root.geometry("340x470")
        root.resizable(False, False)
        root.configure(bg="#f3f3f3")

        self.expr = ""
        self.just_done = False

        self.history = tk.Label(root, text="", font=(FONT, 11), anchor="e",
                                bg="#f3f3f3", fg="#777")
        self.history.pack(fill="x", padx=14, pady=(12, 0))

        self.display = tk.Label(root, text="0", font=(FONT, 28, "bold"), anchor="e",
                                bg="#f3f3f3", fg="#111")
        self.display.pack(fill="x", padx=14, pady=(0, 10))

        frame = tk.Frame(root, bg="#f3f3f3")
        frame.pack(expand=True, fill="both", padx=10, pady=(0, 10))

        layout = [
            ["C", "⌫", "(", ")"],
            ["7", "8", "9", "÷"],
            ["4", "5", "6", "×"],
            ["1", "2", "3", "−"],
            ["0", ".", "=", "+"],
        ]
        for r, row in enumerate(layout):
            frame.rowconfigure(r, weight=1)
            for c, key in enumerate(row):
                frame.columnconfigure(c, weight=1)
                if key == "=":
                    bg, fg = "#0a7d4f", "white"
                elif key in "÷×−+":
                    bg, fg = "#dfe8f5", "#111"
                elif key in ("C", "⌫", "(", ")"):
                    bg, fg = "#e6e6e6", "#111"
                else:
                    bg, fg = "white", "#111"
                tk.Button(frame, text=key, font=(FONT, 16), bg=bg, fg=fg,
                          relief="flat", bd=0, activebackground="#cfd8e6",
                          command=lambda k=key: self.press(k)
                          ).grid(row=r, column=c, sticky="nsew", padx=3, pady=3)

        root.bind("<Key>", self.on_key)

    def refresh(self):
        self.display.config(text=self.expr if self.expr else "0")

    def press(self, key):
        if key == "C":
            self.expr = ""
            self.history.config(text="")
            self.just_done = False
        elif key == "⌫":
            self.expr = self.expr[:-1]
        elif key == "=":
            self.calculate()
            return
        else:
            if self.just_done and key not in "÷×−+":
                self.expr = ""
            self.just_done = False
            self.expr += key
        self.refresh()

    def calculate(self):
        if not self.expr:
            return
        text = self.expr.replace("×", "*").replace("÷", "/").replace("−", "-")
        try:
            result = format_result(safe_eval(text))
        except ZeroDivisionError:
            self.history.config(text=self.expr + " =")
            self.expr = ""
            self.display.config(text="പൂജ്യം കൊണ്ട് ഹരിക്കാനാവില്ല", font=(FONT, 13, "bold"))
            return
        except Exception:
            self.history.config(text=self.expr + " =")
            self.expr = ""
            self.display.config(text="പിശക്", font=(FONT, 28, "bold"))
            return
        self.display.config(font=(FONT, 28, "bold"))
        self.history.config(text=self.expr + " =")
        self.expr = result
        self.just_done = True
        self.refresh()

    def on_key(self, event):
        self.display.config(font=(FONT, 28, "bold"))
        ch = event.char
        if event.keysym in ("Return", "KP_Enter") or ch == "=":
            self.press("=")
        elif event.keysym == "BackSpace":
            self.press("⌫")
        elif event.keysym == "Escape":
            self.press("C")
        elif ch and ch in "0123456789.()+":
            self.press(ch)
        elif ch == "-":
            self.press("−")
        elif ch in ("*", "x"):
            self.press("×")
        elif ch == "/":
            self.press("÷")


if __name__ == "__main__":
    root = tk.Tk()
    Calculator(root)
    root.mainloop()
