"""The window and the icon by the clock. pythonw -m pc"""
import ctypes
import os
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

from .engine import HOME, KEYS, LOG, ROOT, Engine, Vault

PAPER, CARD, INK, SOFT, LINE, GREEN, RED, OFF = "#F4F4F1", "#FBFBF9", "#262826", "#62645F", "#DEDED8", "#365F49", "#8E4436", "#B9BAB3"
PORT = 47811
START = r"Software\Microsoft\Windows\CurrentVersion\Run"


def starts_with_windows(want=None):
    """Reads or sets whether Windows starts this program when you sign in."""
    if os.name != "nt":
        return False
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, START, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        if want is True:
            winreg.SetValueEx(k, "Skud", 0, winreg.REG_SZ, f'"{Path(sys.executable).with_name("pythonw.exe")}" "{ROOT / "pc" / "start.pyw"}" --quiet')
        elif want is False:
            try:
                winreg.DeleteValue(k, "Skud")
            except FileNotFoundError:
                pass
        try:
            return bool(winreg.QueryValueEx(k, "Skud"))
        except FileNotFoundError:
            return False


def ago(t):
    if not t:
        return "not yet"
    m = int((time.time() - t) / 60)
    return "just now" if m < 1 else f"{m} min ago" if m < 60 else f"{m // 60} h ago" if m < 1440 else f"{m // 1440} days ago"


class Window:
    def __init__(self, engine, quiet=False):
        self.e = engine
        r = self.root = tk.Tk()
        r.title("Skud")
        r.configure(bg=PAPER)
        r.resizable(False, False)
        self.k = k = r.winfo_fpixels("1i") / 96
        self.px = lambda n: int(n * k)
        f = lambda size, bold=False: ("Segoe UI Semibold" if bold else "Segoe UI", size)
        try:
            self.logo = tk.PhotoImage(file=str(ROOT / "site" / "apple-touch-icon.png"))
            r.iconphoto(True, self.logo)
        except tk.TclError:
            pass
        box = tk.Frame(r, bg=PAPER, padx=self.px(24), pady=self.px(20))
        box.pack()
        top = tk.Frame(box, bg=PAPER)
        top.pack(fill="x")
        words = tk.Frame(top, bg=PAPER)
        words.pack(side="left", anchor="w")
        self.title = tk.Label(words, bg=PAPER, fg=INK, font=f(16, True), anchor="w")
        self.title.pack(anchor="w")
        self.under = tk.Label(words, bg=PAPER, fg=SOFT, font=f(10), anchor="w", justify="left", wraplength=self.px(270), width=36)
        self.under.pack(anchor="w")
        self.switch = tk.Canvas(top, width=self.px(72), height=self.px(40), bg=PAPER, highlightthickness=0, cursor="hand2", takefocus=1)
        self.switch.pack(side="right", anchor="n")
        for ev in ("<Button-1>", "<space>", "<Return>"):
            self.switch.bind(ev, lambda _: self.flip())
        self.pause = tk.Button(box, text="Pause for 2 hours", command=self.nap, font=f(10), bg=CARD, fg=INK, relief="solid", bd=1, padx=self.px(12), pady=self.px(5), cursor="hand2", activebackground=LINE)
        self.pause.pack(anchor="w", pady=(self.px(14), 0))
        self.rows = {}
        card = tk.Frame(box, bg=CARD, highlightbackground=LINE, highlightthickness=1, padx=self.px(16), pady=self.px(10))
        card.pack(fill="x", pady=(self.px(16), 0))
        for i, (n, t) in enumerate((("stocks", "Last stock run here"), ("live", "Today's prices"), ("collect", "Prediction prices saved"))):
            tk.Label(card, text=t, bg=CARD, fg=SOFT, font=f(10)).grid(row=i, column=0, sticky="w", pady=self.px(3))
            self.rows[n] = tk.Label(card, bg=CARD, fg=INK, font=f(10, True))
            self.rows[n].grid(row=i, column=1, sticky="e", padx=(self.px(24), 0))
        card.columnconfigure(1, weight=1)
        self.boxes = {}
        for n, t, now in (("games", "Rest while a game or film is full screen", engine.s["games"]), ("battery", "Rest while on battery", engine.s["battery"]), ("start", "Start when I sign in to Windows", starts_with_windows())):
            v = self.boxes[n] = tk.BooleanVar(value=now)
            tk.Checkbutton(box, text=t, variable=v, command=lambda n=n: self.tick(n), bg=PAPER, fg=INK, activebackground=PAPER, font=f(10), anchor="w", selectcolor=CARD, bd=0, highlightthickness=0).pack(fill="x", pady=(self.px(12 if n == "games" else 2), 0))
        links = tk.Frame(box, bg=PAPER)
        links.pack(fill="x", pady=(self.px(14), 0))
        for t, go in (("Keys", self.keys), ("Log", lambda: os.startfile(LOG) if os.name == "nt" and LOG.exists() else None), ("Quit", self.quit)):
            b = tk.Label(links, text=t, bg=PAPER, fg=GREEN, font=("Segoe UI", 10, "underline"), cursor="hand2")
            b.pack(side="left", padx=(0, self.px(18)))
            b.bind("<Button-1>", lambda _, go=go: go())
        r.protocol("WM_DELETE_WINDOW", r.withdraw)                                              # closing the window leaves it working by the clock
        if quiet:
            r.withdraw()
        self.draw()
        if not quiet and not all(engine.vault.get().values()):
            r.after(400, self.keys)

    def flip(self):
        self.e.keep(on=not self.e.s["on"], until=None)
        self.draw(again=False)

    def nap(self):
        self.e.keep(on=False, until=time.time() + 7200)
        self.draw(again=False)

    def tick(self, n):
        if n == "start":
            starts_with_windows(self.boxes[n].get())
        else:
            self.e.keep(**{n: self.boxes[n].get()})

    def draw(self, again=True):
        on, held, c, p = self.e.s["on"], self.e.held(), self.switch, self.px
        c.delete("all")
        col = GREEN if on and not held else "#8FA598" if on else OFF
        h = p(36)
        c.create_oval(p(2), p(2), p(2) + h, p(2) + h, fill=col, outline=col)
        c.create_oval(p(70) - h, p(2), p(70), p(2) + h, fill=col, outline=col)
        c.create_rectangle(p(2) + h / 2, p(2), p(70) - h / 2, p(2) + h, fill=col, outline=col)
        x = p(70) - h + p(4) if on else p(6)
        c.create_oval(x, p(6), x + h - p(8), p(6) + h - p(8), fill=CARD, outline=CARD)
        self.title.config(text="Working" if on and not held else "Resting" if on else "Paused")
        busy = self.e.child is not None
        self.under.config(text=(held + ("" if held == "Waiting for your keys" else ". GitHub does the runs") + (", once this step is done" if busy else "") if held else
                                self.e.trouble or self.e.doing), fg=RED if self.e.trouble and not held else SOFT)
        self.pause.config(state="normal" if on else "disabled")
        for n, lab in self.rows.items():
            lab.config(text="GitHub, until old prices are here" if n == "stocks" and not self.e.s["ready"] else ago(self.e.s["last"].get(n)))
        if again:
            self.root.after(1500, self.draw)

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def keys(self):
        """The three keys, typed by you. They go straight into Windows' password store and are never shown again."""
        if getattr(self, "form", None) and self.form.winfo_exists():
            return self.form.lift()
        w = self.form = tk.Toplevel(self.root, bg=PAPER, padx=self.px(24), pady=self.px(20))
        w.title("Skud keys")
        w.resizable(False, False)
        have, boxes = self.e.vault.get(), {}
        tk.Label(w, text="Your keys", bg=PAPER, fg=INK, font=("Segoe UI Semibold", 14)).pack(anchor="w")
        tk.Label(w, text="The same three you gave GitHub. They stay in Windows' password store on this computer.", bg=PAPER, fg=SOFT, font=("Segoe UI", 10), wraplength=self.px(340), justify="left").pack(anchor="w", pady=(0, self.px(8)))
        for n, t in KEYS.items():
            tk.Label(w, text=t + ("  (saved, leave empty to keep)" if have[n] else ""), bg=PAPER, fg=INK, font=("Segoe UI", 10)).pack(anchor="w", pady=(self.px(8), self.px(2)))
            boxes[n] = tk.Entry(w, show="•", width=44, font=("Segoe UI", 10), relief="solid", bd=1)
            boxes[n].pack(fill="x", ipady=self.px(4))

        said = tk.Label(w, bg=PAPER, fg=INK, font=("Segoe UI", 10), justify="left", wraplength=self.px(340))
        answer = []

        def done():
            for n, b in boxes.items():
                if b.get().strip():
                    self.e.vault.put(n, b.get().strip())
                    b.delete(0, "end")
            said.config(text="Asking Alpaca and Tiingo ...", fg=SOFT)
            said.pack(anchor="w", pady=(self.px(12), 0))
            answer.clear()

            def ask():
                try:
                    answer.append(self.e.check())
                except Exception as e:
                    answer.append(f"Couldn't check ({type(e).__name__})")
            threading.Thread(target=ask, daemon=True).start()
            show()

        def show():
            if not w.winfo_exists():
                return
            if not answer:
                return w.after(300, show)
            said.config(text=answer[0], fg=GREEN if answer[0].count("works") == 2 else RED)
        tk.Button(w, text="Save and check", command=done, font=("Segoe UI Semibold", 10), bg=GREEN, fg="white", activebackground="#2B4D3B", activeforeground="white", relief="flat", padx=self.px(16), pady=self.px(6), cursor="hand2").pack(anchor="w", pady=(self.px(16), 0))
        next(iter(boxes.values())).focus_set()

    def renew(self):
        """Closes this program and starts the newer version in its place."""
        hidden = self.root.state() == "withdrawn"
        if getattr(self, "tray", None):
            self.tray.stop()
        if getattr(self, "door", None):
            self.door.close()
        subprocess.Popen([sys.executable, str(ROOT / "pc" / "start.pyw"), *(["--quiet"] if hidden else [])], cwd=ROOT)
        self.root.destroy()

    def quit(self):
        self.title.config(text="Closing")
        self.under.config(text="Handing over to GitHub")
        self.root.update()
        t = threading.Thread(target=self.e.leave)
        t.start()
        t.join(40)
        if getattr(self, "tray", None):
            self.tray.stop()
        self.root.destroy()


def tray(win):
    """The icon by the clock: click it for the window, right click for the menu."""
    import pystray
    from PIL import Image
    later = lambda go: lambda *_: win.root.after(0, go)
    item = pystray.MenuItem
    win.tray = pystray.Icon("skud", Image.open(ROOT / "site" / "apple-touch-icon.png").resize((64, 64)), "Skud", pystray.Menu(
        item("Open", later(win.show), default=True), item("On", later(win.flip), checked=lambda _: win.e.s["on"]), item("Pause for 2 hours", later(win.nap)), item("Quit", later(win.quit))))
    win.tray.run_detached()


def only_one(win_of):
    """A second start just opens the first one's window. Returns the listening socket, or None if there already is one."""
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", PORT))
    except OSError:
        with socket.create_connection(("127.0.0.1", PORT), 3) as c:
            c.sendall(b"show")
        return None
    s.listen()

    def wait():
        while True:
            try:
                s.accept()[0].close()
                win_of().root.after(0, win_of().show)
            except OSError:
                return
            except (AttributeError, RuntimeError):
                pass
    threading.Thread(target=wait, daemon=True).start()
    return s


def main():
    if "--try" in sys.argv:                                                                     # only to see whether this version starts
        import pystray  # noqa: F401
        return
    if os.name == "nt":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("skud")
    HOME.mkdir(parents=True, exist_ok=True)
    hold = {}
    s = only_one(lambda: hold.get("win"))
    if s is None:
        return
    e = Engine(Vault())
    win = hold["win"] = Window(e, "--quiet" in sys.argv)
    win.door, e.fresh = s, lambda: win.root.after(0, win.renew)
    tray(win)
    threading.Thread(target=e.run, daemon=True).start()
    win.root.mainloop()


if __name__ == "__main__":
    main()
