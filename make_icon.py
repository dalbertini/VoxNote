# -*- coding: utf-8 -*-
"""Génère le logo VoxNote (variante C : bulle de dictée + micro)
en PNG transparent 48 et 256 px, et en .ico multi-tailles.

Usage :
    pip install pillow
    python make_icon.py
"""
from PIL import Image, ImageDraw

N = 2048          # dessin en très grande taille (anti-aliasing)
S = N / 48.0      # échelle depuis la grille 48x48


def lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


# --- dégradé vertical vert clair -> vert profond -----------------------
C_TOP = (82, 183, 136, 255)      # #52b788
C_BOT = (27, 67, 50, 255)        # #1b4332
grad = Image.new("RGBA", (N, N))
d = ImageDraw.Draw(grad)
for y in range(N):
    d.line([(0, y), (N, y)], fill=lerp(C_TOP, C_BOT, y / N))

# --- masque : bulle arrondie + pointe ----------------------------------
mask = Image.new("L", (N, N), 0)
m = ImageDraw.Draw(mask)
m.rounded_rectangle([3 * S, 4 * S, 45 * S, 38 * S], radius=6 * S, fill=255)
m.polygon([(18 * S, 37.5 * S), (30 * S, 37.5 * S), (24 * S, 46 * S)],
          fill=255)

bubble = grad.copy()
bubble.putalpha(mask)

# --- image finale -------------------------------------------------------
img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
img.alpha_composite(bubble)

w = ImageDraw.Draw(img)
WHITE = (255, 255, 255, 255)

# micro : capsule
w.rounded_rectangle([20.6 * S, 10.5 * S, 27.4 * S, 23.5 * S],
                    radius=3.4 * S, fill=WHITE)
# micro : arceau (demi-cercle inférieur, centre (24,19), rayon 9.5)
w.arc([14.5 * S, 9.5 * S, 33.5 * S, 28.5 * S],
      start=0, end=180, fill=WHITE, width=int(2.2 * S))
w.line([24 * S, 28.7 * S, 24 * S, 33 * S], fill=WHITE,
       width=int(2.2 * S))
w.line([24 * S, 33 * S, 24 * S, 33.1 * S], fill=WHITE, width=1)  # raccord
# micro : base
w.line([19.5 * S, 34.8 * S, 28.5 * S, 34.8 * S], fill=WHITE,
       width=int(2.2 * S))

# --- export ------------------------------------------------------------
img.resize((256, 256), Image.LANCZOS).save("logo_256.png")
img.resize((48, 48), Image.LANCZOS).save("logo_48.png")
img.resize((256, 256), Image.LANCZOS).save(
    "logo.ico",
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
           (128, 128), (256, 256)])
print("OK : logo_48.png, logo_256.png, logo.ico generes.")
