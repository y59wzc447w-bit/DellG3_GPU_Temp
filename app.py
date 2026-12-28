import csv
import ctypes
import logging
import os
import math
import re
import shutil
import subprocess
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

TITLE = "Dell G3 3590 GPU Monitor"
W, H, SS = 460, 470, 2
KEY = "#ff00ff"
REFRESH_MS = 2500
FRAME_MS = 33

# Keep diagnostics available even in a --windowed PyInstaller build.
try:
    _log_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "DellG3_GPU_Temp"
    _log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(_log_dir / "app.log"),
        level=logging.ERROR,
        format="%(asctime)s %(levelname)s %(message)s",
    )
except OSError:
    logging.basicConfig(level=logging.ERROR)


try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def find_smi():
    found = shutil.which("nvidia-smi.exe") or shutil.which("nvidia-smi")
    if found:
        return found
    for path in (Path(r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"),
                 Path(r"C:\Windows\System32\nvidia-smi.exe")):
        if path.is_file():
            return str(path)
    return None


def smi(exe, *args):
    return subprocess.run([exe, *args], capture_output=True, text=True,
        errors="replace", timeout=4, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def read_gpu():
    # Always have a safe fallback, including when nvidia-smi returns no rows.
    name = "NVIDIA GPU"
    exe = find_smi()
    if not exe:
        return None, name, "Не найден nvidia-smi"

    try:
        result = smi(
            exe,
            "--query-gpu=name,temperature.gpu",
            "--format=csv,noheader,nounits",
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            logging.error("nvidia-smi query failed (code %s): %s",
                          result.returncode, detail[:500])
            return None, name, "Ошибка опроса NVIDIA"

        output = result.stdout or ""
        rows_found = False
        for row in csv.reader(output.splitlines(), skipinitialspace=True):
            if not row:
                continue
            rows_found = True
            name = row[0].strip() or name
            raw = row[-1].strip() if len(row) > 1 else ""
            match = re.fullmatch(r"(\d{1,3})(?:\s*°?\s*C)?", raw, re.I)
            if match:
                value = int(match.group(1))
                if 0 <= value <= 120:
                    return value, name, "Обновление каждые 2,5 секунды"

            # Some driver versions return N/A for CSV queries. Try verbose output.
            detail = smi(exe, "-q", "-d", "TEMPERATURE")
            detail_output = detail.stdout or ""
            temp_match = re.search(
                r"GPU Current Temp\s*:\s*(\d{1,3})\s*C",
                detail_output,
                re.I,
            )
            if temp_match:
                value = int(temp_match.group(1))
                if 0 <= value <= 120:
                    return value, name, "Обновление каждые 2,5 секунды"

            if detail.returncode != 0:
                logging.error("nvidia-smi temperature detail failed: %s",
                              (detail.stderr or "")[:500])
            return None, name, "Драйвер NVIDIA не отдаёт показания датчика"

        if not rows_found:
            logging.warning("nvidia-smi returned an empty GPU query response")
            return None, name, "nvidia-smi вернул пустой ответ"

        return None, name, "Температура GPU не распознана"

    except subprocess.TimeoutExpired:
        logging.exception("nvidia-smi timed out")
        return None, name, "Тайм-аут опроса видеокарты"
    except OSError:
        logging.exception("Could not execute nvidia-smi")
        return None, name, "Не удалось запустить nvidia-smi"
    except (csv.Error, ValueError, IndexError, TypeError):
        logging.exception("Could not parse nvidia-smi response")
        return None, name, "Не удалось разобрать ответ NVIDIA"
    except Exception:
        # Keep the desktop overlay alive if a future driver changes its output.
        logging.exception("Unexpected error while reading GPU telemetry")
        return None, name, "Неожиданная ошибка чтения GPU"


def rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i+2], 16) for i in (0, 2, 4))


def shade(value, factor):
    return tuple(max(0, min(255, int(c*factor))) for c in rgb(value))


class Laptop3D:
    def __init__(self):
        self.yaw, self.pitch, self.zoom, self.phase = -0.50, 0.33, 1.0, 0.0
        self.faces, self.details = [], []
        self.build()

    def face(self, points, color, outline="#111923", width=0.8):
        self.faces.append((points, color, outline, width))

    def box(self, x1,y1,z1,x2,y2,z2,color):
        a,b,c,d=(x1,y1,z1),(x2,y1,z1),(x2,y2,z1),(x1,y2,z1)
        A,B,C,D=(x1,y1,z2),(x2,y1,z2),(x2,y2,z2),(x1,y2,z2)
        self.face([a,b,B,A],color)
        self.face([b,c,C,B],color)
        self.face([c,d,D,C],color)
        self.face([d,a,A,D],color)
        self.face([A,B,C,D],color)
        self.face([a,b,c,d],color)

    def detail(self,kind,points,value,width=1):
        self.details.append((kind,points,value,width))

    def build(self):
        # Dark graphite lower case with a fine blue G-series accent.
        self.box(-148,-94,-9,148,96,0,"#202a36")
        self.face([(-145,95,-1),(145,95,-1),(145,95,-7),(-145,95,-7)],"#080e16")
        self.face([(-143,95,0),(143,95,0),(143,95,1),(-143,95,1)],"#2876a8","#2876a8")
        self.face([(-133,-81,.8),(133,-81,.8),(133,82,.8),(-133,82,.8)],"#303b49")
        self.face([(-125,-74,1.3),(125,-74,1.3),(125,22,1.3),(-125,22,1.3)],"#252f3c")

        # Individual keyboard caps and numeric key cluster.
        for r in range(5):
            for c in range(15):
                x,y=-117+c*15.1,-67+r*16.1
                col="#101925" if (r+c)%3 else "#192637"
                self.face([(x,y,2),(x+11.6,y,2),(x+11.6,y+10,2),(x,y+10,2)],
                          col,"#66778a",.45)
        for r in range(3):
            for c in range(3):
                x,y=69+c*14,17+r*13
                self.face([(x,y,2),(x+10,y,2),(x+10,y+9,2),(x,y+9,2)],
                          "#131f2d","#66778a",.4)

        # Touchpad with inset border.
        self.face([(-44,34,1.6),(44,34,1.6),(44,78,1.6),(-44,78,1.6)],
                  "#101a25","#8493a4",1)
        self.face([(-40,38,1.9),(40,38,1.9),(40,74,1.9),(-40,74,1.9)],
                  "#283746","#3b4e62",.5)

        # Speaker perforations and side ports.
        for side in (-1,1):
            for r in range(7):
                for c in range(2):
                    self.detail("dot",[(side*(124+c*4),-48+r*10,2)],"#718094",.85)
        for i in range(7):
            self.detail("dot",[(112+i*4,95,-3)],"#718094",.8)

        # Rear hinges.
        self.box(-106,-92,0,-59,-84,7,"#141e2a")
        self.box(59,-92,0,106,-84,7,"#141e2a")

        # Upright screen lid, bezel and glass.
        bl,br=(-137,-81,3),(137,-81,3)
        tr,tl=(137,-130,151),(-137,-130,151)
        self.face([bl,br,tr,tl],"#111a25","#050a11",1.7)
        self.face([(-137,-81,3),(-137,-86,3),(-137,-135,151),(-137,-130,151)],"#29394a")
        self.face([(137,-81,3),(137,-86,3),(137,-135,151),(137,-130,151)],"#080e16")
        self.face([tl,tr,(137,-135,151),(-137,-135,151)],"#34475b")
        sbl,sbr=(-120,-77,18),(120,-77,18)
        str_,stl=(120,-126,137),(-120,-126,137)
        self.face([sbl,sbr,str_,stl],"#071d30","#42566c",.7)
        self.face([(-116,-76,22),(0,-76,22),(0,-125,133),(-116,-125,133)],"#0e3855","")
        self.face([(0,-76,22),(116,-76,22),(116,-125,133),(0,-125,133)],"#0a2942","")
        self.face([(-103,-75,29),(-76,-75,29),(-30,-124,124),(-57,-124,124)],"#174967","")
        self.face([(-120,-77,18),(120,-77,18),(120,-77,23),(-120,-77,23)],"#02070d")
        self.detail("dot",[(0,-129,145)],"#71889e",1.8)
        self.detail("text",[(0,-77,12)],"DELL",1)

        self.detail("line",[(-132,-78,6),(132,-78,6)],"#65788d",.7)
        self.detail("dot",[(127,93,-.3)],"#55baff",1.8)

    @staticmethod
    def normal(points):
        u=[points[1][i]-points[0][i] for i in range(3)]
        v=[points[2][i]-points[0][i] for i in range(3)]
        n=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
        length=math.sqrt(sum(q*q for q in n)) or 1
        return tuple(q/length for q in n)

    def project(self,p,bob):
        x,y,z=p
        cy,sy=math.cos(self.yaw),math.sin(self.yaw)
        xr,yr=x*cy-y*sy,x*sy+y*cy
        elev=max(.12,min(.78,self.pitch))
        vertical=yr*math.sin(elev)+z*math.cos(elev)+bob
        depth=yr*math.cos(elev)-z*math.sin(elev)
        scale=1.14*self.zoom*SS
        return W*SS/2+xr*scale,333*SS-vertical*scale,depth

    def render(self):
        size=(W*SS,H*SS)
        image=Image.new("RGBA",size,(0,0,0,0))

        # Diffuse shadow: no hard black oval.
        shadow=Image.new("RGBA",size,(0,0,0,0))
        sd=ImageDraw.Draw(shadow)
        cx,cy=W*SS/2,405*SS
        for i in range(10):
            g=i*4*SS
            sd.ellipse((cx-126*SS-g,cy-7*SS-g*.12,cx+126*SS+g,cy+7*SS+g*.12),
                       fill=(5,13,24,int(max(2,18-i*1.6))))
        image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10*SS)))

        bob=math.sin(self.phase)*4
        draw=ImageDraw.Draw(image)
        ordered=[]
        for points,color,outline,width in self.faces:
            transformed=[self.project(p,bob) for p in points]
            depth=sum(p[2] for p in transformed)/len(transformed)
            n=self.normal(points)
            light=(-.38,.52,.76)
            diffuse=abs(sum(n[i]*light[i] for i in range(3)))/math.sqrt(sum(q*q for q in light))
            fill=shade(color,.74+.34*diffuse)
            ordered.append((depth,[(p[0],p[1]) for p in transformed],fill,outline,width))
        # Positive depth points toward the camera. Draw smaller (farther)
        # depth values first, then paint nearer faces over them.
        ordered.sort(key=lambda q: q[0])
        for _,points,fill,outline,width in ordered:
            xy=[(int(x),int(y)) for x,y in points]
            draw.polygon(xy,fill=fill)
            if outline:
                draw.line(xy+[xy[0]],fill=rgb(outline),width=max(1,int(width*SS)),joint="curve")

        for kind,points,value,width in self.details:
            pts=[self.project(p,bob) for p in points]
            if kind=="dot":
                x,y,_=pts[0]; r=max(1,width*SS)
                draw.ellipse((x-r,y-r,x+r,y+r),fill=rgb(value))
            elif kind=="line":
                draw.line([(p[0],p[1]) for p in pts],fill=rgb(value),width=max(1,int(width*SS)))
            elif kind=="text":
                x,y,_=pts[0]; font=self.font(11*SS,True)
                box=draw.textbbox((0,0),value,font=font)
                draw.text((x-(box[2]-box[0])/2,y-7*SS),value,font=font,fill=(235,242,250,255))

        return image.resize((W,H),Image.Resampling.LANCZOS)

    @staticmethod
    def font(size,bold=False):
        paths=[r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
               r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"]
        for path in paths:
            try: return ImageFont.truetype(path,size)
            except OSError: pass
        return ImageFont.load_default()


class GPUOverlay:
    def __init__(self):
        self.root=tk.Tk()
        self.root.title(TITLE)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost",True)
        self.root.configure(bg=KEY)
        try: self.root.wm_attributes("-transparentcolor",KEY)
        except tk.TclError: pass
        x=max(0,(self.root.winfo_screenwidth()-W)//2)
        self.root.geometry(f"{W}x{H}+{x}+24")
        self.canvas=tk.Canvas(self.root,width=W,height=H,bg=KEY,highlightthickness=0,bd=0)
        self.canvas.pack(fill="both",expand=True)

        # Select an installed UI font rather than assuming a localized Windows
        # installation exposes the exact Segoe UI Semibold family name.
        available_fonts = {name.casefold(): name for name in tkfont.families(self.root)}
        default_family = tkfont.nametofont("TkDefaultFont").actual("family")
        ui_family = next(
            (available_fonts[name] for name in ("segoe ui", "arial") if name in available_fonts),
            default_family,
        )
        self.font_header = tkfont.Font(root=self.root, family=ui_family, size=10, weight="bold")
        self.font_small = tkfont.Font(root=self.root, family=ui_family, size=8)
        self.font_temp = tkfont.Font(root=self.root, family=ui_family, size=34, weight="bold")

        self.model=Laptop3D()
        self.photo=None
        self.last=time.perf_counter()
        self.drag_mode=self.drag_last=self.window_offset=None
        self.image_id=self.canvas.create_image(0,0,anchor="nw")
        self.canvas.create_text(W/2,19,text="DELL G3 3590",
            font=self.font_header,fill="#e1edfa")
        self.canvas.create_text(W/2,37,text="GPU TEMPERATURE",
            font=self.font_small,fill="#91a9c2")
        self.temp_id=self.canvas.create_text(W/2,72,text="N/A",
            font=self.font_temp,fill="#ffc46b")
        self.gpu_id=self.canvas.create_text(W/2,108,text="Поиск видеокарты NVIDIA...",
            font=self.font_small,fill="#c2d0df")
        self.status_id=self.canvas.create_text(W/2,126,text="",
            font=self.font_small,fill="#ffc46b")

        self.menu=tk.Menu(self.root,tearoff=False)
        self.menu.add_command(label="Сбросить угол и масштаб",command=self.reset_view)
        self.menu.add_command(label="Обновить температуру",command=self.refresh)
        self.menu.add_separator()
        self.menu.add_command(label="Закрыть",command=self.close)

        self.canvas.bind("<ButtonPress-1>",self.begin_drag)
        self.canvas.bind("<B1-Motion>",self.drag)
        self.canvas.bind("<ButtonRelease-1>",self.end_drag)
        self.canvas.bind("<MouseWheel>",self.zoom_model)
        self.canvas.bind("<Button-3>",self.show_menu)
        self.root.bind("<Escape>",lambda _e:self.close())
        self.render_model()
        self.root.after(150,self.refresh)
        self.root.after(FRAME_MS,self.animate)

    def render_model(self):
        new_photo = ImageTk.PhotoImage(self.model.render())
        # Point the canvas at the new Tcl image before releasing the old one.
        self.canvas.itemconfigure(self.image_id, image=new_photo)
        self.photo = new_photo

    def begin_drag(self,event):
        self.drag_last=(event.x_root,event.y_root)
        if event.state&0x0001:
            self.drag_mode="move"
            self.window_offset=(event.x_root-self.root.winfo_x(),event.y_root-self.root.winfo_y())
        else:self.drag_mode="rotate"

    def drag(self,event):
        if not self.drag_last or not self.drag_mode:return
        dx=event.x_root-self.drag_last[0]; dy=event.y_root-self.drag_last[1]
        if self.drag_mode=="move" and self.window_offset:
            self.root.geometry(f"+{event.x_root-self.window_offset[0]}+{event.y_root-self.window_offset[1]}")
        else:
            self.model.yaw+=dx*.012
            self.model.pitch=max(.12,min(.78,self.model.pitch+dy*.006))
            self.render_model()
        self.drag_last=(event.x_root,event.y_root)

    def end_drag(self,_event):
        self.drag_mode=self.drag_last=self.window_offset=None

    def zoom_model(self,event):
        self.model.zoom=max(.78,min(1.32,self.model.zoom+(.05 if event.delta>0 else -.05)))
        self.render_model()

    def show_menu(self,event):
        try:self.menu.tk_popup(event.x_root,event.y_root)
        finally:self.menu.grab_release()

    def reset_view(self):
        self.model.yaw,self.model.pitch,self.model.zoom=-.50,.33,1.0
        self.render_model()

    def refresh(self):
        temp,name,status=read_gpu()
        if temp is None:
            value,color,status_text="N/A","#ffc46b",status[:58]
        else:
            value=f"{temp}°C"
            color="#66d9ff" if temp<60 else "#75e0a0" if temp<75 else "#ffcf70" if temp<85 else "#ff817f"
            status_text=""
        self.canvas.itemconfigure(self.temp_id,text=value,fill=color)
        self.canvas.itemconfigure(self.gpu_id,text=name[:52])
        self.canvas.itemconfigure(self.status_id,text=status_text)
        self.root.after(REFRESH_MS,self.refresh)

    def animate(self):
        now=time.perf_counter()
        dt=min(.06,now-self.last); self.last=now
        self.model.phase+=dt*1.25
        if self.drag_mode!="rotate":self.model.yaw+=dt*.075
        self.render_model()
        self.root.after(FRAME_MS,self.animate)

    def close(self): self.root.destroy()
    def run(self): self.root.mainloop()


if __name__=="__main__":
    GPUOverlay().run()
