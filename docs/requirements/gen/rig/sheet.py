"""python sheet.py OUT.png name1 name2 ... : a contact sheet of raw pictures (400 px wide each, 4 per row) to look at before anything is kept."""
import sys
from PIL import Image
RAW = "C:/dev/encore-shots-rig/raw/"
out, names = sys.argv[1], sys.argv[2:]
W = 400
ims = []
for n in names:
    im = Image.open(RAW + n + ".png").convert("RGB")
    im = im.resize((W, round(im.height * W / im.width)))
    ims.append((n, im))
H = max(i.height for _, i in ims)
rows = (len(ims) + 3) // 4
sheet = Image.new("RGB", (4 * (W + 6) + 6, rows * (H + 6) + 6), (80, 80, 80))
for k, (n, im) in enumerate(ims):
    sheet.paste(im, (6 + (k % 4) * (W + 6), 6 + (k // 4) * (H + 6)))
sheet.save(out)
print(len(ims), "pictures,", sheet.size)
