"""Burrow Splitter launcher: the thing you double-click after installing.

First run: a small window sets everything up (about 3 GB, 5 to 15 minutes, once). After that it opens the Burrow
Splitter window straight away. Headless use for tests: `burrow_launcher.py --no-gui [--setup-only]`.
"""
import sys
import threading
import traceback

import bootstrap as b

BG, SEL, INK, MUTED, ACCENT, BAD = "#1c1512", "#302922", "#f6ead8", "#c2b19b", "#e0a35a", "#ef8a7f"  # the look Burrow in ui/burrow-ui
READ, FONT = "Georgia", "Verdana"  # Tk can't load the app's own typefaces: these are what the look falls back to


def run_console(setup_only: bool) -> int:
    data, app = b.data_dir(), b.app_dir()
    py = b.setup(data, app, lambda m: print(m, flush=True))
    if setup_only:
        print("ready:", py)
        return 0
    return b.launch(data, app, py).wait()


def run_window() -> int:
    import tkinter as tk
    from tkinter import ttk

    data, app = b.data_dir(), b.app_dir()
    if b.is_ready(data, app):  # nothing to set up: no launcher window at all
        b.launch(data, app, b.venv_python(data, gui=True))
        return 0

    root = tk.Tk()
    root.title(b.APP)
    root.configure(bg=BG)
    root.geometry("580x290")
    root.resizable(False, False)
    tk.Label(root, text="Setting up Burrow Splitter", bg=BG, fg=INK, font=(READ, 17)).pack(anchor="w", padx=24, pady=(22, 2))
    tk.Label(root, text="This happens once. It downloads about 3 GB, so it can take 5 to 15 minutes.", bg=BG, fg=INK, font=(FONT, 9)).pack(anchor="w", padx=24)
    tk.Label(root, text="You can leave this window open and do something else.", bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", padx=24)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Burrow.Horizontal.TProgressbar", troughcolor=SEL, background=ACCENT, bordercolor=SEL, lightcolor=ACCENT, darkcolor=ACCENT)
    bar = ttk.Progressbar(root, mode="indeterminate", length=530, style="Burrow.Horizontal.TProgressbar")
    bar.pack(padx=24, pady=(18, 8))
    bar.start(14)
    status = tk.StringVar(value="Starting...")
    line = tk.Frame(root, bg=BG)
    line.pack(anchor="w", padx=24)
    stopped = tk.Label(line, text="\u25c6", bg=BG, fg=BAD, font=(FONT, 9))  # the same mark as a failed song has
    words = tk.Label(line, textvariable=status, bg=BG, fg=INK, font=(FONT, 9), anchor="w", justify="left", wraplength=510)
    words.pack(side="left")
    detail = tk.StringVar(value="")
    tk.Label(root, textvariable=detail, bg=BG, fg=MUTED, font=(FONT, 8), anchor="w", justify="left", wraplength=532).pack(anchor="w", padx=24, pady=(4, 0))
    btn = tk.Button(root, text="Try again", bg=ACCENT, fg="#24160a", font=(FONT, 9, "bold"), relief="flat", padx=14, pady=4)
    result = {}

    def say(msg: str):
        short = msg if len(msg) < 110 else msg[:107] + "..."
        if msg.endswith("...") or msg.startswith(("Getting", "Installing", "Downloading")):
            root.after(0, status.set, msg)
        else:
            root.after(0, detail.set, short)

    def work():
        try:
            py = b.setup(data, app, say)
            b.launch(data, app, py)
            root.after(0, root.destroy)
        except Exception as e:  # shown in the window; the full output is in setup.log
            result["err"] = e
            msg = str(e) if isinstance(e, RuntimeError) else "".join(traceback.format_exception_only(type(e), e)).strip()

            def fail():
                bar.stop()
                stopped.pack(side="left", anchor="n", padx=(0, 6), before=words)
                status.set("Setup didn't finish. Check your internet connection and press Try again.")
                detail.set(msg[-600:] + "\n\nDetails: " + str(data / "setup.log"))
                btn.pack(anchor="w", padx=24, pady=10)
            root.after(0, fail)

    def again():
        btn.pack_forget()
        stopped.pack_forget()
        bar.start(14)
        status.set("Starting...")
        detail.set("")
        threading.Thread(target=work, daemon=True).start()

    btn.configure(command=again)
    threading.Thread(target=work, daemon=True).start()
    root.mainloop()
    return 0


if __name__ == "__main__":
    if "--no-gui" in sys.argv:
        sys.exit(run_console("--setup-only" in sys.argv))
    try:
        sys.exit(run_window())
    except ImportError:  # no Tk on this machine: fall back to text
        sys.exit(run_console(False))
