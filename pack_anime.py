"""Embed locally owned/licensed anime poster images in PICK. Requires Pillow.
Usage: python pack_anime.py /path/to/posters
Each file should be named by the MAL ID in anime-poster-map.json, e.g. 21.jpg.
No network calls. Outputs index-packed.html and a separate standalone preview.
"""
import argparse, base64, io, json, re
from pathlib import Path
from PIL import Image, ImageOps
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('posters',type=Path);p.add_argument('--confirm-rights',action='store_true',required=True,help='Confirm you have permission to embed these images.')
a=p.parse_args(); root=Path(__file__).resolve().parent
catalog=json.loads((root/'anime-poster-map.json').read_text(encoding='utf-8')); sources={x.stem:x for x in sorted(a.posters.iterdir()) if x.is_file() and x.suffix.lower() in {'.jpg','.jpeg','.png','.webp'}}
pack={};missing=[]
for title,row in catalog.items():
    file=sources.get(str(row[0]))
    if not file:missing.append(title);continue
    try:
        with Image.open(file) as im:
            im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((600,900));f=io.BytesIO();im.save(f,'WEBP',quality=78);data='data:image/webp;base64,'+base64.b64encode(f.getvalue()).decode()
            if len(data)>=500000:raise ValueError('image exceeds limit')
            pack[title]=data
    except Exception as e: print(f'Skipped {file.name}: {e}');missing.append(title)
if not pack:raise SystemExit('No matching images found; no files changed.')
html=(root/'index.html').read_text(encoding='utf-8');html,n=re.subn(r'const ANIME_PACK = \{\};',lambda _: 'const ANIME_PACK = '+json.dumps(pack,ensure_ascii=False,separators=(',',':'))+';',html,count=1);assert n==1
(root/'index-packed.html').write_text(html,encoding='utf-8')
(root/'PICK_v10_packed_preview.html').write_text(html.replace("if('serviceWorker' in navigator&&window.isSecureContext&&location.protocol!=='file:'){","if(false){",1),encoding='utf-8')
print(f'Embedded {len(pack)}/{len(catalog)} posters. Missing: {len(missing)}.')
print('To deploy: replace index.html with index-packed.html and bump the APP cache version in sw.js.')
if missing:(root/'missing-posters.txt').write_text('\n'.join(missing),encoding='utf-8')
