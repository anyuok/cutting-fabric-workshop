from PIL import Image

path = r"C:\Users\EDY\.cursor\projects\e-Nine-Cats-tailoring-clothes-plugin-v2\assets\image-b27dcf69-9dcd-4700-9dd3-d59c9301039f.png"
im = Image.open(path).convert("RGB")
w, h = im.size
col = w // 2


def kind(p):
    if p[0] > 248 and p[1] > 248 and p[2] > 248:
        return "W"
    if abs(p[0] - 6) < 18 and abs(p[1] - 59) < 24 and abs(p[2] - 53) < 24:
        return "B"
    return "O"


prev = None
for y in range(h):
    p = im.getpixel((col, y))
    k = kind(p)
    if k != prev:
        print(y, k, p)
        prev = k

print("--- card x at y=200 ---")
y = 200
prev = None
for x in range(w):
    p = im.getpixel((x, y))
    k = "W" if p[0] > 240 and p[1] > 240 and p[2] > 240 else "D"
    if k != prev:
        print(x, k, p)
        prev = k
print("--- title row y=155 sample ---")
for x in range(300, 700, 8):
    print(x, im.getpixel((x, 155)), im.getpixel((x, 168)))
print("--- dark greens ---")
greens = {}
blues = {}
for y in range(h):
    for x in range(w):
        r, g, b = im.getpixel((x, y))
        if g > r + 15 and g > b + 10 and r < 90 and g < 140:
            greens[(r, g, b)] = greens.get((r, g, b), 0) + 1
        if b > r + 40 and b > g + 20 and b > 80:
            blues[(r, g, b)] = blues.get((r, g, b), 0) + 1
print("greens", sorted(greens.items(), key=lambda item: -item[1])[:12])
print("blues", sorted(blues.items(), key=lambda item: -item[1])[:12])
print("--- unique other colors near center ---")
seen = {}
for y in range(h):
    for x in range(w // 2 - 180, w // 2 + 180):
        p = im.getpixel((x, y))
        if kind(p) == "O":
            seen[p] = seen.get(p, 0) + 1
top = sorted(seen.items(), key=lambda item: -item[1])[:25]
for color, count in top:
    print(color, count)
