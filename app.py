import ctypes
import math
import shutil
import subprocess
import time
import tkinter as tk
from pathlib import Path

APP_TITLE = "Dell G3 3590 GPU Monitor"
W, H = 460, 410
TRANSPARENT = "#ff00ff"
REFRESH_MS = 2500
FRAME_MS = 33

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def locate_nvidia_smi():
    path = shutil.which("nvidia-smi.exe") or shutil.which("nvidia-smi")
    if path:
        return path
    candidate = Path(r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe")
    return str(candidate) if candidate.exists() else None


def read_gpu():
    exe = locate_nvidia_smi()
    if not exe:
        return None, "NVIDIA GPU", "Не найден nvidia-smi"
    try:
        p = subprocess.run(
            [exe, "--query-gpu=name,temperature.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if p.returncode:
            return None, "NVIDIA GPU", "Ошибка драйвера NVIDIA"
        line = next((s.strip() for s in p.stdout.splitlines() if s.strip()), "")
        if not line or "," not in line:
            return None, "NVIDIA GPU", "Нет данных от видеокарты"
        name, raw = line.rsplit(",", 1)
        raw = raw.strip()
        if not raw.isdigit():
            return None, name.strip(), "Температура недоступна"
        return int(raw), name.strip(), "Обновление каждые 2,5 секунды"
    except subprocess.TimeoutExpired:
        return None, "NVIDIA GPU", "Тайм-аут опроса"
    except OSError as exc:
        return None, "NVIDIA GPU", str(exc)[:50]


class GPUOverlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=TRANSPARENT)
        try:
            self.root.wm_attributes("-transparentcolor", TRANSPARENT)
        except tk.TclError:
            pass

        x = max(0, (self.root.winfo_screenwidth() - W) // 2)
        self.root.geometry(f"{W}x{H}+{x}+28")
        self.root.resizable(False, False)
        self.canvas = tk.Canvas(
            self.root, width=W, height=H, bg=TRANSPARENT,
            highlightthickness=0, bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.yaw = -0.42
        self.pitch = 0.30
        self.zoom = 1.0
        self.phase = 0.0
        self.last = time.perf_counter()
        self.drag_mode = None
        self.drag_last = None
        self.window_offset = None

        self.draw_interface()
        self.draw_model()
        self.make_menu()
        self.canvas.bind("<ButtonPress-1>", self.begin_drag)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.end_drag)
        self.canvas.bind("<MouseWheel>", self.zoom_model)
        self.canvas.bind("<Button-3>", self.show_menu)
        self.root.bind("<Escape>", lambda _e: self.close())
        self.root.after(100, self.refresh)
        self.root.after(FRAME_MS, self.animate)

    def label(self, x, y, text, font, color, **kwargs):
        self.canvas.create_text(x + 1, y + 2, text=text, font=font,
                                fill="#101827", **kwargs)
        return self.canvas.create_text(x, y, text=text, font=font,
                                       fill=color, **kwargs)

    def draw_interface(self):
        self.label(W // 2, 22, "DELL G3 3590  •  GPU MONITOR",
                   ("Segoe UI Semibold", 10), "#dbeafe")
        self.temp_id = self.label(W // 2, 62, "--°C",
                                  ("Segoe UI", 38, "bold"), "#38bdf8")
        self.name_id = self.label(W // 2, 365, "Ожидание данных NVIDIA...",
                                  ("Segoe UI", 8), "#dbe4f0")
        self.status_id = self.label(W // 2, 389,
                                    "ЛКМ: вращать   Shift+ЛКМ: двигать   Колесо: масштаб",
                                    ("Segoe UI", 8), "#9aa9bd")
        for inset, color in ((0, "#111827"), (8, "#1c293b"), (16, "#29384c")):
            self.canvas.create_oval(104 + inset, 318, 356 - inset, 341,
                                    fill=color, outline="", tags="shadow")

    def project(self, point, bob):
        x, y, z = point
        z += bob
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        x1, y1 = x * cy - y * sy, x * sy + y * cy
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        y2, z2 = y1 * cp - z * sp, y1 * sp + z * cp
        scale = 1.05 * self.zoom
        return W / 2 + x1 * scale, 248 - z2 * scale + y2 * scale * 0.30

    def face(self, points, color, outline="#111827", bob=0, width=1):
        coords = []
        for point in points:
            coords.extend(self.project(point, bob))
        self.canvas.create_polygon(*coords, fill=color, outline=outline,
                                   width=width, tags="model")

    def line(self, points, color, width=1, bob=0):
        coords = []
        for point in points:
            coords.extend(self.project(point, bob))
        self.canvas.create_line(*coords, fill=color, width=width, tags="model")

    def text3d(self, point, value, color, font, bob=0):
        x, y = self.project(point, bob)
        self.canvas.create_text(x, y, text=value, fill=color, font=font,
                                tags="model")

    def draw_model(self):
        self.canvas.delete("model")
        bob = math.sin(self.phase) * 4.5

        # Raised display lid.
        bl, br = (-91, -53, 5), (91, -53, 5)
        tr, tl = (91, -73, 111), (-91, -73, 111)
        self.face([bl, br, tr, tl], "#303d50", "#a9b8cb", bob, 2)
        gbl, gbr = (-82, -49, 14), (82, -49, 14)
        gtr, gtl = (82, -68, 101), (-82, -68, 101)
        self.face([gbl, gbr, gtr, gtl], "#102b45", "#738ba5", bob)
        self.face([gbl, (0, -49, 14), (0, -68, 101), gtl],
                  "#1c506f", "", bob, 0)
        self.face([(0, -49, 14), gbr, gtr, (0, -68, 101)],
                  "#132e49", "", bob, 0)
        self.face([(-77, -50, 20), (-36, -54, 91), (-5, -57, 91), (-49, -50, 20)],
                  "#2b607c", "", bob, 0)
        self.text3d((0, -49, 54), "DELL", "#edf5ff",
                    ("Segoe UI", 13, "bold"), bob)

        # Aluminium chassis and keyboard deck.
        a, b = (-96, -58, -5), (96, -58, -5)
        c, d = (96, 58, -5), (-96, 58, -5)
        at, bt = (-96, -58, 0), (96, -58, 0)
        ct, dt = (96, 58, 0), (-96, 58, 0)
        self.face([a, b, bt, at], "#4b5c72", bob=bob)
        self.face([b, c, ct, bt], "#66778b", bob=bob)
        self.face([c, d, dt, ct], "#354459", bob=bob)
        self.face([at, bt, ct, dt], "#aebac9", "#dce5ef", bob, 1)
        self.face([(-80, -42, 1.2), (80, -42, 1.2),
                   (80, 24, 1.2), (-80, 24, 1.2)],
                  "#64748a", "#8d9bad", bob)

        for row in range(4):
            for col in range(13):
                x = -72 + col * 11.6
                y = -34 + row * 12.5
                color = "#172436" if (row + col) % 3 else "#29394e"
                self.face([(x, y, 2), (x + 9, y, 2),
                           (x + 9, y + 8, 2), (x, y + 8, 2)],
                          color, "#8291a4", bob, 0.45)

        self.face([(-29, 31, 1.8), (29, 31, 1.8),
                   (29, 49, 1.8), (-29, 49, 1.8)],
                  "#8796a9", "#d6deea", bob, 0.8)
        self.line([(-88, 57, -1), (88, 57, -1)], "#dce5ef", 1, bob)

    def begin_drag(self, event):
        self.drag_last = (event.x_root, event.y_root)
        if event.state & 0x0001:
            self.drag_mode = "move"
            self.window_offset = (event.x_root - self.root.winfo_x(),
                                  event.y_root - self.root.winfo_y())
        else:
            self.drag_mode = "rotate"

    def drag(self, event):
        if not self.drag_last or not self.drag_mode:
            return
        dx = event.x_root - self.drag_last[0]
        dy = event.y_root - self.drag_last[1]
        if self.drag_mode == "move" and self.window_offset:
            x = event.x_root - self.window_offset[0]
            y = event.y_root - self.window_offset[1]
            self.root.geometry(f"+{x}+{y}")
        else:
            self.yaw += dx * 0.012
            self.pitch = max(-0.9, min(1.0, self.pitch + dy * 0.009))
            self.draw_model()
        self.drag_last = (event.x_root, event.y_root)

    def end_drag(self, _event):
        self.drag_mode = None
        self.drag_last = None
        self.window_offset = None

    def zoom_model(self, event):
        self.zoom = max(0.72, min(1.4, self.zoom + (0.05 if event.delta > 0 else -0.05)))
        self.draw_model()

    def make_menu(self):
        self.menu = tk.Menu(self.root, tearoff=False)
        self.menu.add_command(label="Сбросить вид", command=self.reset_view)
        self.menu.add_command(label="Обновить температуру", command=self.refresh)
        self.menu.add_separator()
        self.menu.add_command(label="Выход", command=self.close)

    def show_menu(self, event):
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def reset_view(self):
        self.yaw, self.pitch, self.zoom = -0.42, 0.30, 1.0
        self.draw_model()

    def refresh(self):
        temperature, name, status = read_gpu()
        if temperature is None:
            value, color = "--°C", "#f59e0b"
        else:
            value = f"{temperature}°C"
            color = ("#38bdf8" if temperature < 60 else
                     "#4ade80" if temperature < 75 else
                     "#fbbf24" if temperature < 85 else "#fb7185")
        self.canvas.itemconfigure(self.temp_id, text=value, fill=color)
        self.canvas.itemconfigure(self.name_id, text=name[:48])
        self.canvas.itemconfigure(self.status_id, text=status)
        self.root.after(REFRESH_MS, self.refresh)

    def animate(self):
        now = time.perf_counter()
        dt = min(0.06, now - self.last)
        self.last = now
        self.phase += dt * 1.45
        if self.drag_mode != "rotate":
            self.yaw += dt * 0.10
        self.draw_model()
        self.root.after(FRAME_MS, self.animate)

    def close(self):
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    GPUOverlay().run()
