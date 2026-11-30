"""Render a 640x480 pixel mock of the v2.0 LOOK page (for review / README)."""
from PIL import Image, ImageDraw, ImageFont

W, H = 640, 480
STRIP_X1 = 152
STRIP_Y0, STRIP_STEP, STRIP_CELL_H = 8, 42, 38
VIS = 7
FONT = r"C:\Windows\Fonts\msyh.ttc"

names = ["ST 标准", "PT 人像", "NT 中性", "FL 胶片", "FL2",
         "FL3", "IN 即刻", "SH 高调", "ClassicChrome",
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
f_title = ImageFont.truetype(FONT, 19)

# strip
d.rectangle([0, 0, STRIP_X1, H], fill=(6, 8, 11))
d.rectangle([STRIP_X1 - 2, 0, STRIP_X1, H], fill=(54, 62, 74))

sel, top = 4, 0          # demo: item 04 selected, page 0
for row in range(VIS):
    idx = top + row
    y = STRIP_Y0 + row * STRIP_STEP
    cell = (30, 36, 46) if idx == sel - 1 else (19, 23, 30)
    d.rounded_rectangle([8, y, STRIP_X1 - 12, y + STRIP_CELL_H], 2, fill=cell)
    d.rectangle([8, y, 12, y + STRIP_CELL_H],
                fill=(234, 106, 28) if idx == sel - 1 else (68, 76, 90))
    label = names[idx] if idx < len(names) else "关闭 Look"
    d.text((22, y + 8), label, font=f_small, fill=(230, 236, 242))

# paging + exit keys, full width under the strip
for (y0, y1, text) in ((302, 344, "上一页"), (348, 390, "下一页"), (396, 474, "离开")):
    d.rounded_rectangle([4, y0, STRIP_X1 - 4, y1], 3, fill=(19, 23, 30))
    tw = d.textlength(text, font=f_small)
    d.text((4 + ((STRIP_X1 - 8) - tw) / 2, y0 + (y1 - y0 - 16) / 2), text,
           font=f_small, fill=(230, 236, 242))

# bottom bar
d.rectangle([STRIP_X1, 444, W, H], fill=(6, 8, 11))
d.text((STRIP_X1 + 20, 450), "点选项目", font=f_small, fill=(200, 212, 224))
d.text((STRIP_X1 + 150, 450), "选中即生效", font=f_small, fill=(200, 212, 224))
d.text((STRIP_X1 + 296, 450), "半按快门激活预览", font=f_small, fill=(200, 212, 224))

# header: title above the orange rule, then the current name
d.text((STRIP_X1 + 16, 8), "创意 LOOK", font=f_title, fill=(235, 240, 246))
d.rectangle([STRIP_X1 + 16, 40, STRIP_X1 + 70, 43], fill=(234, 106, 28))
d.text((STRIP_X1 + 16, 50), "04  FL 胶片", font=f_name, fill=(235, 240, 246))
d.line([(STRIP_X1 + 16, 76), (W - 16, 76)], fill=(58, 66, 78))

d.text((STRIP_X1 + 20, 420), "← 右侧整片为实时取景（本层不绘制，原样透出）",
       font=f_small, fill=(250, 200, 140))

img.save(r"C:\Users\z\Doubao\chats\2026-11-27\new-chat\a7c-look-picker\docs\images\look-page-2.0-mock.png")
print("ok")
