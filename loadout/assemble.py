import re, json, sys
s=open('orig.html',encoding='utf-8').read()
man=json.loads(re.search(r'<script type="__bundler/manifest">(.*?)</script>', s, re.S).group(1))
L=open('template.html').read()
st1_a=L.find('<style>'); st1_b=L.find('</style>',st1_a)+8
fonts=L[st1_a:st1_b]
for uid,v in man.items(): fonts=fonts.replace(f'url("{uid}")', f'url("data:{v["mime"]};base64,{v["data"]}")')
theme=L[11754:L.find('</style>',11754)+8]
headmeta=L[:st1_a]
b0=L.find('<body>')+6; hdr=L.find('<header class="top">'); scene=L[b0:hdr]
ls=L.rfind('<script>'); extra=L[ls:L.find('</script>',ls)+9]
P=open('../site/courtside_page.html').read()
my_css=P[P.find('<style>')+7:P.find('</style>')]
need=[]
for blk in ['/* games */','/* game center (live play-by-play) */','/* front page */']:
    i=my_css.find(blk); j=my_css.find('/*', i+len(blk)); need.append(my_css[i:j])
extra_css='<style>\n/* added: games tab + live play-by-play, compact header */\n'+'\n'.join(need)+'\n'+open('overrides.css').read()+'\n</style>'
body_main=P[P.find('</style>')+8:]
body_main=body_main.replace('<h1 class="brand">Courtside <span>Stats</span></h1>','<h1 class="brand">NBA <span>Chip Equity</span></h1>')
scene=scene.replace('<div class="ghost">COURTSIDE</div>','<div class="ghost"></div>').replace('Courtside // loadout bay 07 // 2000-01 → 2025-26','NBA Chip Equity // 1996-97 → ' + json.load(open('../site/data.json'))['seasons'][-1])
headmeta=headmeta.replace('<title>Courtside Stats — Loadout</title>','<title>NBA Chip Equity</title>')
# link preview (iMessage, Discord, X, LinkedIn...): pass your site address as the 2nd argument
SITE = (sys.argv[2] if len(sys.argv) > 2 else "https://YOUR-SITE.netlify.app").rstrip("/")
DESC = ("Every NBA player and team since 1996-97. Chip Equity impact ratings built from every possession, "
        "head-to-head comparisons, playoff series odds that pick 76% of winners, and live games with play-by-play.")
OG = f"""<meta name="description" content="{DESC}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="NBA Chip Equity">
<meta property="og:title" content="NBA Chip Equity">
<meta property="og:description" content="{DESC}">
<meta property="og:url" content="{SITE}/">
<meta property="og:image" content="{SITE}/preview.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="NBA Chip Equity">
<meta name="twitter:description" content="{DESC}">
<meta name="twitter:image" content="{SITE}/preview.png">
<meta name="theme-color" content="#050505">
<link rel="icon" href="favicon.ico" sizes="48x48">
<link rel="icon" href="favicon.svg" type="image/svg+xml" sizes="any">
<link rel="icon" href="favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="site.webmanifest">
"""
headmeta=headmeta.replace('<title>NBA Chip Equity</title>','<title>NBA Chip Equity</title>\n'+OG)
# design layer (black / red, mobile first): design.css after the other styles, design.js after the other scripts
design_css='<style>\n'+open('design.css').read()+'</style>'
design_js=open('design.js').read().rstrip('\n')
out=headmeta+fonts+theme+extra_css+'\n'+design_css+'\n</head>\n<body>\n'+scene+body_main.strip()+'\n'+extra+'\n'+design_js+'\n</body></html>\n'
# trophy in the centre of the basketball
out=out.replace('<div class="ballwrap"><div class="ball"><div class="seams"><i class="h"></i><i class="v"></i><i class="l"></i><i class="r"></i></div></div></div>',
                '<div class="ballwrap"><div class="ball"><div class="seams"><i class="h"></i><i class="v"></i><i class="l"></i><i class="r"></i></div></div><img class="ball-trophy" src="trophy-hero.svg" alt=""></div>',1)
# gold / black: every red in the theme maps to a gold of the same weight (team colours are upper-case hex and untouched)
import re
# negative-number reds and the percentile colours stay as they are
KEEP=["#st-out .neg{color:#ff9393}"] + re.findall(r"^\.t\d+,\.p\d+\{.*\}$", open("design.css").read(), re.M)   # the percentile palette stays as written
for i,k in enumerate(KEEP): out=out.replace(k, f"@@KEEP{i}@@")
GOLD={"#ff2a3d":"#f2b632","#ff1838":"#e0a21c","#c4001c":"#8a6408","#ff6b78":"#f7cf6b","#ff8a94":"#f9da8a","#ff9393":"#f9db8c",
      "#ff7a86":"#f8d47c","#ffc2c8":"#fbe8b8","#f6c4bd":"#f6e2b4","#d98a82":"#d9b36e","#fff3ef":"#fff8e6","#ff7a2a":"#ffd36a",
      "#f06a1c":"#e3a51e","#c2410c":"#9c6c08","#ffb070":"#ffe08a","#6a1a04":"#4a3404","#1a0104":"#120d02","#1c0402":"#140e02","#a3162a":"#9a6f0a","#e0142a":"#d99a17","#7a0612":"#7a5306","#1a0003":"#1a1100","#3d0009":"#2e2205"}
for k,v in GOLD.items(): out=re.sub(re.escape(k)+r"(?![0-9a-fA-F])", v, out)
RGB={(255,42,61):(242,182,50),(255,60,60):(242,182,50),(255,40,60):(242,182,50),(255,77,77):(242,182,50),(255,24,56):(224,162,28),
     (255,30,50):(242,182,50),(255,90,30):(242,170,40),(255,120,90):(255,205,100),(196,0,28):(138,100,8),(31,2,6):(22,16,3),
     (40,0,0):(30,20,0),(60,10,0):(50,35,0)}
def _rgb(m):
    t=tuple(int(x) for x in m.group(2).split(","))
    return m.group(1)+",".join(map(str,RGB[t])) if t in RGB else m.group(0)
out=re.sub(r"(rgba?\()\s*(\d+\s*,\s*\d+\s*,\s*\d+)", lambda m: _rgb(type("M",(object,),{"group":lambda self,i: m.group(1) if i==1 else re.sub(r"\s","",m.group(2))})()), out)
for i,k in enumerate(KEEP): out=out.replace(f"@@KEEP{i}@@", k)
open(sys.argv[1],'w').write(out); print('wrote', len(out))
