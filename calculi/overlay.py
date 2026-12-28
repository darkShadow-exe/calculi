import tkinter as tk

HOLD_MS = 1200


def toast(text, color="#5fd7ff"):
    root = tk.Tk()
    root.withdraw()  # hidden root, only the overlay shows
    top = tk.Toplevel(root)
    top.overrideredirect(True)
    top.attributes("-topmost", True)

    lbl = tk.Label(top, text=text, font=("monospace", 22, "bold"), fg=color,
                   bg="#1e1e2e", padx=24, pady=12)
    lbl.pack()
    top.update_idletasks()
    x = (top.winfo_screenwidth() - top.winfo_width()) // 2
    top.geometry(f"+{x}+80")

    # alpha fade glitched on this compositor (lingering empty window), so
    # just hold and destroy
    top.after(HOLD_MS, root.destroy)
    return root


if __name__ == "__main__":
    toast("test ∫ alpha")
    tk.mainloop()
