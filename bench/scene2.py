import tkinter as tk, random, sys, ctypes
from PIL import Image, ImageTk, ImageDraw, ImageFont
ctypes.windll.shcore.SetProcessDpiAwareness(2); U = ctypes.windll.user32
r = tk.Tk(); W, H = r.winfo_screenwidth(), r.winfo_screenheight(); r.overrideredirect(True); r.geometry(f'{W}x{H}+0+0')
random.seed(1); s = Image.new('RGB', (W // 20 * 2, H // 20)); s.putdata([tuple(random.randrange(20, 200) for _ in range(3)) for _ in range(s.width * s.height)])
play = ImageTk.PhotoImage(s.resize((W * 2, H), Image.BICUBIC)); F = lambda z, b=0: ImageFont.truetype('segoeuib.ttf' if b else 'segoeui.ttf', z)
def base(): return Image.new('RGB', (W, H), (17, 21, 26))
def tip():
    im = base(); d = ImageDraw.Draw(im); x, y, w = 700, 170, 430
    for i in range(w): d.line((x + i, y, x + i, y + 74), fill=(196 - i // 8, 150 - i // 9, 62))
    d.rectangle((x, y + 75, x + w, y + 640), fill=(27, 30, 35)); d.text((x + 16, y + 8), 'SN700 - Finale', font=F(24, 1), fill=(25, 22, 15)); d.text((x + 16, y + 42), 'Sniper Rifle', font=F(17), fill=(35, 30, 20))
    yy = y + 95
    for a, b in (('Basic Stats', ''), ('Crit Rate', '5%'), ('Crit DMG', '30%'), ('Weakspot DMG', '60%'), ('Weapon Features', '')):
        d.text((x + 18, yy), a, font=F(20, 1 if not b else 0), fill=(225, 228, 232)); d.text((x + w - 80, yy), b, font=F(20), fill=(225, 228, 232)); yy += 40
    for t in ('[Shrapnel]', 'Deals DMG to extra parts of the enemy.'): d.text((x + 18, yy), t, font=F(18), fill=(205, 208, 214)); yy += 34
    return im
def weapons():
    im = base(); d = ImageDraw.Draw(im); d.text((40, 24), 'Weapons', font=F(26, 1), fill=(95, 240, 230))
    x, y = int(W * .735), int(H * .22)
    for i, t in enumerate(('AWS.338 - Bullseye', 'Sniper Rifle', 'Durability  100/100', 'Basic Stats', 'Crit Rate   5%', 'Weakspot DMG   60%')): d.text((x, y + i * 44), t, font=F(21), fill=(225, 228, 232))
    d.text((int(W * .70), int(H * .95)), 'Share Items    Lock    Equip    Modify    Esc  Back', font=F(18), fill=(225, 228, 232)); return im
P = {'tip': ImageTk.PhotoImage(tip()), 'weapons': ImageTk.PhotoImage(weapons())}
c = tk.Canvas(r, width=W, height=H, highlightthickness=0); c.pack(); it = c.create_image(0, 0, image=play, anchor='nw'); hud = c.create_text(60, 30, text='MrSmitety Lv.50', fill='white', font=('Segoe UI', 16, 'bold'), anchor='nw')
x = [0]; cur = ['play']
def mv():
    if cur[0] == 'play': x[0] = (x[0] - 14) % W; c.coords(it, x[0] - W, 0)
    r.after(33, mv)
def step():
    try: n = open(sys.argv[1]).read().strip() or 'play'
    except OSError: n = 'play'
    if n != cur[0]:
        cur[0] = n; U.keybd_event(0x12, 0, 0, 0); U.SetForegroundWindow(U.GetParent(r.winfo_id()) or r.winfo_id()); U.keybd_event(0x12, 0, 2, 0); r.lift(); r.focus_force()
        if n == 'play': c.itemconfig(it, image=play); c.itemconfig(hud, state='normal'); r.config(cursor='none'); U.SetCursorPos(W // 2, H // 2)
        else: c.itemconfig(it, image=P[n]); c.coords(it, 0, 0); c.itemconfig(hud, state='hidden'); r.config(cursor='arrow'); U.SetCursorPos(640, 260)
    r.after(100, step)
r.config(cursor='none'); mv(); step(); r.after(200, r.focus_force); r.mainloop()
