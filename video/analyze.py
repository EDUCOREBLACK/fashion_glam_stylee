from pathlib import Path

import numpy as np
from PIL import Image

print("captura                      tamano        brillo  borde-der")
for path in sorted(Path("video/captures").glob("*.png")):
    image = Image.open(path).convert("L")
    pixels = np.asarray(image)
    print(
        f"{path.name:28} {image.size[0]}x{image.size[1]}  "
        f"{pixels.mean():6.1f}  {pixels[:, -12:].mean():6.1f}"
    )

print()
print("fotograma     brillo    top     bottom")
for path in sorted(Path("video/frames").glob("*.jpg"), key=lambda p: float(p.stem[2:])):
    pixels = np.asarray(Image.open(path).convert("L"))
    print(
        f"{path.name:12} {pixels.mean():6.1f} {pixels[:80, :].mean():6.1f} "
        f"{pixels[-300:, :].mean():6.1f}"
    )

# Revisa si el borde derecho parece una barra de desplazamiento.
print()
for path in sorted(Path("video/captures").glob("*.png")):
    pixels = np.asarray(Image.open(path).convert("RGB"))
    edge = pixels[:, -16:, :]
    same = np.all(edge == edge[:, :1, :], axis=2).mean()
    print(f"{path.name:28} borde uniforme: {same:.0%}")
