"""Opens the real window with made-up keys and no work, and leaves pictures of it. python pc/look.py <folder>   (used by the tests on Windows)"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import ImageGrab  # noqa: E402

from pc import __main__ as m  # noqa: E402
from pc import engine  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(exist_ok=True)
v = engine.Vault()                               # the real password store, with names of its own
v.k.set_password("Skud test", "a", "b")
assert v.k.get_password("Skud test", "a") == "b"
v.k.delete_password("Skud test", "a")
print("sh", engine.Engine.find_sh(None), "battery", engine.on_battery(), "full screen", engine.full_screen())


class Fake:
    have = {}

    def get(self):
        return {n: self.have.get(n, "") for n in engine.KEYS}

    def put(self, n, value):
        self.have[n] = value


e = engine.Engine(Fake())
e.s["games"] = False
print(e.python("skud.due"))
win = m.Window(e)
m.tray(win)


def shot(name):
    for _ in range(12):
        win.root.update()
        time.sleep(.05)
    win.draw(again=False)
    win.root.update()
    ImageGrab.grab().save(out / f"{name}.png")


win.root.geometry("+60+60")
shot("no-keys")
win.keys()
win.form.geometry("+600+60")
shot("keys")
win.form.destroy()
for n in engine.KEYS:
    e.vault.put(n, "x")
print("made-up keys:", e.check())
e.s["ready"], e.s["last"], e.doing = True, {"stocks": time.time() - 9000, "live": time.time() - 200, "collect": time.time() - 30}, "Waiting for the next job"
shot("working")
win.nap()
shot("paused")
m.starts_with_windows(True)
assert m.starts_with_windows()
m.starts_with_windows(False)
assert not m.starts_with_windows()
e.told = None
win.quit()
os._exit(0)
