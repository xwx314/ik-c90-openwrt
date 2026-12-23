# -*- coding: utf-8 -*-
from PIL import Image, ImageDraw, ImageFont

SRC = r'C:\Users\Administrator\Documents\xwechat_files\q731348846_cf12\temp\RWTemp\2026-12\9e20f478899dc29eb19741386f9343c8\a9f1bdf09860665ef9bf61a029760a2a.jpg'
OUT = r'C:\Users\Administrator\WorkBuddy\2026-12-22-19-25-09\openwrt-ik-c90\wiring_guide.jpg'
FONT = r'C:\Windows\Fonts\msyh.ttc'

img = Image.open(SRC).convert('RGB')
W, H = img.size  # 1280x1706

def font(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except Exception:
        return ImageFont.load_default()

# UART pin hole centers (in original image coordinates)
uart_box = (900, 790, 985, 945)   # around the 4 gold holes
cx = 945
pin_ys = [830, 868, 906, 930]     # approximate top-to-bottom hole centers

# 1) draw red rectangle on full photo
draw = ImageDraw.Draw(img)
draw.rectangle(uart_box, outline=(255, 0, 0), width=6)

# 2) zoom-in crop for the inset panel
z = 5
crop_box = (855, 770, 1060, 975)
crop = img.crop(crop_box)
cw, ch = crop.size
crop = crop.resize((cw * z, ch * z), Image.LANCZOS)
crop = crop.crop((150, 80, 150 + 1000, 80 + 1000))  # center on the holes

inset_w, inset_h = 1000, 1000
canvas = Image.new('RGB', (1280, 1706), (18, 18, 18))
canvas.paste(img, (0, 0))

# inset at bottom-left area (over dark metal, safe zone)
ix, iy = 40, 1060
canvas.paste(crop, (ix, iy))
d = ImageDraw.Draw(canvas)

# frame around inset
d.rectangle((ix - 6, iy - 6, ix + inset_w + 6, iy + inset_h + 6), outline=(70, 200, 255), width=5)
d.text((ix, iy - 46), '串口座特写（USB 口正下方，4 孔竖排）', font=font(34), fill=(255, 220, 80))

# arrows on main photo: from label to red box
labels_main = [
    ('串口座\n(4孔)', 640, 860),
]
d.line((700, 865, uart_box[0] - 8, 865), fill=(255, 220, 80), width=5)
d.text((560, 835), '串口座\n(4 孔)', font=font(30), fill=(255, 220, 80), align='left')

# labels inside inset: map original coords -> inset coords
def to_inset(x, y):
    # inset region = canvas (ix,iy)..(ix+inset_w, iy+inset_h)
    # source region in the (already zoomed then re-cropped) coordinate space:
    # zoomed image spans crop_box*(z) then cropped at (150,80)
    sx = (x - crop_box[0]) * z - 150
    sy = (y - crop_box[1]) * z - 80
    return ix + sx, iy + sy

pin_names = [
    ('GND', (255, 90, 90),  '接 TTL 的 GND'),
    ('TXD0', (90, 255, 90), '接 TTL 的 RX'),
    ('RXD0', (90, 180, 255), '接 TTL 的 TX'),
    ('3V3', (200, 200, 200), '不接！'),
]

# draw arrow + text for each pin, labels on the left side of inset
for (name, color, note), py in zip(pin_names, pin_ys):
    tx, ty = to_inset(cx + 20, py)
    ly = ty - 14
    d.line((ix + 330, ly + 14, tx - 14, ty), fill=color, width=5)
    d.ellipse((tx - 12, ty - 12, tx + 12, ty + 12), outline=color, width=5)
    d.text((ix + 20, ly - 26), name, font=font(40), fill=color)
    d.text((ix + 130, ly - 18), note, font=font(28), fill=(240, 240, 240))

# bottom instructions
tips = [
    'TTL 模块跳线放 3.3V 档；模块 VCC 不接路由器',
    '杜邦线母头直接插入金属孔即可，不用焊接',
    'TX/RX 若接反不会损坏，读不到输出就互换',
]
ty0 = iy + inset_h + 18
for i, t in enumerate(tips):
    d.text((ix, ty0 + i * 42), ('%d. ' % (i + 1)) + t, font=font(28), fill=(180, 220, 255))

# title on top
d.text((20, 14), 'iKuai IK-C90 串口接线图', font=font(40), fill=(255, 255, 255))

canvas.save(OUT, quality=92)
print('saved', OUT, canvas.size)
