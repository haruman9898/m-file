"""比較シート: 上段=参照4面(正面・右・背面・左), 下段=レンダ(white)。実行: python3 compare.py <renders dir> <round> [mode=white|clay|dusk]"""
import sys, os
from PIL import Image, ImageDraw
D, RND = sys.argv[1], sys.argv[2]; mode = sys.argv[3] if len(sys.argv) > 3 else 'white'
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); w, h = 480, 960
order = ['front', 'right', 'back', 'left']
sheet = Image.new('RGB', (w * 4, h * 2 + 28), (255, 255, 255)); dr = ImageDraw.Draw(sheet)
for i, v in enumerate(order):
    sheet.paste(Image.open(os.path.join(BASE, 'input', v + '.png')).convert('RGB').resize((w, h), Image.LANCZOS), (i * w, 28))
    sheet.paste(Image.open(os.path.join(D, f'{v}_{mode}.png')).convert('RGB').resize((w, h), Image.LANCZOS), (i * w, 28 + h))
    dr.text((i * w + 6, 6), f'{v}  (top: reference / bottom: render {mode})', fill=(0, 0, 0))
sheet.save(os.path.join(D, f'compare_{RND}.png' if mode == 'white' else f'compare_{RND}_{mode}.png'))
