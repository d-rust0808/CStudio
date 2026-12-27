import re,json,html,urllib.request
H={"User-Agent":"Mozilla/5.0"}
def get(u):
    b=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30).read()
    for e in ("utf-8","euc-jp","cp932"):
        try: return b.decode(e)
        except UnicodeDecodeError: pass
    return b.decode("euc-jp","replace")
def clean(t): return "\n".join(x.strip() for x in html.unescape(re.sub(r"<[^>]+>","\n",re.sub(r"(?s)<(script|style).*?</\1>"," ",t))).splitlines() if len(x.strip())>12)
for u in ("https://plaza.rakuten.co.jp/outretit/diary/201110130000/","https://www.kobe-np.co.jp/news/tanba/202112/0014908666.shtml"):
    t=clean(get(u)); i=t.find("旗"); print("##",u,"\n",t[max(0,i-200):i+2600])
for i in ("19056788","8637517"):
    try:
        d=json.loads(get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=ext_id:{i}%20src:med&resultType=core&format=json")); r=d["resultList"]["result"][0]; print("##",r["title"],"\n",r.get("abstractText"))
    except Exception as e: print(i,e)
