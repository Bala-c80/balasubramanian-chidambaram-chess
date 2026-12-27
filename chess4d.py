"""Balasubramanian Chidambaram Chess (4D): tilted board + time replay, play/learn, Gemini (free tier) as the brain.

pip install chess google-genai pillow
export GEMINI_API_KEY=...        (Windows PowerShell: $env:GEMINI_API_KEY="...")
Free key: https://aistudio.google.com/apikey  (keep it out of the code)
python chess4d.py
"""
import json, math, os, queue, random, threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
from pathlib import Path

import chess
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
CFG = Path.home() / ".chess4d.json"
DEFAULTS = {"light": "#e8dcc0", "dark": "#3f6f78", "white": "#fffaf0", "black": "#2b2b36", "frame": "#5b4632", "finish": "Gloss", "images": {}}
W, H, SQ = 760, 520, 50
# 60 board themes: name, light square, dark square
_B = """Wood e8c99b 8b5a2b;Ocean e8dcc0 3f6f78;Emerald eeeed2 769656;Marble f2f2f2 7d8597;Walnut d9b38c 5c3a21;
Maple f3dfb8 b98548;Rosewood e6c3b0 6e2c2a;Ebony cfc6b8 33302d;Cherry f0d0b0 9c4a32;Teak e3c28f 7a5230;
Bamboo f1e6b8 9a8f4a;Oak e9d3a7 8c6d46;Mahogany ddb89a 62281c;Sandstone ecd9b5 b08a5a;Slate d5dbe0 56636f;
Granite d8d8d6 6b6b6b;Onyx bdbdbd 222222;Jade e3f0e3 3f8f6b;Ruby f7dede a3263a;Sapphire dce6f7 2b4c9b;
Amethyst ece3f5 6d4a9c;Topaz fbefc9 b9831f;Pearl faf7f0 b7b0a3;Coral fde5dc d9664f;Turquoise e0f5f3 1f8f8a;
Forest dfe8c8 3f6b35;Moss e6e8c8 6f7f3f;Olive ecebc4 808040;Mint ecfaf1 5fae85;Pine dce9df 2f5d46;
Sky eaf6ff 5b9bd5;Navy d6deee 223a66;Arctic f4fbff 7fa8c4;Lagoon d7f2ee 2a6f86;Storm dde1e8 4a5568;
Desert f4deb3 c08040;Sunset ffe3c2 d0603a;Autumn f5dcb0 a5521e;Terracotta f2d6c4 b5573b;Copper f3d9c6 9a5b3c;
Rose fbe4ea c05c7e;Lavender f1ecfa 8a78b8;Plum eeddea 6b2f5f;Berry f8dde6 8e2c55;Peach fff0e3 e0926a;
Lemon fffbe0 c9a800;Honey fdeec4 c58b12;Coffee e8d5bf 6f4e37;Mocha e4d3c6 5b4034;Caramel f6e0bd a86b2c;
Midnight a9b4cc 1c2340;Neon d8fff6 7b2ff7;Cyber c8f7ff 0f4c75;Lava ffd2b0 8b1e0f;Galaxy cfc8ee 2e1a5e;
Classic f0d9b5 b58863;Tournament ffffdd 86a666;Newsprint f7f7f0 8f8f86;Contrast ffffff 303030;Royal f3e8c6 5a2a82"""
THEMES = {}
for _item in _B.split(";"):
    _n, _l, _d = _item.split()
    THEMES[_n] = ("#" + _l, "#" + _d, "#%02x%02x%02x" % tuple(int(int(_d[i:i + 2], 16) * .55) for i in (0, 2, 4)))

# 60 piece styles: 15 color pairs x 4 finishes
_PAIRS = """Ivory&Ebony fffaf0 2b2b36;Gold&Silver e2b33c aab4c0;Bronze&Steel b9773f 6d7b8a;Ruby&Pearl f4efe6 a3263a;
Sapphire&Snow f7fbff 2b4c9b;Emerald&Cream f4ecd0 1f7a55;Amber&Onyx e9a23b 26262a;Rose&Plum f3b9c8 5d2a55;
Sand&Cocoa e8d3a8 5b3a29;Ice&Navy cdeeff 1d2f5c;Lime&Violet c6e94a 55308d;Coral&Teal ff8f75 14666a;
Cherry&Maple e9c48a 8c2f24;Cyan&Magenta 35d6e8 b0207f;Stone&Charcoal cfcac0 45484f"""
FINISHES = {"Gloss": (.35, .75, 150, 18), "Matte": (.5, .55, 20, 4), "Metal": (.2, .85, 230, 9),
            "Porcelain": (.6, .45, 190, 40)}
PIECE_SETS = {}
for _item in _PAIRS.split(";"):
    _n, _w, _k = _item.split()
    for _f in FINISHES:
        PIECE_SETS[f"{_n} ({_f})"] = ("#" + _w, "#" + _k, _f)

# Lathe profiles: (height, radius) on a 100 x 140 canvas
PROFILE = {
    1: [(0, 30), (10, 30), (14, 23), (22, 20), (46, 10), (50, 18), (55, 9), (58, 8)],
    2: [(0, 32), (10, 32), (16, 25), (26, 22), (30, 18)],
    3: [(0, 33), (10, 33), (16, 24), (24, 21), (56, 9), (60, 17), (66, 9)],
    4: [(0, 34), (11, 34), (17, 27), (26, 23), (60, 19), (66, 28), (84, 28)],
    5: [(0, 36), (11, 36), (18, 27), (26, 23), (76, 11), (81, 21), (86, 13), (108, 25)],
    6: [(0, 37), (11, 37), (18, 28), (28, 23), (82, 13), (87, 23), (92, 15), (106, 22), (112, 15)],
}


def piece3d(kind, color, height, finish="Gloss"):
    """Render a shaded 3D-style piece. kind is python-chess 1..6."""
    k = 2
    Y = lambda h: (132 - h) * k
    mask = Image.new("L", (100 * k, 140 * k), 0)
    d = ImageDraw.Draw(mask)

    def oval(h, rx, ry, x=50):
        d.ellipse([(x - rx) * k, Y(h + ry), (x + rx) * k, Y(h - ry)], fill=255)

    prof = PROFILE[kind]
    for (h0, r0), (h1, r1) in zip(prof, prof[1:]):
        d.polygon([((50 - r0) * k, Y(h0)), ((50 + r0) * k, Y(h0)),
                   ((50 + r1) * k, Y(h1)), ((50 - r1) * k, Y(h1))], fill=255)
    oval(prof[0][0], prof[0][1], 7)
    if kind == 1:
        oval(70, 15, 15)
    elif kind == 2:
        pts = [(30, 28), (36, 52), (46, 66), (24, 62), (20, 74), (42, 92), (48, 108), (56, 96),
               (70, 86), (76, 62), (70, 28)]
        d.polygon([(x * k, Y(h)) for x, h in pts], fill=255)
    elif kind == 3:
        oval(84, 15, 21)
        oval(108, 6, 6)
    elif kind == 4:
        for x in (35, 57):
            d.rectangle([x * k, Y(90), (x + 8) * k, Y(75)], fill=0)
    elif kind == 5:
        for x, h in ((27, 112), (38, 116), (50, 119), (62, 116), (73, 112)):
            oval(h, 6, 6, x)
    else:
        d.rectangle([46 * k, Y(131), 54 * k, Y(108)], fill=255)
        d.rectangle([39 * k, Y(126), 61 * k, Y(119)], fill=255)

    base = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    body = Image.new("RGBA", mask.size)
    ambient, diffuse, spec, power = FINISHES.get(finish, FINISHES["Gloss"])
    px, mp = body.load(), mask.load()
    for y in range(mask.height):
        xs = [x for x in range(mask.width) if mp[x, y]]
        if not xs:
            continue
        mid, half = (xs[0] + xs[-1]) / 2, max((xs[-1] - xs[0]) / 2, 1)
        for x in xs:
            t = (x - mid) / half
            lit = max(0, -.5 * t + .86 * math.sqrt(max(0, 1 - t * t)))
            px[x, y] = tuple(min(255, int(c * (ambient + diffuse * lit) + spec * lit ** power)) for c in base) + (255,)
    draw = ImageDraw.Draw(body)
    shade = tuple(int(c * .5) for c in base) + (255,)
    for h, r in prof[1:-1]:   # turned rings give depth
        draw.arc([(50 - r) * k, Y(h + r * .22), (50 + r) * k, Y(h - r * .22)], 0, 180, fill=shade, width=k)
    if kind == 2:
        draw.ellipse([40 * k, Y(88), 46 * k, Y(82)], fill=shade)
    if kind == 3:
        draw.line([46 * k, Y(96), 58 * k, Y(82)], fill=shade, width=2 * k)
    rim = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(5)), mask)
    body.paste((30, 30, 30, 255) if sum(base) > 380 else (210, 210, 220, 255), (0, 0), rim)
    return body.resize((max(1, int(height * 100 / 140)), height), Image.LANCZOS)


class App:
    def __init__(self, root):
        self.root = root
        root.title("Balasubramanian Chidambaram Chess")
        root.resizable(False, False)           # fixed layout
        try:
            self.cfg = {**DEFAULTS, **json.loads(CFG.read_text())}
        except (OSError, ValueError):
            self.cfg = {**DEFAULTS, "images": {}}
        try:
            from google import genai
            self.client = genai.Client(http_options={"timeout": 60000})  # milliseconds
        except Exception:
            self.client = None
        self.board = chess.Board()
        self.view, self.sel, self.hint = 0, None, []
        self.flip, self.busy, self.gen, self.timer = False, False, 0, None
        self.q, self.cache = queue.Queue(), {}
        self.build()
        self.draw()
        self.poll()

    # ---------- layout ----------
    def build(self):
        left, right = ttk.Frame(self.root, padding=8), ttk.Frame(self.root, padding=8)
        left.grid(row=0, column=0)
        right.grid(row=0, column=1, sticky="n")
        self.status = ttk.Label(left, font=("Helvetica", 15, "bold"))
        self.status.pack(anchor="w")
        self.cv = tk.Canvas(left, width=W, height=H, highlightthickness=0, bg="#dfe4ea")
        self.cv.pack()
        self.cv.bind("<Button-1>", self.click)

        self.time = tk.Scale(left, from_=0, to=0, orient="horizontal", length=W, label="Time (move)", command=self.scrub)
        self.time.pack()
        bar = ttk.Frame(left)
        bar.pack()
        self.tilt = tk.Scale(bar, from_=10, to=60, orient="horizontal", length=W // 2, label="3D tilt", command=lambda _: self.draw())
        self.tilt.set(38)
        self.tilt.pack(side="left")
        self.rotate = tk.Scale(bar, from_=-180, to=180, orient="horizontal", length=W // 2, label="Rotate board", command=lambda _: self.draw())
        self.rotate.pack(side="left")

        def combo(values):
            c = ttk.Combobox(right, values=values, state="readonly", width=36)
            c.current(0)
            c.pack(pady=2)
            return c

        def buttons(*items):
            f = ttk.Frame(right)
            f.pack(pady=2, fill="x")
            for text, cmd in items:
                ttk.Button(f, text=text, command=cmd).pack(side="left", expand=True, fill="x")

        self.mode = combo(["Play", "Learn"])
        self.opp = combo(["Vs Gemini (you are White)", "Two players"])
        self.level = combo(["intermediate", "beginner", "strong"])
        self.promo = combo(["Promote: queen", "Promote: rook", "Promote: bishop", "Promote: knight"])
        self.mode.bind("<<ComboboxSelected>>", lambda _: self.draw())
        self.opp.bind("<<ComboboxSelected>>", lambda _: self.new())
        buttons(("New game", self.new), ("Undo", self.undo), ("Replay", self.replay), ("Flip", self.do_flip))

        buttons(("Save game", self.save_game), ("Load game", self.load_game), ("Play from here", self.play_here))
        self.coach = tk.Text(right, width=40, height=9, wrap="word", state="disabled")
        self.coach.pack(pady=4)
        buttons(("Hint", self.get_hint),
                ("Explain", lambda: self.ask("Explain this position in under 90 words: threats and a plan.")),
                ("Opening", lambda: self.ask("Teach one opening that fits these moves, under 120 words.")))
        self.entry = ttk.Entry(right, width=39)
        self.entry.pack(pady=2)
        self.entry.bind("<Return>", lambda _: self.question())
        buttons(("Ask coach", self.question))
        buttons(*[(f"{k.title()} color", lambda k=k: self.color(k)) for k in ("light", "dark")])
        buttons(*[(f"{k.title()} pieces", lambda k=k: self.color(k)) for k in ("white", "black")])
        buttons(("Frame color", lambda: self.color("frame")))
        ttk.Label(right, text=f"Board theme ({len(THEMES)}) and piece style ({len(PIECE_SETS)})").pack()
        self.themes, self.sets = combo(list(THEMES)), combo(list(PIECE_SETS))
        self.themes.bind("<<ComboboxSelected>>", lambda _: self.theme(self.themes.get()))
        self.sets.bind("<<ComboboxSelected>>", lambda _: self.piece_set(self.sets.get()))
        buttons(("Surprise me", self.surprise))
        self.which = combo([f"{c} {chess.piece_name(t)}" for c in ("white", "black") for t in chess.PIECE_TYPES])
        buttons(("Choose image", self.image), ("Reset looks", self.reset))
        self.say("Make a move to begin. Choose Learn for coaching.")

    # ---------- 3D projection ----------
    def project(self, u, v, h=0.0):
        """Board point (u, v in 0..8, height h) to screen x, y, perspective factor."""
        yaw = math.radians(self.rotate.get() + (180 if self.flip else 0))
        a = math.radians(self.tilt.get())
        x, z = u - 4, v - 4
        x, z = x * math.cos(yaw) - z * math.sin(yaw), x * math.sin(yaw) + z * math.cos(yaw)
        f = 18 / (18 - (z * math.sin(a) + h * math.cos(a)))
        unit = SQ / (1 + .3 * abs(math.sin(2 * yaw))) * f
        return W / 2 + x * unit, H / 2 + 12 + (z * math.cos(a) - h * math.sin(a)) * unit, unit

    def quad(self, pts, h=0.0):
        return [c for u, v in pts for c in self.project(u, v, h)[:2]]

    def square(self, col, row):
        return chess.square(col, 7 - row)

    def shown(self):
        if self.view == len(self.board.move_stack):
            return self.board
        b = chess.Board()
        for m in self.board.move_stack[:self.view]:
            b.push(m)
        return b

    def picture(self, piece, size):
        color = "white" if piece.color else "black"
        path = self.cfg["images"].get(f"{color} {chess.piece_name(piece.piece_type)}")
        key = (path or piece.piece_type, self.cfg[color], size, self.cfg["finish"])
        if key not in self.cache:
            try:
                if path:
                    img = Image.open(path).convert("RGBA")
                    img.thumbnail((size, size))
                else:
                    img = piece3d(piece.piece_type, self.cfg[color], size, self.cfg["finish"])
            except OSError:
                img = piece3d(piece.piece_type, self.cfg[color], size, self.cfg["finish"])
            if len(self.cache) > 600:
                self.cache.clear()
            self.cache[key] = ImageTk.PhotoImage(img)
        return self.cache[key]

    def draw(self, anim=None):
        if not hasattr(self, "coach"):
            return
        b, cv = self.shown(), self.cv
        cv.delete("all")
        last = b.move_stack[-1] if b.move_stack else None
        targets = [m.to_square for m in b.legal_moves if m.from_square == self.sel]
        edge = [(-.4, -.4), (8.4, -.4), (8.4, 8.4), (-.4, 8.4)]
        sides = []
        for i in range(4):     # slab walls, farthest first
            (u0, v0), (u1, v1) = edge[i], edge[(i + 1) % 4]
            pts = (self.quad([(u0, v0), (u1, v1)]) + self.quad([(u1, v1), (u0, v0)], -.55))
            sides.append((sum(pts[1::2]), i, pts))
        for _, i, pts in sorted(sides):
            f = self.cfg["frame"]
            dim = "#%02x%02x%02x" % tuple(int(int(f[j:j + 2], 16) * (.45 + .1 * i)) for j in (1, 3, 5))
            cv.create_polygon(pts, fill=dim, outline="#222")
        cv.create_polygon(self.quad(edge), fill=self.cfg["frame"], outline="#222")
        pieces = []
        for row in range(8):
            for col in range(8):
                s = self.square(col, row)
                fill = self.cfg["light" if (row + col) % 2 == 0 else "dark"]
                if last and s in (last.from_square, last.to_square):
                    fill = "#d9c75a"
                outline = "#ffb000" if s == self.sel else "#e0457b" if s in self.hint else ""
                cv.create_polygon(self.quad([(col, row), (col + 1, row), (col + 1, row + 1), (col, row + 1)]),
                                  fill=fill, outline=outline, width=4 if outline else 0)
                if s in targets and self.mode.get() == "Learn":
                    cx, cy, _ = self.project(col + .5, row + .5)
                    cv.create_oval(cx - 9, cy - 6, cx + 9, cy + 6, fill="#0b7a3b", outline="")
                p = b.piece_at(s)
                if p:
                    u, v, lift = col + .5, row + .5, 0
                    if anim and s == anim[0].to_square:
                        m, t = anim
                        u0, v0 = chess.square_file(m.from_square) + .5, 7.5 - chess.square_rank(m.from_square)
                        u, v, lift = u0 + (u - u0) * t, v0 + (v - v0) * t, math.sin(math.pi * t)
                    cx, cy, unit = self.project(u, v)
                    pieces.append((cy, cx, unit, lift, p))
        # captured pieces: each player's losses stand in a tray on that player's right
        lost, replayed = {True: [], False: []}, chess.Board()
        for m in b.move_stack:
            if replayed.is_capture(m):
                victim = (chess.Piece(chess.PAWN, not replayed.turn) if replayed.is_en_passant(m)
                          else replayed.piece_at(m.to_square))
                lost[victim.color].append(victim)
            replayed.push(m)
        for color, taken in lost.items():
            mirror = (lambda u, v: (u, v)) if color else (lambda u, v: (8 - u, 8 - v))
            tray = [mirror(u, v) for u, v in ((8.55, 4.1), (10.15, 4.1), (10.15, 8.4), (8.55, 8.4))]
            cv.create_polygon(self.quad(tray), fill=self.cfg["frame"], outline="#222")
            for n, p in enumerate(taken):
                col, row = divmod(n, 8)
                cx, cy, unit = self.project(*mirror(8.95 + .75 * col, 8.0 - .5 * row))
                pieces.append((cy, cx, unit * .72, 0, p))
        for i, name in enumerate("abcdefgh"):
            for u, v, text in ((i + .5, 8.2, name), (-.2, i + .5, str(8 - i))):
                cv.create_text(*self.project(u, v)[:2], text=text, fill="#fff", font=("Helvetica", 9, "bold"))
        for cy, cx, unit, lift, p in sorted(pieces, key=lambda t: t[0]):
            cv.create_oval(cx - unit * .34, cy - unit * .14, cx + unit * .38, cy + unit * .2,
                           fill="#222", outline="", stipple="gray50")
            cv.create_image(cx, cy + unit * .14 - lift * unit * .8, image=self.picture(p, int(unit * 1.35)), anchor="s")
        outcome = b.outcome(claim_draw=True)
        side = "White" if b.turn else "Black"
        if outcome:
            text = f"{outcome.termination.name.replace('_', ' ').title()} {outcome.result()}"
        else:
            text = f"{side} to move" + (" (check)" if b.is_check() else "")
        if self.view < len(self.board.move_stack):
            text = f"Replay, move {self.view}: {text}"
        self.status.config(text=text + (" ... Gemini is thinking" if self.busy else ""))
        self.time.config(to=len(self.board.move_stack))
        self.time.set(self.view)

    def animate(self, move, step=1):
        if not self.board.move_stack or self.board.peek() != move or self.view != len(self.board.move_stack):
            return self.draw()
        self.draw((move, step / 10))
        if step < 10:
            self.root.after(25, self.animate, move, step + 1)

    # ---------- save / load ----------
    def save_game(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile="mygame.json",
                                            filetypes=[("Saved game", "*.json")])
        if not path:
            return
        state = {"moves": [m.uci() for m in self.board.move_stack], "view": self.view, "flip": self.flip,
                 "rotate": self.rotate.get(), "tilt": self.tilt.get(), "mode": self.mode.current(),
                 "opp": self.opp.current(), "level": self.level.current()}
        try:
            Path(path).write_text(json.dumps(state))
            self.say(f"Game saved to {path}")
        except OSError as err:
            messagebox.showerror("Save failed", str(err))

    def load_game(self):
        path = filedialog.askopenfilename(filetypes=[("Saved game", "*.json")])
        if not path:
            return
        try:
            state = json.loads(Path(path).read_text())
            board = chess.Board()
            for uci in state["moves"]:
                board.push_uci(uci)
            view = max(0, min(int(state["view"]), len(board.move_stack)))
        except (OSError, ValueError, KeyError, TypeError) as err:
            return messagebox.showerror("Cannot load this file", str(err))
        self.stop()
        self.board, self.view, self.flip = board, view, bool(state.get("flip"))
        for name in ("mode", "opp", "level"):
            getattr(self, name).current(state.get(name, 0))
        self.rotate.set(state.get("rotate", 0))
        self.tilt.set(state.get("tilt", 35))
        self.say("Game loaded." + (" Press 'Play from here' to continue from this move."
                                    if view < len(board.move_stack) else " Carry on playing."))
        self.draw()
        self.resume()

    def play_here(self):
        self.stop()
        while len(self.board.move_stack) > self.view:
            self.board.pop()
        self.draw()
        self.resume()

    def resume(self):
        """If it is Gemini's turn at the live position, let it move."""
        if (self.view == len(self.board.move_stack) and self.opp.current() == 0 and self.board.move_stack
                and not self.board.turn and not self.board.is_game_over(claim_draw=True)):
            m = self.board.pop()
            san = self.board.san(m)
            self.board.push(m)
            self.reply(san)

    def piece_set(self, name):
        self.cfg["white"], self.cfg["black"], self.cfg["finish"] = PIECE_SETS[name]
        self.save()

    def surprise(self):
        self.themes.set(random.choice(list(THEMES)))
        self.sets.set(random.choice(list(PIECE_SETS)))
        self.theme(self.themes.get())
        self.piece_set(self.sets.get())

    def theme(self, name):
        self.cfg["light"], self.cfg["dark"], self.cfg["frame"] = THEMES[name]
        self.save()

    # ---------- play ----------
    def click(self, e):
        if self.busy or self.view < len(self.board.move_stack) or self.board.is_game_over(claim_draw=True):
            return
        if self.opp.current() == 0 and not self.board.turn:
            return
        for row in range(8):
            for col in range(8):
                pts = self.quad([(col, row), (col + 1, row), (col + 1, row + 1), (col, row + 1)])
                xy = list(zip(pts[::2], pts[1::2]))
                sides = [(x1 - x0) * (e.y - y0) - (y1 - y0) * (e.x - x0)
                         for (x0, y0), (x1, y1) in zip(xy, xy[1:] + xy[:1])]
                if all(c >= 0 for c in sides) or all(c <= 0 for c in sides):
                    return self.tap(self.square(col, row))

    def tap(self, s):
        if self.sel is not None:
            promo = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)[self.promo.current()]
            for m in self.board.legal_moves:
                if m.from_square == self.sel and m.to_square == s and m.promotion in (None, promo):
                    return self.move(m)
        p = self.board.piece_at(s)
        self.sel = s if p and p.color == self.board.turn else None
        self.draw()

    def move(self, m):
        san = self.board.san(m)
        self.board.push(m)
        self.view, self.sel, self.hint = len(self.board.move_stack), None, []
        self.animate(m)
        if self.opp.current() == 0 and not self.board.turn and not self.board.is_game_over(claim_draw=True):
            self.reply(san)
        elif self.mode.get() == "Learn":
            self.ask(f"Explain the move {san} in under 60 words: idea and danger.")

    # ---------- LLM brain (network runs off the UI thread) ----------
    def llm(self, task, done):
        self.gen += 1
        gen = self.gen
        history = chess.Board().variation_san(self.board.move_stack) or "none"
        legal = " ".join(self.board.san(m) for m in self.board.legal_moves)
        prompt = (f"You are a chess coach. FEN: {self.board.fen()}. Moves: {history}. "
                  f"Legal moves now: {legal}. Plain text, no markdown. {task}")

        def work():
            try:
                if not self.client:
                    raise RuntimeError("Gemini not set up: install google-genai and set GEMINI_API_KEY.")
                out = self.client.models.generate_content(model=MODEL, contents=prompt).text or ""
            except Exception as err:
                out = err
            self.q.put((gen, done, out))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.q.empty():
            gen, done, out = self.q.get()
            if gen == self.gen:                # drop stale answers
                done(out)
        self.root.after(100, self.poll)

    def parse(self, out):
        """Return (legal move, reason) or (None, error text)."""
        try:
            data = json.loads(out[out.index("{"):out.rindex("}") + 1])
            return self.board.parse_san(data["move"]), data.get("why", "")
        except Exception:
            return None, str(out)[:200]

    def reply(self, last):
        self.busy = True
        self.draw()

        def done(out):
            m, why = self.parse(out)
            if m is None:
                legal = list(self.board.legal_moves)
                m = random.choice([x for x in legal if self.board.is_capture(x)] or legal)
                why = f"(Random fallback move. Gemini error: {why})"
            live = self.view == len(self.board.move_stack)
            self.say(f"{self.board.san(m)}: {why}")
            self.board.push(m)
            self.busy = False
            if live:
                self.view = len(self.board.move_stack)
            self.animate(m)

        extra = " Also judge White's last move and say what was better." if self.mode.get() == "Learn" else ""
        self.llm(f"Play Black at {self.level.get()} level. White just played {last}.{extra} "
                 'Reply only with JSON {"move":"a legal move","why":"under 40 words"}', done)

    def ask(self, task):
        if self.busy:
            return
        self.say("Thinking...")
        self.llm(task, lambda out: self.say(str(out)))

    def question(self):
        if self.entry.get().strip():
            self.ask("Student asks: " + self.entry.get().strip() + " Answer briefly.")

    def get_hint(self):
        if self.busy or self.view < len(self.board.move_stack) or self.board.is_game_over():
            return
        fen = self.board.fen()

        def done(out):
            if fen != self.board.fen():
                return
            m, why = self.parse(out)
            if m is None:
                return self.say("No usable hint: " + why)
            self.hint = [m.from_square, m.to_square]
            self.say(f"{self.board.san(m)}: {why}")
            self.draw()

        self.say("Looking for a good move...")
        self.llm('Reply only with JSON {"move":"best legal move","why":"under 40 words"}', done)

    def say(self, text):
        self.coach.config(state="normal")
        self.coach.delete("1.0", "end")
        self.coach.insert("end", text)
        self.coach.config(state="disabled")

    # ---------- controls ----------
    def stop(self):
        self.gen += 1
        self.busy, self.sel, self.hint = False, None, []
        if self.timer:
            self.root.after_cancel(self.timer)
            self.timer = None

    def new(self):
        self.stop()
        self.board.reset()
        self.view = 0
        self.say("New game. White moves first.")
        self.draw()

    def undo(self):
        self.stop()
        if self.board.move_stack:
            self.board.pop()
        if self.opp.current() == 0 and not self.board.turn and self.board.move_stack:
            self.board.pop()
        self.view = len(self.board.move_stack)
        self.draw()

    def scrub(self, value):
        if int(value) != self.view:
            self.view, self.sel, self.hint = int(value), None, []
            self.draw()

    def replay(self):
        if self.timer:
            self.root.after_cancel(self.timer)
        self.view, self.sel, self.hint = 0, None, []

        def step():
            self.draw()
            if self.view < len(self.board.move_stack):
                self.view += 1
                self.timer = self.root.after(700, step)
            else:
                self.timer = None
                self.draw()

        step()

    def do_flip(self):
        self.flip = not self.flip
        self.draw()

    def save(self):
        try:
            CFG.write_text(json.dumps(self.cfg))
        except OSError as err:
            messagebox.showwarning("Settings not saved", str(err))
        self.draw()

    def color(self, key):
        chosen = colorchooser.askcolor(self.cfg[key])[1]
        if chosen:
            self.cfg[key] = chosen
            self.save()

    def image(self):
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.webp")])
        if path:
            self.cfg["images"][self.which.get()] = path
            self.save()

    def reset(self):
        self.cfg = {**DEFAULTS, "images": {}}
        self.save()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
