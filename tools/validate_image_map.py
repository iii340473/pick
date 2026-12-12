#!/usr/bin/env python3
"""Check fixed URL availability without saving image files; never equate HTTP success with visual or rights approval."""
import argparse, csv, json, os, re, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError

HOSTS={'upload.wikimedia.org','thumb.wikimedia.org','cdn.myanimelist.net','coverartarchive.org'}
def allowed(url,redirect=False):
 try:
  u=urlparse(url);h=u.hostname or ''
  return u.scheme=='https' and not u.username and not u.password and not u.port and (h in HOSTS or (redirect and (h=='archive.org' or h.endswith('.archive.org'))))
 except ValueError:return False
class Redirects(HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if not allowed(newurl,True):raise ValueError('redirect destination not allowed')
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def signature(b):
 return b.startswith(b'\xff\xd8\xff') or b.startswith(b'\x89PNG\r\n\x1a\n') or b.startswith((b'GIF87a',b'GIF89a')) or (b[:4]==b'RIFF' and b[8:12]==b'WEBP') or (b[4:8]==b'ftyp' and b[8:12] in (b'avif',b'heic'))
def probe(url):
 if not allowed(url):return 'invalid_url'
 opener=build_opener(Redirects())
 for attempt in range(2):
  try:
   req=Request(url,headers={'User-Agent':'PICKImageIndex/1.6 (+https://github.com/'+os.getenv('GITHUB_REPOSITORY','')+')','Range':'bytes=0-63','Accept':'image/*'})
   with opener.open(req,timeout=12) as res:
    kind=res.headers.get_content_type();b=res.read(64)
    if res.status in (200,206) and kind.startswith('image/') and signature(b):return 'image_response_ok'
    return 'not_image_response'
  except HTTPError as e:
   if e.code not in (429,500,502,503,504):return 'http_'+str(e.code)
   time.sleep(2+attempt*3)
   error='http_'+str(e.code)
  except Exception as e:
   error='network_'+type(e).__name__
   time.sleep(1)
 return error

def report(path,live=False):
 p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));entries=d['entries'];assert len(entries)==1591
 urls=list(dict.fromkeys(e['url'] for e in entries.values() if e.get('url')))
 checked={}
 if live:
  # Rate limit per host; do not hammer public image servers.
  byhost=defaultdict(list)
  for u in urls:byhost[urlparse(u).hostname].append(u)
  def batch(group):
   result={}
   for u in group:
    result[u]=probe(u);time.sleep(.4)
   return result
  with ThreadPoolExecutor(max_workers=4) as ex:
   for result in ex.map(batch,byhost.values()):checked.update(result)
 for e in entries.values():
  if e.get('url'):
   if live:e['http_check']=checked[e['url']]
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
