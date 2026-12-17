#!/usr/bin/env python3
"""Build a fixed URL index only. No binary image downloads, no API key.
Network results are candidates, not a visual or rights audit. Fail closed.
"""
import argparse, csv, html, json, os, re, sys, time, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlencode, quote, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT=Path(__file__).resolve().parents[1]
PLAN=json.loads((ROOT/'tools/image-plan.json').read_text(encoding='utf-8'))
SEED=json.loads((ROOT/'image-map.json').read_text(encoding='utf-8'))
PERSON_TYPES={'male','female','msinger','fsinger'}
CURATED=ROOT/'tools/curated-portraits.json'
ARTIST_WORDS=re.compile(r'演員|演员|歌手|藝人|艺人|音樂家|音乐家|模特|主持|聲優|声优|歌唱|偶像|演藝|演艺|創作歌|创作歌|音樂人|音乐人|actor|actress|singer|musician|rapper|model|entertainer|presenter|performer',re.I)
# Preserve punctuation for exact name/track matching; Unicode width/case normalization only.
def norm(s): return unicodedata.normalize('NFKC',str(s or '')).strip().casefold()
def title_norm(s): return re.sub(r'[^\w]+','',norm(s)).replace('_','')
def file_norm(s): return norm(str(s or '').replace(' ','_')).removeprefix('file:')
def chunks(a,n=30):
 for i in range(0,len(a),n): yield a[i:i+n]
def is_uuid(s): return bool(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',str(s),re.I))
def safe_url(s,hosts):
 try:
  u=urlparse(s); return u.scheme=='https' and u.hostname in hosts and not u.username and not u.password and not u.port
 except Exception:return False

def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',str(s or '')))).strip()[:500]

class Client:
 def __init__(self):self.last={};self.fail=Counter();self.cache={}
 def get(self,url,params=None):
  if params:url+='?'+urlencode(params)
  if url in self.cache:return self.cache[url]
  host=urlparse(url).hostname
  if self.fail[host]>=4:return None
  gap=1.15 if host=='musicbrainz.org' else .6 if host in ('api.jikan.moe','coverartarchive.org') else .35
  wait=gap-(time.monotonic()-self.last.get(host,0))
  if wait>0:time.sleep(wait)
  self.last[host]=time.monotonic()
  # Retry transient failures; a missing entry must not abort the remaining categories.
  for attempt in range(3):
   try:
    req=Request(url,headers={'User-Agent':'PICKImageIndex/1.6 (https://github.com/'+os.environ.get('GITHUB_REPOSITORY','local-test')+')','Accept':'application/json'})
    with urlopen(req,timeout=15) as res:
     data=json.loads(res.read(12*1024*1024))
    self.fail[host]=0;self.cache[url]=data;return data
   except HTTPError as e:
    if e.code not in (429,500,502,503,504):
     if e.code not in (404,400):self.fail[host]+=1
     return None
    if attempt<2:time.sleep(min(20,3*(attempt+1)))
   except (OSError,ValueError,URLError) as e:
    print(f'{host}: {type(e).__name__}',file=sys.stderr)
    if attempt<2:time.sleep(2*(attempt+1))
  self.fail[host]+=1
  return None

def wiki(c,host,**p):return c.get('https://'+host+'/w/api.php',{'format':'json','formatversion':'2',**p}) or {}
def pages(j):return j.get('query',{}).get('pages',[]) or []

def people(c,rows):
 # Pinned filenames from explicit source pages; other entries use exact biography titles (never image search).
 files={}; by_title=defaultdict(list)
 for r in rows:
  if r.get('candidate_file'):files[r['key']]=r['candidate_file']
  else:by_title[r['wiki_title']].append(r)
 titles=list(by_title)
 for host in ('zh.wikipedia.org','en.wikipedia.org'):
  remaining=[title for title in titles if any(r['key'] not in files for r in by_title[title]) and (host=='zh.wikipedia.org' or re.search(r'[A-Za-z]',title))]
  for batch in chunks(remaining,30):
   j=wiki(c,host,action='query',titles='|'.join(batch),prop='pageimages|pageprops|description',piprop='name',pilicense='free',redirects='1',converttitles='1')
   q=j.get('query',{}); normalized={x['from']:x['to'] for a in ('normalized','converted','redirects') for x in q.get(a,[])}; pmap={norm(p.get('title')):p for p in pages(j)}
   matches=[]
   for title in batch:
    dest=title
    for _ in range(8):
     nxt=normalized.get(dest,dest)
     if nxt==dest:break
     dest=nxt
    p=pmap.get(norm(dest))
    if not p or 'missing' in p or 'disambiguation' in p.get('pageprops',{}) or not ARTIST_WORDS.search(p.get('description','')):continue
    qid=p.get('pageprops',{}).get('wikibase_item','')
    if re.fullmatch(r'Q\d+',qid):matches.append((title,p,qid))
   if not matches:continue
   ents=wiki(c,'www.wikidata.org',action='wbgetentities',ids='|'.join(dict.fromkeys(qid for _,_,qid in matches)),props='claims').get('entities',{})
   for title,p,qid in matches:
    claims=ents.get(qid,{}).get('claims',{});human=any(x.get('mainsnak',{}).get('datavalue',{}).get('value',{}).get('id')=='Q5' for x in claims.get('P31',[]))
    if not human:continue
    # Main page image must also be a P18 image for the same human entity (reduces irrelevant/group images).
    p18={file_norm(x.get('mainsnak',{}).get('datavalue',{}).get('value','')):x.get('mainsnak',{}).get('datavalue',{}).get('value','') for x in claims.get('P18',[]) if x.get('mainsnak',{}).get('datavalue',{}).get('value')}
    f=p18.get(file_norm(p.get('pageimage'))) or (next(iter(p18.values())) if len(p18)==1 else '')
    if not f:continue
    for r in by_title[title]:
     if r['key'] not in files:files[r['key']]=f
 # Source file, license and author via Commons; fail closed if none of these are found.
 by_file=defaultdict(list)
 for r in rows:
  f=files.get(r['key'],'')
  if not f or file_norm(f) in {file_norm(x) for x in r.get('exclude_files',[])}:continue
  # Avoid conspicuously multi-person/non-portrait images, even if linked in the biography.
  if re.search(r'\b(and|group photo|cast of)\b|合照|合影|大合照|全體|全员',f.replace('_',' '),re.I) and 'cropped' not in f.lower():continue
  by_file[f].append(r)
 out={}
 for batch in chunks(list(by_file),20):
  j=wiki(c,'commons.wikimedia.org',action='query',titles='|'.join('File:'+f for f in batch),prop='imageinfo',iiprop='url|extmetadata|mime',iiextmetadatafilter='Artist|LicenseShortName|LicenseUrl',iiurlwidth='400')
  bmap={file_norm(f):f for f in batch}
  for p in pages(j):
   f=bmap.get(file_norm(p.get('title')));i=next(iter(p.get('imageinfo',[])),{});m=i.get('extmetadata',{})
   if not f:continue
   license=clean(m.get('LicenseShortName',{}).get('value'));credit=clean(m.get('Artist',{}).get('value'));licurl=m.get('LicenseUrl',{}).get('value','');url=i.get('thumburl') or i.get('url')
   if not safe_url(url,{'upload.wikimedia.org','thumb.wikimedia.org'}) or not re.match(r'^image/(jpeg|png|webp)$',i.get('mime','')) or not re.match(r'^(CC BY(?:-SA)?\s|CC0|Public domain)',license,re.I) or not credit:continue
   for r in by_file[f]:out[r['key']]={'kind':'person','url':url,'source':'https://commons.wikimedia.org/wiki/File:'+quote(f,safe=''),'license':license,'license_url':licurl if str(licurl).startswith('https://') else '', 'credit':credit,'status':'來源與授權資料機器比對；待人工視覺核對','label':'人物照片'}
 return out

def anime(c,r):
 d=(c.get('https://api.jikan.moe/v4/anime/'+str(r['mal_id'])) or {}).get('data',{})
 if d.get('mal_id')!=r['mal_id'] or d.get('type') not in ('TV','Movie','ONA','OVA','Special','TV Special'):return None
 titles=[d.get('title'),d.get('title_english'),d.get('title_japanese')]+[x.get('title') for x in d.get('titles',[])]+d.get('title_synonyms',[])
 # Accept exact normalized title only, not similar titles / seasons.
 if not {title_norm(t) for t in r['titles'] if t}&{title_norm(t) for t in titles if t}:return None
 images=d.get('images',{});url=images.get('jpg',{}).get('large_image_url') or images.get('jpg',{}).get('image_url')
 if not safe_url(url,{'cdn.myanimelist.net'}) or not re.search(r'/images/anime/.+\.(jpg|jpeg|png|webp)$',urlparse(url).path,re.I):return None
 return dict(kind='anime',url=url,source='https://myanimelist.net/anime/'+str(r['mal_id']),credit='MyAnimeList / Jikan',license='宣傳圖著作權歸權利人；未取得公開使用授權',status='作品 ID 與標題機器比對；待人工視覺與授權核對',label='動畫宣傳圖')

ANIME_DATA_URL='https://github.com/manami-project/anime-offline-database/releases/download/2026-27/anime-offline-database.jsonl'
ANIME_DATA_SOURCE='https://github.com/manami-project/anime-offline-database/releases/tag/2026-27'

def anime_bulk_matches(rows, records):
 """Match a pinned MAL ID AND an exact title; do not guess if multiple entries conflict."""
 targets=defaultdict(list)
 for r in rows:targets[str(r['mal_id'])].append(r)
 corrections={'anime|封神演義':1999,'anime|烏龍派出所':1996,'anime|我們這一家':2002,'anime|花田少年史':2002,'anime|機動戰士鋼彈seed':2002}
 repair=[r for r in rows if r['key'] in corrections]
 candidates=defaultdict(list)
 for record in records:
  if not isinstance(record,dict) or record.get('type') not in ('TV','MOVIE','ONA','OVA','SPECIAL'):continue
  titles={title_norm(t) for t in [record.get('title')]+record.get('synonyms',[]) if t}
  url=record.get('picture')
  if not safe_url(url,{'cdn.myanimelist.net'}) or not re.fullmatch(r'/images/anime/[^/]+(?:/[^/]+)*\.(?:jpg|jpeg|png|webp)',urlparse(url).path,re.I):continue
  for source in record.get('sources',[]):
   m=re.fullmatch(r'https://(?:www\.)?myanimelist\.net/anime/(\d+)/?',source)
   if not m:continue
   for r in targets.get(m.group(1),[]):
    if titles & {title_norm(t) for t in r['titles'] if t}:
     candidates[r['key']].append((url,source))
   for r in repair:
    if record.get('type')=='TV' and str((record.get('animeSeason') or {}).get('year'))==str(corrections[r['key']]) and titles & {title_norm(t) for t in r['titles'] if t}:
     candidates[r['key']].append((url,source))
 out={}
 for k,values in candidates.items():
  values=set(values)
  if len(values)!=1:continue
  url,source=sorted(values)[0]
  out[k]=dict(kind='anime',url=url,source=source,credit='MyAnimeList; metadata: manami-project/anime-offline-database (2026-27)',license='宣傳圖著作權歸權利人；未取得公開使用授權',status='作品 ID 與標題機器比對；待人工視覺與授權核對',label='動畫宣傳圖',metadata_source=ANIME_DATA_SOURCE,metadata_license='ODbL 1.0 / DbCL 1.0')
 return out

def anime_bulk(rows):
 if not rows:return {}
 try:
  req=Request(ANIME_DATA_URL,headers={'User-Agent':'PICKImageIndex/1.7 (+https://github.com/iii340473/pick)'})
  with urlopen(req,timeout=40) as res:
   def records():
    size=0
    for line in res:
     size+=len(line)
     if size>100*1024*1024:raise ValueError('dataset size limit')
     if line.strip():yield json.loads(line)
   out=anime_bulk_matches(rows,records())
  print('動漫備援資料庫比對:',len(out),'/',len(rows),flush=True)
  return out
 except (OSError,ValueError,TypeError,KeyError) as e:
  print('動漫備援資料庫未能取得:',type(e).__name__,flush=True)
  return {}

def cover(c,kind,id):
 if not is_uuid(id):return False
 j=c.get(f'https://coverartarchive.org/{kind}/{id}') or {}
 return any(x.get('front') and x.get('approved',True) for x in j.get('images',[]))
def recording_candidates(d,r):
 """Return exact recording and verified artist ID candidates; reject remixes/live/compilations.
 No approximate title matching. An exact release/album hint takes precedence.
 """
 groups={}
 for rec in d.get('recordings',[]):
  if norm(rec.get('title'))!=norm(r['name']):continue
  if not any(a.get('artist',{}).get('id')==r['artist_id'] for a in rec.get('artist-credit',[]) if isinstance(a,dict)):continue
  if re.search(r'live|remix|karaoke|instrumental|現場|现场|混音|演唱會|演唱会',rec.get('disambiguation',''),re.I):continue
  for rel in rec.get('releases',[]):
   rg=rel.get('release-group',{});gid=rg.get('id');rid=rel.get('id');primary=rg.get('primary-type');secondary=rg.get('secondary-types',[])
   if rel.get('status')!='Official' or not is_uuid(rid) or not is_uuid(gid) or primary not in ('Album','EP','Single') or any(s in ('Compilation','Live','Remix','DJ-mix','Mixtape/Street','Demo') for s in secondary):continue
   date=rel.get('date') or rg.get('first-release-date') or ''
   if not re.fullmatch(r'\d{4}(?:-\d\d(?:-\d\d)?)?',date) or int(date[:4])>2026:continue
   label=rg.get('title') or rel.get('title')
   if r.get('album_hint') and norm(r['album_hint'])!=norm(label) and norm(r['album_hint'])!=norm(rel.get('title')):continue
   item=(date,{'Album':0,'EP':1,'Single':2}[primary],gid,rid,label)
   if gid not in groups or item<groups[gid]:groups[gid]=item
 return sorted(groups.values())

def song(c,r):
 def entry(kind,id,label,year):return dict(kind='song',url=f'https://coverartarchive.org/{kind}/{id}/front-500',source=f'https://musicbrainz.org/{kind}/{id}',credit='Cover Art Archive / MusicBrainz',license='封面著作權歸權利人；未取得公開使用授權',label=label+(' · '+year if year else ''),status='曲名與藝人 ID／正式發行機器比對；待人工視覺與授權核對')
 # Known release candidates are checked for the exact song and artist again, not blindly used.
 hint=r.get('release_hint')
 if hint and is_uuid(hint):
  d=c.get('https://musicbrainz.org/ws/2/release/'+hint,{'fmt':'json','inc':'recordings+artist-credits+release-groups'}) or {}
  track=any(norm(t.get('title') or t.get('recording',{}).get('title'))==norm(r['name']) for m in d.get('media',[]) for t in m.get('tracks',[]))
  if track and d.get('status')=='Official' and any(a.get('artist',{}).get('id')==r['artist_id'] for a in d.get('artist-credit',[]) if isinstance(a,dict)) and cover(c,'release',hint):return entry('release',hint,d.get('title',r.get('album_hint','')),(d.get('date') or '')[:4])
 # Strict structured catalog search happens at deployment, never during game play.
 phrase='"'+re.sub(r'["\\]',' ',r['name'])+'"'
 d=c.get('https://musicbrainz.org/ws/2/recording/',{'fmt':'json','query':f'recording:{phrase} AND arid:{r["artist_id"]}','limit':'50'}) or {}
 a=recording_candidates(d,r)
 if not a:return None
 first=a[0]
 # Same earliest date and type but different release groups: do not guess.
 if len(a)>1 and a[1][:2]==first[:2]:return None
 date,_,gid,rid,label=first
 if not label:return None
 if cover(c,'release-group',gid):return entry('release-group',gid,label,date[:4])
 if cover(c,'release',rid):return entry('release',rid,label,date[:4])
 return None

def song_known_albums(c, rows, entries):
 """Reuse an already checked cover after confirming the exact track on an official release."""
 by_topic=defaultdict(list)
 for r in rows:by_topic[r['topic']].append(r)
 candidates=defaultdict(dict)
 for topic,need in by_topic.items():
  artist=need[0]['artist_id']
  sources={}
  for e in entries.values():
   if e.get('topic')==topic and e.get('kind')=='song' and e.get('http_check')=='image_response_ok':
    m=re.fullmatch(r'https://musicbrainz.org/(release|release-group)/([0-9a-f-]{36})(?:/cover-art)?',e.get('source',''))
    if m and is_uuid(m.group(2)):sources[m.groups()]=e
  for (kind,ident),e in sources.items():
   if c.fail['musicbrainz.org']>=4:break
   if kind=='release':
    ids=[ident]
   else:
    rg=c.get('https://musicbrainz.org/ws/2/release-group/'+ident,{'fmt':'json','inc':'releases'}) or {}
    rels=[r for r in rg.get('releases',[]) if r.get('status')=='Official' and is_uuid(r.get('id'))]
    rels.sort(key=lambda r:(not bool(r.get('date')),r.get('date',''),r.get('id','')))
    ids=[r['id'] for r in rels[:2]]
   for rid in ids:
    d=c.get('https://musicbrainz.org/ws/2/release/'+rid,{'fmt':'json','inc':'recordings+artist-credits+release-groups'}) or {}
    rg=d.get('release-group',{});gid=rg.get('id')
    if d.get('status')!='Official' or not is_uuid(gid) or (kind=='release-group' and gid!=ident):continue
    if rg.get('primary-type') not in ('Album','EP','Single') or set(rg.get('secondary-types',[])) & {'Compilation','Live','Remix','DJ-mix','Mixtape/Street','Demo'}:continue
    if not any(a.get('artist',{}).get('id')==artist for a in d.get('artist-credit',[]) if isinstance(a,dict)):continue
    tracks=set()
    for media in d.get('media',[]):
     for t in media.get('tracks',[]):
      rec=t.get('recording',{})
      if re.search(r'live|remix|karaoke|instrumental|現場|现场|混音|演唱會|演唱会',rec.get('disambiguation',''),re.I):continue
      credits=t.get('artist-credit') or rec.get('artist-credit') or d.get('artist-credit',[])
      if not any(a.get('artist',{}).get('id')==artist for a in credits if isinstance(a,dict)):continue
      tracks.add(norm(t.get('title') or rec.get('title')))
    for r in need:
     if norm(r['name']) not in tracks:continue
     if r.get('album_hint') and norm(r['album_hint']) not in {norm(d.get('title')),norm(rg.get('title'))}:continue
     v={k:v for k,v in e.items() if k not in ('name','topic','id','http_check','load_check')}
     v.update(track_source='https://musicbrainz.org/release/'+rid,status='正式發行曲目及藝人 ID 比對；待人工視覺與授權核對')
     candidates[r['key']][gid]=v
 out={k:next(iter(v.values())) for k,v in candidates.items() if len(v)==1}
 print('既有專輯曲目比對:',len(out),'/',len(rows),flush=True)
 return out

TAINAN_REVIEWED_PHOTO = {
 "url": "https://upload.wikimedia.org/wikipedia/commons/b/be/Dino_Lee_2023.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original",
 "source": "https://www.tainan.gov.tw/News_Content.aspx?n=13370&sms=9748&s=8610146",
 "credit": "臺南市政府新聞及國際關係處",
 "license": "臺南市政府網站資料開放宣告",
 "license_url": "https://www.tainan.gov.tw/cp.aspx?n=13612"
}

GOVERNMENT_REVIEWED_PHOTOS = {
 'female|蔡嘉茵': {'url': './icons/verified-portraits/female-211.webp', 'source': 'https://www.taichung.gov.tw/1407672/post', 'credit': '臺中市政府新聞局（已裁切）', 'license': '臺中市政府網站資料開放宣告', 'license_url': 'https://www.taichung.gov.tw/13599/post'},
 'male|高爾宣': {'url': './icons/verified-portraits/male-211.webp', 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=202512140003&id=28', 'credit': '新北市政府觀光旅遊局（已裁切）', 'license': '政府資料開放授權條款第1版', 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'msinger|高爾宣 osn': {'url': './icons/verified-portraits/male-211.webp', 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=202512140003&id=28', 'credit': '新北市政府觀光旅遊局（已裁切）', 'license': '政府資料開放授權條款第1版', 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'msinger|j.sheon': {'url': './icons/verified-portraits/msinger-040.webp', 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=202512140003&id=28', 'credit': '新北市政府觀光旅遊局（已裁切）', 'license': '政府資料開放授權條款第1版', 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'msinger|熊仔': {'url': './icons/verified-portraits/msinger-079.webp', 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=202512140003&id=28', 'credit': '新北市政府觀光旅遊局（已裁切）', 'license': '政府資料開放授權條款第1版', 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'male|婁峻碩': {'url': './icons/verified-portraits/male-215.webp', 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=98cbf53fc7c0b8d69bd949dd4115de35&id=e8ca970cde5c00e1', 'credit': '新北市政府觀光旅遊局（已裁切）', 'license': '政府資料開放授權條款第1版', 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'msinger|陳勢安': {'url': './icons/verified-portraits/msinger-038.webp', 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=efed58d7f1f01d016eb81caa45b9db7f&id=e8ca970cde5c00e1', 'credit': '新北市政府觀光旅遊局（已裁切）', 'license': '政府資料開放授權條款第1版', 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'male|納豆': {'url': './icons/verified-portraits/male-206.webp', 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=efed58d7f1f01d016eb81caa45b9db7f&id=e8ca970cde5c00e1', 'credit': '新北市政府觀光旅遊局（已裁切）', 'license': '政府資料開放授權條款第1版', 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
'fsinger|陳華': {'url': './icons/verified-portraits/fsinger-072.webp',
                'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=efed58d7f1f01d016eb81caa45b9db7f&id=e8ca970cde5c00e1',
                'credit': '新北市政府觀光旅遊局（已裁切）',
                'license': '政府資料開放授權條款第1版',
                'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'fsinger|陳忻玥': {'url': './icons/verified-portraits/fsinger-071.webp',
                 'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=efed58d7f1f01d016eb81caa45b9db7f&id=e8ca970cde5c00e1',
                 'credit': '新北市政府觀光旅遊局（已裁切）',
                 'license': '政府資料開放授權條款第1版',
                 'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
 'msinger|品冠': {'url': './icons/verified-portraits/msinger-036.webp',
                'source': 'https://www.ntpc.gov.tw/ch/home.jsp?dataserno=efed58d7f1f01d016eb81caa45b9db7f&id=e8ca970cde5c00e1',
                'credit': '新北市政府觀光旅遊局（已裁切）',
                'license': '政府資料開放授權條款第1版',
                'license_url': 'https://www.ntpc.gov.tw/ch/home.jsp?id=a1e9c949d23835d7'},
'msinger|持修': {'url': './icons/verified-portraits/msinger-042.webp',
                'source': 'https://www.taichung.gov.tw/2469322/post',
                'credit': '臺中市政府新聞局（已裁切）',
                'license': '臺中市政府網站資料開放宣告',
                'license_url': 'https://www.taichung.gov.tw/13599/post'},
'male|謝承均': {'url': './icons/verified-portraits/male-201.webp',
              'source': 'https://www.kff.tw/content/_kffforest',
              'credit': '高雄市政府文化局（高雄電影節；已裁切）',
              'license': '高雄電影節網站資料開放宣告',
              'license_url': 'https://www.kff.tw/about/copyright-clearance'},
 'female|連俞涵': {'url': './icons/verified-portraits/female-225.webp',
                'source': 'https://www.taichung.gov.tw/2755503/post',
                'credit': '臺中市政府新聞局（已裁切）',
                'license': '臺中市政府網站資料開放宣告',
                'license_url': 'https://www.taichung.gov.tw/13599/post'},
'male|牧森': {'url': './icons/verified-portraits/male-179.webp',
             'source': 'https://www.kff.tw/content/2026kff-news031',
             'credit': '高雄市政府文化局（高雄電影節；已裁切）',
             'license': '高雄電影節網站資料開放宣告',
             'license_url': 'https://www.kff.tw/about/copyright-clearance'},
'female|王渝萱': {'url': './icons/verified-portraits/female-152.webp',
                'source': 'https://www.kff.tw/content/2026kff-news042',
                'credit': '高雄市政府文化局（高雄電影節；已裁切）',
                'license': '高雄電影節網站資料開放宣告',
                'license_url': 'https://www.kff.tw/about/copyright-clearance'},
 'female|李沐': {'url': './icons/verified-portraits/female-021.webp',
               'source': 'https://www.kff.tw/content/2026kff-news028',
               'credit': '高雄市政府文化局（高雄電影節；已裁切）',
               'license': '高雄電影節網站資料開放宣告',
               'license_url': 'https://www.kff.tw/about/copyright-clearance'},
   "male|李玉璽": TAINAN_REVIEWED_PHOTO,
'female|林辰唏': {'url': 'https://thumb.wikimedia.org/wikipedia/commons/thumb/e/e4/%E6%9E%97%E8%BE%B0%E5%94%8F_2022.jpg/500px-%E6%9E%97%E8%BE%B0%E5%94%8F_2022.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail',
 'source': 'https://www.kff.tw/content/_kffevent09',
 'credit': '高雄市政府文化局（高雄電影節）',
 'license': '高雄電影節網站資料開放宣告',
 'license_url': 'https://www.kff.tw/about/copyright-clearance'},
   'male|鄭人碩': {'url': 'https://thumb.wikimedia.org/wikipedia/commons/thumb/8/8c/Cheng_Jen-Shuo.jpg/500px-Cheng_Jen-Shuo.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail',
 'source': 'https://www.news.taichung.gov.tw/1656342/post',
 'credit': '臺中市政府新聞局',
 'license': '臺中市政府新聞局網站資料開放宣告',
 'license_url': 'https://www.news.taichung.gov.tw/679415/post'},
   'female|簡嫚書': {'url': 'https://thumb.wikimedia.org/wikipedia/commons/thumb/1/1b/%E9%9B%BB%E5%BD%B1%E3%80%8C%E8%8F%9C%E9%B3%A5%E3%80%8D%E5%8F%B0%E4%B8%AD%E5%AE%A3%E5%82%B3%E8%A8%98%E8%80%85%E6%9C%83-%E7%B0%A1%E5%AB%9A%E6%9B%B8.jpg/500px-%E9%9B%BB%E5%BD%B1%E3%80%8C%E8%8F%9C%E9%B3%A5%E3%80%8D%E5%8F%B0%E4%B8%AD%E5%AE%A3%E5%82%B3%E8%A8%98%E8%80%85%E6%9C%83-%E7%B0%A1%E5%AB%9A%E6%9B%B8.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail',
 'source': 'https://www.news.taichung.gov.tw/260244/post',
 'credit': '臺中市政府新聞局',
 'license': '臺中市政府新聞局網站資料開放宣告',
 'license_url': 'https://www.news.taichung.gov.tw/679415/post'},
}

WAA_WEI_PD_PHOTO = {'url': 'https://thumb.wikimedia.org/wikipedia/commons/thumb/9/9c/Waa.jpg/500px-Waa.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail', 'source': 'https://commons.wikimedia.org/wiki/File:Waa.jpg', 'credit': 'Hacker chou（攝影）', 'license': 'Public domain', 'license_url': 'https://commons.wikimedia.org/wiki/File:Waa.jpg#Licensing'}
WAA_WEI_PD_KEYS = frozenset(("female|魏如萱", "fsinger|魏如萱"))

def load_curated(entries,disabled,path=CURATED):
 """Read checked Commons portraits. Require exact topic key and usable credits."""
 records=json.loads(Path(path).read_text(encoding='utf-8'))
 if not isinstance(records,dict):raise ValueError('Invalid curated portraits')
 allowed_topics={r['key'] for r in PLAN if r['type']=='person'}
 out={}
 for key,v in records.items():
  if key in disabled:continue
  if key not in allowed_topics or key not in entries:
   raise ValueError('Unknown curated portrait: '+key)
  if not isinstance(v,dict) or not all(isinstance(v.get(k),str) and v[k].strip() for k in ('url','source','license','license_url','credit')):
   raise ValueError('Incomplete curated portrait: '+key)
  exact_government_photo = key in GOVERNMENT_REVIEWED_PHOTOS and all(
      v[k] == value for k,value in GOVERNMENT_REVIEWED_PHOTOS[key].items())
  exact_pd_photo = key in WAA_WEI_PD_KEYS and all(v[k] == value for k,value in WAA_WEI_PD_PHOTO.items())
  if not exact_government_photo and not exact_pd_photo and not (safe_url(v['url'],{'upload.wikimedia.org','thumb.wikimedia.org'})
          and safe_url(v['source'],{'commons.wikimedia.org'})
          and urlparse(v['source']).path.startswith('/wiki/File:')
          and safe_url(v['license_url'],{'creativecommons.org'})
          and re.fullmatch(r'CC BY(?:-SA)? [0-9]+\.[0-9]+|CC0 1\.0',v['license'])):
   raise ValueError('Unexpected Commons license or URL: '+key)
  out[key]={k:v[k] for k in ('url','source','license','license_url','credit')}
  out[key].update(kind='person',status='已核對圖片、作者與公開使用條款；連結仍須定期重驗',label='人物照片')
 return out

def build(output, previous=None, client=None):
 c=client or Client(); entries={k:dict(v) for k,v in SEED['entries'].items()}
 # Reuse prior successful fixed URLs; avoid re-querying when unchanged. Source verification is not visual review.
 if previous and Path(previous).exists():
  try:
   old=json.loads(Path(previous).read_text(encoding='utf-8'))['entries']
   for k,v in old.items():
    if k in entries and v.get('id')==entries[k]['id'] and safe_url(v.get('url'),{'upload.wikimedia.org','thumb.wikimedia.org','cdn.myanimelist.net','coverartarchive.org'}) and v.get('kind') in ('person','song','anime') and v.get('source') and v.get('credit') and v.get('license') and (not entries[k].get('url') or v.get('http_check')=='image_response_ok'):entries[k].update(v)
  except (ValueError,KeyError,OSError):pass
 # Remove proven 404/410 URLs and retry by source identity. Keep transient 429 URLs for revalidation.
 for k,e in list(entries.items()):
  if e.get('http_check') in ('http_404','http_410'):
   entries[k]={field:e[field] for field in ('id','name','topic')}
   entries[k].update(kind='fallback',status='原圖失效；重新取得固定網址')
 # The first run confirmed this shared seed file returned 404; use a different verified source filename.
 for r in PLAN:
  if r['type']=='person' and r['name']=='許光漢' and not entries[r['key']].get('http_check')=='image_response_ok':
   e=entries[r['key']]
   if e.get('url'):
    entries[r['key']]={**{field:e[field] for field in ('id','name','topic')},'kind':'fallback','status':'舊原圖失效；重新取得固定網址'}
   r['candidate_file']='第60屆金馬獎星光大道 許光漢 04.png'
 # Explicit exclusions override prior and seed URLs.
 disabled={r['key'] for r in PLAN if r.get('disabled')}
 for k in disabled:
  entries[k]={**{field:entries[k][field] for field in ('id','name','topic')},'kind':'fallback','status':'管理者已排除'}
 for k,v in load_curated(entries,disabled).items():
  if entries[k].get('url')!=v['url']:
   entries[k].pop('http_check',None)
   entries[k].pop('load_check',None)
  entries[k].update(v)
 # Reuse known same-name portrait across actor/singer only when exact biography title also matches.
 by_bio={}
 for r in PLAN:
  e=entries[r['key']]
  if r['type']=='person' and e.get('url') and r.get('wiki_title'):by_bio[(norm(r['name']),norm(r['wiki_title']))]=e
 for r in PLAN:
  if r['type']=='person' and not entries[r['key']].get('url') and r['key'] not in disabled:
   e=by_bio.get((norm(r['name']),norm(r.get('wiki_title'))))
   if e:entries[r['key']].update({k:v for k,v in e.items() if k not in ('id','topic','name')})
 need=[r for r in PLAN if r['type']=='person' and r['key'] not in disabled and not entries[r['key']].get('url')]
 print('人物待處理',len(need),flush=True)
 for k,v in people(c,need).items():entries[k].update(v)
 for t in ('anime','song'):
  need=[r for r in PLAN if r['type']==t and r['key'] not in disabled and not entries[r['key']].get('url')];need.sort(key=lambda r:not r['default'])
  print(t,'待處理',len(need),flush=True)
  if t=='anime' and not isinstance(c,OfflineClient):
   for k,v in anime_bulk(need).items():entries[k].update(v)
  if t=='song' and not isinstance(c,OfflineClient):
   for k,v in song_known_albums(c,need,entries).items():entries[k].update(v)
  need=[r for r in need if not entries[r['key']].get('url')]
  for i,r in enumerate(need):
   if t=='anime' and c.fail['api.jikan.moe']>=4 or t=='song' and c.fail['musicbrainz.org']>=4:break
   try:v=anime(c,r) if t=='anime' else song(c,r)
   except (ValueError,TypeError,KeyError,AttributeError):v=None
   if v:entries[r['key']].update(v)
   if i%25==0:print(t,i+1,'/',len(need),flush=True)
 assert len(entries)==1591
 result={'version':16,'entries':entries};output=Path(output);output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
 report=output.with_name('image-status.csv')
 with report.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['素材編號','主題','選項','類型','狀態','圖片網址','來源','作者','授權','專輯']);
  for r in PLAN:
   e=entries[r['key']];w.writerow([r['id'],r['topic'],r['name'],e['kind'],e.get('status',''),e.get('url',''),e.get('source',''),e.get('credit',''),e.get('license',''),e.get('label','')])
 counts=Counter(x['kind'] for x in entries.values());print('固定網址／備用圖：',dict(counts),flush=True)
 missing=[e for e in entries.values() if e['kind']=='fallback' or (e['kind'] not in ('illustration','flag') and not e.get('url'))]
 coverage={'total':len(entries),'remote_url_count':sum(bool(e.get('url')) for e in entries.values()),'native_art_count':counts['illustration']+counts['flag'],'missing_count':len(missing),'all_urls_present':not missing,'visual_and_rights_review_complete':False}
 output.with_name('coverage.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2),encoding='utf-8')
 with output.with_name('missing-images.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['題庫鍵','主題','名稱','狀態']);w.writerows([[e['topic']+'|'+norm(e['name']),e['topic'],e['name'],e.get('status','')] for e in missing])
 return result
class OfflineClient(Client):
 def __init__(self):super().__init__();self.fail.update({h:4 for h in ('zh.wikipedia.org','en.wikipedia.org','www.wikidata.org','commons.wikimedia.org','api.jikan.moe','musicbrainz.org','coverartarchive.org')})
 def get(self,url,params=None):return None

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',default=str(ROOT/'image-map.generated.json'));p.add_argument('--previous');p.add_argument('--offline-report',action='store_true');a=p.parse_args();build(a.output,a.previous,client=OfflineClient() if a.offline_report else None)
