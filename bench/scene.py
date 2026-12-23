# ฉากเกมจำลอง: ภาพลายใหญ่เลื่อนตลอด (เหมือนกำลังเดิน) + ตัวหนังสือมุมซ้ายบน
import tkinter as tk, random, sys, ctypes
from PIL import Image, ImageTk
ctypes.windll.shcore.SetProcessDpiAwareness(2)
r = tk.Tk(); W, H = r.winfo_screenwidth(), r.winfo_screenheight()
r.overrideredirect(True); r.geometry(f'{W}x{H}+0+0'); r.config(cursor='none' if sys.argv[1] == 'hidden' else 'arrow')
random.seed(1); s = Image.new('RGB', (W // 20 * 2, H // 20))
s.putdata([tuple(random.randrange(20, 200) for _ in range(3)) for _ in range(s.width * s.height)])
im = ImageTk.PhotoImage(s.resize((W * 2, H), Image.BICUBIC))
c = tk.Canvas(r, width=W, height=H, highlightthickness=0); c.pack(); it = c.create_image(0, 0, image=im, anchor='nw')
c.create_text(60, 30, text='MrSmitety Lv.50', fill='white', font=('Segoe UI', 16, 'bold'), anchor='nw'); x = [0]
def mv():
    x[0] = (x[0] - 14) % W; c.coords(it, x[0] - W, 0); r.after(33, mv)
mv(); r.after(200, r.focus_force); ctypes.windll.user32.SetCursorPos(W // 2, H // 2); r.mainloop()
