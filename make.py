#!/usr/bin/env python3
"""把称呼、落款、照片装进圣诞树，生成一个可以直接发布的单文件网页 gift.html

用法：
  pip install pillow pillow-heif
  python3 make.py --to 收信人 --from 落款 --photos photos

可选：
  --letter letter.txt   自己写的信，一行一句，空行就是空一行；{to} {from} 会自动替换
                        行首写 > 表示称呼样式，行首写 < 表示靠右的落款样式
  --trunk wood          树干换成深色实木加串灯（默认 glow 粒子流光）
  --out gift.html       输出文件名

可选的 photos/photos.json，给单张照片写小字、调缩略图取景：
  {"1.jpg": {"text": "第一次见面", "x": 0.5, "y": 0.4, "zoom": 1.3}}
  x、y 是主体中心在照片里的位置（0 到 1），zoom 越大取景越近
"""
import argparse, base64, io, json, pathlib, re, sys
try:
    from PIL import Image, ImageOps, ImageCms
except ImportError:
    sys.exit("缺少 Pillow，先运行：pip install pillow pillow-heif")
try:
    import pillow_heif; pillow_heif.register_heif_opener()
except ImportError:
    pillow_heif = None

HERE = pathlib.Path(__file__).resolve().parent
EXT = {'.jpg', '.jpeg', '.png', '.webp', '.heic', '.heif'}

def data_uri(im, quality):
    b = io.BytesIO(); im.save(b, 'JPEG', quality=quality)   # 重新编码，顺便去掉拍摄地点等信息
    return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()

def load(path):
    im = Image.open(path); icc = im.info.get('icc_profile')
    im = ImageOps.exif_transpose(im).convert('RGB')
    if icc:
        try: im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile('sRGB'))
        except Exception: pass
    im.info.clear(); return im

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--to', required=True); ap.add_argument('--from', dest='sender', required=True)
    ap.add_argument('--photos', default='photos'); ap.add_argument('--letter')
    ap.add_argument('--trunk', choices=['glow', 'wood'], default='glow'); ap.add_argument('--out', default='gift.html')
    a = ap.parse_args()
    html = (HERE / 'index.html').read_text(encoding='utf-8')
    folder = pathlib.Path(a.photos)
    if not folder.is_dir(): sys.exit(f'找不到照片文件夹：{folder}')
    natural = lambda p: [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', p.name)]
    files = sorted([p for p in folder.iterdir() if p.suffix.lower() in EXT], key=natural)
    if not files: sys.exit(f'{folder} 里没有照片')
    if len(files) > 48: sys.exit(f'最多 48 张，现在有 {len(files)} 张，挑一挑')
    if pillow_heif is None and any(p.suffix.lower() in {'.heic', '.heif'} for p in files): sys.exit('有 HEIC 照片，先运行：pip install pillow-heif')
    meta = folder / 'photos.json'; meta = json.loads(meta.read_text(encoding='utf-8')) if meta.exists() else {}
    side, q = (1080, 76) if len(files) <= 30 else (960, 72)
    photos, big = [], []
    for i, p in enumerate(files):
        m = meta.get(p.name, {}); im = load(p); W, H = im.size
        w = min(W, H * 208 / 220) / max(1, float(m.get('zoom', 1))); h = w * 220 / 208
        x = min(max(float(m.get('x', .5)) * W - w / 2, 0), W - w); y = min(max(float(m.get('y', .42)) * H - h / 2, 0), H - h)
        th = im.resize((208, 220), Image.LANCZOS, box=(x, y, x + w, y + h)); im.thumbnail((side, side), Image.LANCZOS)
        photos.append(dict(w=im.width, h=im.height, th=data_uri(th, 88), text=str(m.get('text', ''))))
        big.append(f'<script type="text/plain" id="p{i}">{data_uri(im, q)}</script>')
    start = html.index('window.GIFT = {'); end = html.index('\n};', start) + 3
    if a.letter: letter = pathlib.Path(a.letter).read_text(encoding='utf-8').strip('\n').split('\n')
    else:
        block = html[start:end]; letter = re.findall(r"'((?:[^'\\]|\\.)*)'", block[block.index('letter: ['):block.index('photos: [')])
    gift = json.dumps(dict(to=a.to, **{'from': a.sender}, trunk=a.trunk, letter=[l.strip() for l in letter], photos=photos), ensure_ascii=False).replace('</', '<\\/')
    html = html[:start] + 'window.GIFT = ' + gift + ';' + html[end:]
    html = html.replace('</body>', '\n'.join(big) + '\n</body>')
    out = pathlib.Path(a.out); out.write_text(html, encoding='utf-8')
    print(f'完成：{out}，{len(files)} 张照片，{out.stat().st_size / 1e6:.1f} MB')

if __name__ == '__main__':
    main()
