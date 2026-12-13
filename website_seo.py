"""Deterministic public-site SEO build. Never reads private operational data.

Usage: python website_seo.py /path/to/public/site
Requires beautifulsoup4. Existing interactive routes and source prose are preserved.
"""
from pathlib import Path
import html
import json
import re
import sys
from urllib.parse import urljoin
from xml.sax.saxutils import escape
from bs4 import BeautifulSoup

SITES = {
 'word': ('這個詞，是什麼？','從生活情境認識心理、城市、數位與社會詞彙，閱讀三幕解釋、生活例子與原始來源。'),
 'beaver': ('河狸冷知識','從可信公開來源認識河狸的身體、行為、築壩與生態影響，閱讀冷知識與歷史故事。'),
 'crime': ('真實案件・一條線索','依公開來源整理不同國家的真實案件、時間線與司法結果，區分已知事實、說法與未確認資訊。'),
 'vote': ('台灣選舉與公共議題指南','查閱台灣選舉候選人與公共議題資料，閱讀環評、地方治理與產業專題，保留來源與查核界線。'),
 'room': ('這個房間，有點不對','大家來找碴：探索不同主題的原創房間，找出五處差異，體驗計時、線索與立體房間遊戲。'),
 'python': ('每天一點 Python','以繁體中文學習 Python 與資料分析，閱讀可執行程式、逐行解釋、練習與公開示例資料。'),
 'home': ('日常的非常好奇','從詞彙、河狸、真實案件與公共議題，到 Python 學習和房間找碴，探索日常的非常好奇。'),
}
E=lambda s:html.escape(str(s),quote=True)
TRACKING=''

def text(node):
 return re.sub(r'\s+',' ',node.get_text(' ',strip=True) if node else '').strip()

def clean(s):
 return re.sub(r'https?://\S+','',s).strip()

def write(path,content):
 path.parent.mkdir(parents=True,exist_ok=True)
 if not path.exists() or path.read_text('utf-8')!=content:
  path.write_text(content,encoding='utf-8')

def public_url(base,path):
 p=path.as_posix()
 return base+('' if p=='index.html' else p[:-10] if p.endswith('/index.html') else p)

def frame(title,body,base,route):
 return f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)}</title><link rel="stylesheet" href="{base}seo-reading.css">{TRACKING}</head><body><main><nav aria-label="閱讀導覽"><a href="{base}">返回互動首頁</a><a href="{base}reading.html">全部閱讀文章</a></nav><article><h1>{E(title)}</h1>{body}</article><footer><a href="{base}publisher.html">編輯與聯絡</a> · <a href="{base}privacy.html">隱私權</a></footer></main></body></html>'''

def paragraph(s):
 return ''.join('<p>'+E(p).replace('\n','<br>')+'</p>' for p in s.split('\n\n') if p.strip())

def reading_pages(root,key,base):
 pages={}; rows=[]
 if key=='word':
  soup=BeautifulSoup((root/'index.html').read_text('utf-8'),'html.parser')
  for card in soup.select('article[id^="term-"]'):
   ident=card['id'];title=text(card.h2);route='read/'+ident+'.html'
   sections=''.join(str(x) for x in card.select('details > section'))
   date=card.time.get('datetime','') if card.time else ''
   category=text(card.select_one('.term-category'))
   summary=card.get('data-recommendation-summary','')
   body=f'<p class="meta">{E(category)} · <time datetime="{E(date)}">{E(date)}</time></p><p class="intro">{E(summary)}</p>'+sections+f'<p><a href="{base}#{ident}">用三幕互動翻讀 →</a></p>'
   write(root/route,frame(title,body,base,route))
   pages[route]={'datePublished':date,'description':summary,'articleSection':category}
   rows.append((route,title,category))
 elif key=='beaver':
  data=json.loads((root/'api/v1/facts.json').read_text('utf-8'))['data']
  for row in data:
   if row.get('is_test'):continue
   ident=row['id']; assert re.fullmatch(r'[a-zA-Z0-9_-]+',ident)
   route='read/'+ident+'.html';title=row['title']
   body=f'<p class="meta">{E(row["category"])}</p><p class="intro">{E(row["fact"])}</p>'+paragraph(row['story'])
   date=row.get('published_date','');updated=row.get('updated_at','')
   # Preserve the source's genuine content dates, never today's build date.
   body+=f'<p>發布：<time datetime="{E(date)}">{E(date)}</time></p><h2>資料來源</h2><p><a href="{E(row["source_url"])}">{E(row["source_name"])}</a></p>'
   if row.get('threads_url'):body+=f'<p><a href="{E(row["threads_url"])}">Threads 原文</a></p>'
   body+=f'<p><a href="{base}#fact={E(ident)}">回到互動河狸百科 →</a></p>'
   write(root/route,frame(title,body,base,route))
   pages[route]={'datePublished':date,'dateModified':updated,'description':row['fact'],'articleSection':row['category']}
   rows.append((route,title,row['category']))
 elif key=='vote' and (root/'topics.json').exists():
  data=json.loads((root/'topics.json').read_text('utf-8'))
  for row in data['topics']:
   ident=row['id'];assert re.fullmatch(r'[a-zA-Z0-9_-]+',ident)
   route='notes/'+ident+'.html';title=row['title']
   body=f'<p class="intro">{E(row.get("summary",""))}</p><p>內容日期：{E(row.get("date",""))}；查核日期：{E(row.get("checkedAt",data.get("checkedAt","")))}</p>'
   for step in row.get('steps',[]):
    body+='<section><h2>'+E(step['speaker'])+'</h2>'+paragraph(step['text'])
    body+='<ul>'+''.join('<li><a href="'+E(u)+'">'+E(u)+'</a></li>' for u in step.get('sourceUrls',[]))+'</ul></section>'
   body+='<p>'+E(row.get('question',''))+'</p><p>本文為公開資料整理；查核日期不代表事件當天有新進展。請一併閱讀連結中的原始資料與完整專題。</p>'
   write(root/route,frame(title,body,base,route));pages[route]={'datePublished':row.get('date',''),'dateModified':row.get('checkedAt',data.get('checkedAt','')),'description':row.get('summary',''),'articleSection':row.get('category','')};rows.append((route,title,row.get('category','')))
 if rows:
  body='<p>以下為可直接閱讀與引用的內容。互動功能仍保留於首頁；原始資料與資訊界線請見各篇文末。</p><ul>'+''.join(f'<li><span>{E(cat)}</span> <a href="{route}">{E(title)}</a></li>' for route,title,cat in rows)+'</ul>'
  write(root/'reading.html',frame('閱讀索引｜'+SITES[key][0],body,base,'reading.html'))
  p=root/'index.html';s=p.read_text('utf8')
  s=re.sub(r'<!-- SEO-READING-START -->.*?<!-- SEO-READING-END -->','',s,flags=re.S)
  block=f'<!-- SEO-READING-START --><nav aria-label="完整文章閱讀索引" style="padding:1.5rem;text-align:center"><a href="{base}reading.html">閱讀全部文章與資料來源 →</a></nav><!-- SEO-READING-END -->'
  s=re.sub(r'</body>',lambda m:block+m[0],s,count=1,flags=re.I);write(p,s)
 return pages

def build(root):
 global TRACKING
 root=Path(root).resolve();host=(root/'CNAME').read_text('utf-8-sig').strip();key=host.split('.')[0]
 if key not in SITES:key='home'
 assert host.endswith('tooooodayistheday.com'),host
 base='https://'+host+'/';site,default=SITES[key]
 head=BeautifulSoup((root/'index.html').read_text('utf8'),'html.parser').head
 tracking=[]
 for tag in head.select('script'):
  src=tag.get('src','')
  if 'googletagmanager.com/' in src or ('dataLayer' in tag.get_text() and 'WordIntro' not in tag.get_text()):tracking.append(str(tag))
  elif src.split('?')[0].endswith('analytics.js'):
   tag['src']=urljoin(base,src);tracking.append(str(tag))
 TRACKING=''.join(tracking)
 info=reading_pages(root,key,base)
 # Existing case articles already have server-readable body and original evidence.
 if key=='crime':
  for row in json.loads((root/'cases.json').read_text('utf8'))['data']:
   info['cases/'+row['id']+'.html']={'datePublished':row['published_at'],'dateModified':row.get('reviewed_at',''),'description':clean(row['story'][0])[:150]}
 if key=='python' and (root/'data/entries.json').exists():
  for row in json.loads((root/'data/entries.json').read_text('utf8')):
   info['entries/'+row['date']+'.html']={'datePublished':row['date']}
 excluded=('api/','assets/','examples/')
 docs=[]
 for path in sorted(root.rglob('*.html')):
  rel=path.relative_to(root).as_posix()
  if rel.startswith(excluded) or rel in ('api-test.html','api-docs.html','integration-guide.html'):continue
  s=path.read_text('utf-8');soup=BeautifulSoup(s,'html.parser')
  s=re.sub(r'<!-- SEO-META-START -->.*?<!-- SEO-META-END -->','',s,flags=re.S)
  if not soup.head or not soup.body:continue
  title=text(soup.title) or site
  meta=info.get(rel,{})
  desc=default if rel=='index.html' else meta.get('description') or (soup.select_one('meta[name="description"]') or {}).get('content','')
  if not desc or (rel!='index.html' and desc==default):
   main=soup.select_one('article, main') or soup.body
   ps=[text(p) for p in main.select('p') if len(text(p))>25]
   desc=clean(' '.join(ps))[:150] or default
  desc=re.sub(r'\s+',' ',desc).strip()[:170]
  url=public_url(base,Path(rel));image=base+'assets/seo-cover.png'
  # Prefer genuine article imagery, not icons or unrelated nav images.
  if key=='crime' and rel.startswith('cases/'):
   row=next((r for r in json.loads((root/'cases.json').read_text('utf8'))['data'] if rel.endswith(r['id']+'.html')),None)
   if row and row['images']:image=base+row['images'][0]
  if key=='room' and rel.startswith('level-'):
   img=soup.select_one('.scene img')
   if img:image=urljoin(url,img['src'])
  # Remove duplicate or obsolete metadata while preserving tracking/scripts/styles.
  s=re.sub(r'<link\b(?=[^>]*\brel=["\']canonical["\'])[^>]*>','',s,flags=re.I)
  s=re.sub(r'<meta\b(?=[^>]*(?:name=["\'](?:description|robots|twitter:[^"\']+)["\']|property=["\']og:[^"\']+["\']))[^>]*>','',s,flags=re.I)
  is_article=rel in info or rel.startswith(('cases/','entries/','topics/','referendum/'))
  schema={'@context':'https://schema.org','@type':'Article' if is_article else 'CollectionPage' if rel in ('index.html','reading.html') else 'WebPage','@id':url+'#content','url':url,'name':title,'headline':title,'description':desc,'inLanguage':'zh-Hant','image':image,'isPartOf':{'@type':'WebSite','@id':base+'#website','name':site,'url':base},'publisher':{'@type':'Organization','name':'日常的非常好奇','url':'https://tooooodayistheday.com/'}}
  if is_article:
   schema['author']={'@type':'Person','name':'tooooodayistheday','url':base+'publisher.html'}
   for k in ('datePublished','dateModified','articleSection'):
    if meta.get(k):schema[k]=meta[k]
   refs=[]
   for a in (soup.select_one('article') or soup.select_one('main') or soup.body).select('a[href^="http"]'):
    href=a['href']
    if 'tooooodayistheday' not in href and 'threads.com' not in href:refs.append(href)
   if refs:schema['citation']=list(dict.fromkeys(refs))
  tags=f'<link rel="canonical" href="{E(url)}"><meta name="description" content="{E(desc)}"><meta name="robots" content="index,follow,max-image-preview:large">'
  for k,v in {'og:type':'article' if is_article else 'website','og:locale':'zh_TW','og:site_name':site,'og:title':title,'og:description':desc,'og:url':url,'og:image':image}.items():tags+=f'<meta property="{k}" content="{E(v)}">'
  for k,v in {'twitter:card':'summary_large_image','twitter:title':title,'twitter:description':desc,'twitter:image':image}.items():tags+=f'<meta name="{k}" content="{E(v)}">'
  tags+='<script type="application/ld+json">'+json.dumps(schema,ensure_ascii=False).replace('<','\\u003c')+'</script>'
  s=re.sub(r'</head>',lambda m:'<!-- SEO-META-START -->'+tags+'<!-- SEO-META-END -->'+m[0],s,count=1,flags=re.I);write(path,s)
  docs.append((url,meta.get('dateModified') or meta.get('datePublished')))
 write(root/'robots.txt','User-agent: *\nAllow: /\n\nSitemap: '+base+'sitemap.xml\n')
 sm='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+escape(url)+'</loc>'+('<lastmod>'+escape(date)+'</lastmod>' if date else '')+'</url>' for url,date in docs)+'</urlset>\n'
 write(root/'sitemap.xml',sm)
 write(root/'seo-reading.css','body{margin:0;background:#f7f3e8;color:#292333;font:18px/1.9 system-ui,"Microsoft JhengHei",sans-serif}main{max-width:780px;margin:auto;padding:28px 22px}h1{font-size:clamp(30px,6vw,48px);line-height:1.4}h2,h3{line-height:1.5;margin-top:2em}a{color:#332447;text-underline-offset:4px;overflow-wrap:anywhere}nav{display:flex;gap:24px;flex-wrap:wrap}li{margin:12px 0}.meta,footer{font-size:15px}.intro{font-size:21px}footer{margin-top:64px;border-top:1px solid;padding-top:24px}a:focus-visible{outline:3px solid #332447;outline-offset:4px}img{max-width:100%;height:auto}pre{overflow:auto}p{overflow-wrap:anywhere}')
 write(root/'SEO.md','''# SEO 與可引用內容

執行 `python website_seo.py .`（需 beautifulsoup4）後再發布。
此產生器保留互動頁與既有文章，補上標準網址、描述、Open Graph、Twitter card、JSON-LD、robots.txt 與 sitemap.xml。
詞彙、河狸與公共議題另有可直接閱讀的文章與 reading.html 索引；資料只取本站已公開內容，不取私人紀錄。
發布與查核日期沿用內容資料，未提供時省略，不以建置日期冒充查核日期。
結構化資料與可讀來源協助理解，不能保證收錄、排名或 AI 引用。llms.txt 並非 Google 的必要條件。
新增文章後需重跑產生器；日常發布流程會維護產物，GitHub Actions 另做一致性檢查。
Search Console 的帳號驗證、網站地圖提交及索引結果仍須從該服務確認。
''')
 return {'site':key,'domain':base,'pages':len(docs),'readable_articles':len(info)}

if __name__=='__main__':print(json.dumps(build(Path(sys.argv[1] if len(sys.argv)>1 else '.')),ensure_ascii=False))
