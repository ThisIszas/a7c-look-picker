"""Render a 640x480 pixel mock of the new LOOK page (for review before flashing)."""
from PIL import Image, ImageDraw, ImageFont

W, H = 640, 480
STRIP_X1, STRIP_Y0, STRIP_STEP, STRIP_CELL_H = 152, 12, 46, 42
VIS = 9
FONT = r"C:\Windows\Fonts\msyh.ttc"

names = ["冷調標準", "通透人像", "中性負片", "膠片暖調", "電影清冷",
         "電影暖調(預設)", "zv1m2-in", "zv1m2-sh", "ClassicChrome",
         "ClassicNeg", "NostalgicNeg", "Astia", "Velvia", "ProNegHi",
         "ProNegStd", "Provia", "GR_Positive", "GR_Negative"]

img = Image.new("RGB", (W, H), (44, 52, 60))
d = ImageDraw.Draw(img)

# fake live view: soft gradient so the clear area is obvious in the mock
for y in range(H):
    for_x = int(60 + 40 * (y / H))
    d.line([(152, y), (W, y)], fill=(for_x, for_x + 12, for_x + 22))

f_small = ImageFont.truetype(FONT, 13)
f_name = ImageFont.truetype(FONT, 15)
f_title = ImageFont.truetype(FONT, 20)

# strip
d.rectangle([0, 0, STRIP_X1, H], fill=(6, 8, 11))
d.rectangle([STRIP_X1 - 2, 0, STRIP_X1, H], fill=(54, 62, 74))

sel, top = 3, 0          # demo: item 03 selected, window at top
for row in range(VIS):
    idx = top + row
    y = STRIP_Y0 + row * STRIP_STEP
    cell = (30, 36, 46) if idx == sel - 1 else (19, 23, 30)
    d.rounded_rectangle([8, y, STRIP_X1 - 12, y + STRIP_CELL_H], 2, fill=cell)
    d.rectangle([8, y, 12, y + STRIP_CELL_H], fill=(234, 106, 28) if idx == sel - 1 else (68, 76, 90))
    label = names[idx] if idx < len(names) else "關閉 Look"
    d.text((22, y + 9), label, font=f_small, fill=(230, 236, 242))

# bottom bar
d.rectangle([STRIP_X1, 444, W, H], fill=(6, 8, 11))
d.text((STRIP_X1 + 10, 450), "點選項目", font=f_small, fill=(200, 212, 224))
d.text((STRIP_X1 + 160, 450), "選中即時生效", font=f_small, fill=(200, 212, 224))
d.text((W - 132, 450), "長按 MENU 退出", font=f_small, fill=(200, 212, 224))

# header
d.text((STRIP_X1 + 18, 8), "創意 LOOK", font=f_title, fill=(235, 240, 246))
d.rectangle([STRIP_X1 + 18, 42, STRIP_X1 + 72, 45], fill=(234, 106, 28))
d.text((STRIP_X1 + 18, 50), "03  中性負片", font=f_name, fill=(235, 240, 246))
d.line([(STRIP_X1 + 18, 76), (W - 36, 76)], fill=(58, 66, 78))

d.text((STRIP_X1 + 20, 420), "← 右侧整片为实时取景（本层不绘制，原样透出）",
       font=f_small, fill=(250, 200, 140))

img.save(r"C:\Users\z\Doubao\chats\2026-11-27\new-chat\a7c-look-picker\docs\images\look-page-2.0-mock.png")
print("ok")
