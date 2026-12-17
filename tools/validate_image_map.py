#!/usr/bin/env python3
"""Check fixed URL availability without saving image files; never equate HTTP success with visual or rights approval."""
import argparse, csv, hashlib, json, os, re, time
from collections import defaultdict
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError

HOSTS={'upload.wikimedia.org','thumb.wikimedia.org','cdn.myanimelist.net','coverartarchive.org'}
BUNDLED_PORTRAITS = {
 './icons/verified-portraits/female-211.webp': '477ec12d066fe6527752bfe765de1ae4f2cf79f5817906141ff855c3947fdbcf',
 './icons/verified-portraits/male-211.webp': 'fd434330b63de6f0b520b247168ac5f515c8eb00fd9e3597b809f1d18bd0aa55',
 './icons/verified-portraits/msinger-040.webp': '218eef2e2c9067b3357f39ff305da77d5904b1355becdabb3a75f33d23b7340a',
 './icons/verified-portraits/msinger-079.webp': '13750a6e480c33f59bb1c2d395a822553ba24a86609a642ce41f30caf667fb09',
 './icons/verified-portraits/male-215.webp': '3bbef2f5c30502a543159a387574551f6569369f73c74a81b88d158af8b63870',
 './icons/verified-portraits/msinger-038.webp': 'f54b3b28c928a9eadb6018c219f32b2e95b8369ea120a132fc72ad7327b3b23d',
 './icons/verified-portraits/male-206.webp': '2c805a3c662504df39e42b808e08f4b400c3a963775fc0c15d135b7e29e223e1',
'./icons/verified-portraits/fsinger-072.webp': '3c21419eafe56879a8587f1c10d8f56ecb6a8d9c5171b82c2a45a7e41787099e',
 './icons/verified-portraits/fsinger-071.webp': 'ec5783ad42713c2217d4159d6d885fd69bbaed06faa8cd1cd4838cfeb23d4dae',
 './icons/verified-portraits/msinger-036.webp': '3701841bb96700bc4ab5e1806cfb05e5a8d337472bb65d451e5d6f169217e2e7',
 
 './icons/verified-portraits/msinger-042.webp': '4262542904007a5bd0b66df7aab2a445286c4585bc269e1f2779122868ea26a4',
 
'./icons/verified-portraits/male-201.webp': 'f3e50d1279dee03510a9b3dafa8ae95f5d02366200eecd9c83f85e28539af075',
 './icons/verified-portraits/female-225.webp': '047b0f54f89b0ef00f522af25e03dfdba0729900c93a5b6d9d230d639c81d19a',
 
 './icons/verified-portraits/male-179.webp': '0c800b99447905525ad2a5d69be749613c4d6e97db4dd7ea8fc82e3ed1a5f28f',
 './icons/verified-portraits/female-021.webp': 'f3bc9196f4c431c2e38f341459513484c78836545d7debb26e1b45b97f2252e6',
 './icons/verified-portraits/female-152.webp': '20bec528fdaca76174a29fddeea68c8519a990bbad10f572df9f7c3c6513137c'}

def bundled_portrait_check(url, root):
 expected=BUNDLED_PORTRAITS.get(url)
 if not expected:return None
 try:
  f=root / url[2:]
  if f.is_symlink() or f.stat().st_size>2_000_000:return 'invalid_bundled_image'
  data=f.read_bytes()
 except OSError:return 'missing_bundled_image'
 return 'image_response_ok' if signature(data) and hashlib.sha256(data).hexdigest()==expected else 'invalid_bundled_image'

CHIZU_STILLS = {'anime|穿越時空的少女': {'url': 'https://pbs.twimg.com/media/E3CYLP4VkAM_ahy?format=jpg&name=small',
                   'source': 'https://x.com/studio_chizu/status/1400788589634473985',
                   'license_url': 'https://x.com/studio_chizu/status/1400788589634473985',
                   'reuse_evidence': 'https://x.com/studio_chizu/status/1400788589634473985',
                   'credit': '©「時をかける少女」製作委員会2006',
                   'license': 'Studio Chizu 官方劇照使用說明（常識範圍）'},
 'anime|夏日大作戰': {'url': 'https://pbs.twimg.com/media/E36XABEVkAEn04d?format=jpg&name=small',
                 'source': 'https://x.com/studio_chizu/status/1404740466516676613',
                 'license_url': 'https://x.com/studio_chizu/status/1404740466516676613',
                 'reuse_evidence': 'https://x.com/studio_chizu/status/1404740466516676613',
                 'credit': '©2009 SUMMERWARS FILM PARTNERS',
                 'license': 'Studio Chizu 官方劇照使用說明（常識範圍）'},
 'anime|狼的孩子雨和雪': {'url': 'https://pbs.twimg.com/media/E4ecPrqVUAAOEzl?format=jpg&name=small',
                   'source': 'https://x.com/studio_chizu/status/1407277935019581440',
                   'license_url': 'https://x.com/studio_chizu/status/1407277935019581440',
                   'reuse_evidence': 'https://x.com/studio_chizu/status/1407277935019581440',
                   'credit': '©2012「おおかみこどもの雨と雪」製作委員会',
                   'license': 'Studio Chizu 官方劇照使用說明（常識範圍）'},
 'anime|怪物的孩子': {'url': 'https://pbs.twimg.com/media/E4uLF9EUYAUuw33?format=jpg&name=small',
                 'source': 'https://x.com/studio_chizu/status/1408372292308987906',
                 'license_url': 'https://x.com/studio_chizu/status/1408372292308987906',
                 'reuse_evidence': 'https://x.com/studio_chizu/status/1408372292308987906',
                 'credit': '©2015 THE BOY AND THE BEAST FILM PARTNERS',
                 'license': 'Studio Chizu 官方劇照使用說明（常識範圍）'}}
_CHIZU_IMAGE_URLS = frozenset(row["url"] for row in CHIZU_STILLS.values())

def official_still(url):
 if isinstance(url,str) and url in _CHIZU_IMAGE_URLS:return True
 try:
  u=urlparse(url)
  return (u.scheme=='https' and u.netloc=='www.ghibli.jp' and not (u.query or u.fragment or u.params)
          and bool(re.fullmatch(r'/gallery/[a-z]+[0-9]{3}\.jpg',u.path)))
 except (ValueError,TypeError):return False

def allowed(url,redirect=False):
 try:
  u=urlparse(url);h=u.hostname or ''
  return official_still(url) or (u.scheme=='https' and not u.username and not u.password and not u.port and (h in HOSTS or (redirect and (h=='archive.org' or h.endswith('.archive.org')))))
 except ValueError:return False
class Redirects(HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if not allowed(newurl,True):raise ValueError('redirect destination not allowed')
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def signature(b):
 return b.startswith(b'\xff\xd8\xff') or b.startswith(b'\x89PNG\r\n\x1a\n') or b.startswith((b'GIF87a',b'GIF89a')) or (b[:4]==b'RIFF' and b[8:12]==b'WEBP') or (b[4:8]==b'ftyp' and b[8:12] in (b'avif',b'heic'))
def provider(url):
 h=urlparse(url).hostname
 # The two delivery domains share Wikimedia infrastructure.
 return 'wikimedia' if h in ('upload.wikimedia.org','thumb.wikimedia.org') else h

def retry_seconds(header,now=None):
 if not header:return 3
 try:
  if header.strip().isdigit():wait=int(header)
  else:wait=parsedate_to_datetime(header).timestamp()-(time.time() if now is None else now)
  return max(3,wait)
 except (ValueError,TypeError,OverflowError,OSError):
  return 3

def probe_once(url):
 if not allowed(url):return 'invalid_url',0
 opener=build_opener(Redirects())
 try:
  req=Request(url,headers={'User-Agent':'PICKImageIndex/1.6 (+https://github.com/'+os.getenv('GITHUB_REPOSITORY','')+')','Range':'bytes=0-63','Accept':'image/*'})
  with opener.open(req,timeout=12) as res:
   kind=res.headers.get_content_type();b=res.read(64)
   if res.status in (200,206) and kind.startswith('image/') and signature(b):return 'image_response_ok',0
   return 'not_image_response',0
 except HTTPError as e:
  return 'http_'+str(e.code),retry_seconds(e.headers.get('Retry-After') if e.headers else None) if e.code==429 else 0
 except Exception as e:
  return 'network_'+type(e).__name__,0

def live_batch(group,check=probe_once,pause=time.sleep):
 result={}
 deferred=[]
 def check_with_spacing(url):
  status,delay=check(url)
  if status!='http_429':pause(.4)
  elif delay<=60:pause(delay)
  return status,delay
 for i,url in enumerate(group):
  status,delay=check_with_spacing(url)
  if status=='http_429' and delay>60:
   # Respect a long Retry-After without tying up the whole build or marking a URL as verified.
   result[url]=status
   result.update({u:'deferred_provider_cooldown' for u in group[i+1:]})
   return result
  if status=='http_429' or status in ('http_500','http_502','http_503','http_504') or status.startswith('network_'):
   deferred.append(url)
  result[url]=status
 # Revisit each transient failure at most once, after the provider has had time to recover.
 for url in deferred:
  status,delay=check_with_spacing(url)
  result[url]=status
  if status=='http_429' and delay>60:break
 return result

def report(path,live=False):
 p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));entries=d['entries'];assert len(entries)==1591
 urls=list(dict.fromkeys(e['url'] for e in entries.values() if e.get('url')))
 checked={}
 if live:
  # Serialize each provider; only independent providers run in parallel.
  byhost=defaultdict(list)
  for u in urls:
   if u not in BUNDLED_PORTRAITS:byhost[provider(u)].append(u)
  with ThreadPoolExecutor(max_workers=4) as ex:
   for result in ex.map(live_batch,byhost.values()):checked.update(result)
 for e in entries.values():
  if e.get('url'):
   if e['url'] in BUNDLED_PORTRAITS:e['http_check']=bundled_portrait_check(e['url'],p.parent)
   elif live:e['http_check']=checked[e['url']]
   else:e.setdefault('http_check','not_tested')
  else:e['http_check']='native' if e['kind'] in ('flag','illustration') else 'missing_url'
 native=[e for e in entries.values() if e['kind'] in ('flag','illustration')]
 remote=[e for e in entries.values() if e.get('url')]
 missing=[e for e in entries.values() if not e.get('url') and e['kind'] not in ('flag','illustration')]
 passed=[e for e in remote if e['http_check']=='image_response_ok']
 notpassed=[e for e in remote if e['http_check']!='image_response_ok']
 summary={'total':len(entries),'remote_url_count':len(remote),'unique_remote_urls':len(urls),'native_art_count':len(native),'missing_count':len(missing),'http_image_ok_count':len(passed),'http_unverified_or_failed_count':len(notpassed),'all_urls_present':not missing,'all_url_checks_passed':not missing and not notpassed,'visual_and_rights_review_complete':False}
 p.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
 (p.parent/'coverage.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
 fields=['id','topic','name','kind','status','url','source','credit','license','label','http_check','load_check']
 for fn,rows in [('image-status.csv',entries.values()),('missing-images.csv',missing),('unverified-images.csv',notpassed)]:
  with (p.parent/fn).open('w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(['素材編號','主題','選項','類型','來源狀態','圖片網址','來源','作者','授權','專輯','HTTP 圖片檢查','其他檢查']);w.writerows([[e.get(k,'') for k in fields] for e in rows])
 print(json.dumps(summary,ensure_ascii=False,indent=2));return summary
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('map');a.add_argument('--live',action='store_true');args=a.parse_args();report(args.map,args.live)

