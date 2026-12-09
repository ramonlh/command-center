"""Genera el icono de la aplicación (linux-command-center.png, 256×256).

Solo hace falta al cambiar el diseño; necesita Pillow (python3-pil), que la
aplicación no usa. Ejecutar desde la raíz del proyecto:
    python3 herramientas/crear_icono.py
Diseño: ventana de terminal oscura con el semáforo de la app (verde, ámbar,
rojo) en la barra superior y el indicador «>_».
"""
from pathlib import Path
from PIL import Image, ImageDraw

S = 1024  # se dibuja grande y se reduce para suavizar los bordes
OUT = Path(__file__).resolve().parent.parent / "linux-command-center.png"

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

# Fondo: cuadrado redondeado con degradado vertical azul pizarra.
grad = Image.new("RGBA", (S, S))
gd = ImageDraw.Draw(grad)
top, bottom = (44, 62, 84), (22, 31, 44)
for y in range(S):
    t = y / (S - 1)
    gd.line([(0, y), (S, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
mask = Image.new("L", (S, S), 0)
m = 40  # margen
ImageDraw.Draw(mask).rounded_rectangle([m, m, S - m, S - m], radius=200, fill=255)
img.paste(grad, (0, 0), mask)
d = ImageDraw.Draw(img)

# Barra de título del terminal y su línea inferior.
d.rounded_rectangle([m, m, S - m, 250], radius=200, fill=(58, 79, 104, 255))
d.rectangle([m, 170, S - m, 250], fill=(58, 79, 104, 255))
d.line([(m, 250), (S - m, 250)], fill=(30, 42, 57, 255), width=8)

# Semáforo: verde, ámbar y rojo, como los niveles de riesgo de la app.
for i, color in enumerate([(67, 160, 71), (242, 169, 0), (229, 57, 53)]):
    cx, cy, r = 170 + i * 120, 148, 42
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (255,))

# Indicador «>» verde y cursor «_» claro.
green = (102, 217, 112, 255)
d.line([(215, 420), (430, 590), (215, 760)], fill=green, width=96, joint="curve")
for x, y in [(215, 420), (215, 760)]:
    d.ellipse([x - 48, y - 48, x + 48, y + 48], fill=green)
d.rounded_rectangle([500, 720, 800, 800], radius=30, fill=(232, 240, 247, 255))

img.resize((256, 256), Image.LANCZOS).save(OUT)
print(f"Icono guardado en {OUT}")
