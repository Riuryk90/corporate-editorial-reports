#!/usr/bin/env python3
"""Modelo de maquetación de un informe ya escrito (**[EXPERIMENTAL]**, CER-QUALITY-01-R1).

El navegador local coloca el documento y devuelve, por página, los textos con su función, tamaño, color, fondo y líneas, los
bloques de la retícula, los huecos y las cajas de gráficos y fotografías. No juzga nada: lo usan `quality.py` y
`quality_diff.py`. Sin navegador devuelve None y quien lo llama declara sus controles como no probados.
"""

from __future__ import annotations

import html
import json
import os
import pathlib
import re
import subprocess
import tempfile

import pdf_build

# Las posiciones van en milímetros desde la esquina de su página.
SCRIPT = r"""<script>(function(){var MM=96/25.4;
function rgb(s){var m=/rgba?\(([^)]+)\)/.exec(s||'');if(!m)return null;var v=m[1].split(/[ ,\/]+/).map(Number);return{r:v[0],g:v[1],b:v[2],a:v.length>3?v[3]:1}}
function n2(x){return Math.round(x*100)/100}
var ROLES=[['.chip,.mk','mark'],['.code','code'],['.register .k','action-kicker'],['.register .n,.card .n','ordinal'],['.headline,.sumh,.cv-full h1,.cv-split h1,.cv-type h1,.index h2','headline'],['.question','question'],['.run','run'],
['.foot','foot'],['.exnote','note'],['.extitle','extitle'],['.figs .v,.sumfigs .v','figure'],['.figs .l,.sumfigs .l','figure-label'],
['.figs .c,.sumfigs .c','figure-note'],['.st .k,.card .k,.register .k','kicker'],['.register .why','support'],['.register .do','action'],['.card p','action'],
['.st p','body'],['.biglead,p.lead','lead'],['thead th','table-head'],['tbody th','table-label'],['td','table-cell'],
['.toc2','toc'],['.cover','cover'],['.back','method']];
function role(e){for(var i=0;i<ROLES.length;i++)if(e.closest(ROLES[i][0]))return ROLES[i][1];return'other'}
var out=[];
[].forEach.call(document.querySelectorAll('section.page'),function(p){var P=p.getBoundingClientRect();
function box(r){return[n2((r.left-P.left)/MM),n2((r.top-P.top)/MM),n2(r.width/MM),n2(r.height/MM)]}
var photos=[].map.call(p.querySelectorAll('figure.ph'),function(f){var i=f.querySelector('img'),s=i?getComputedStyle(i):null;
return{id:f.getAttribute('data-photo')||'',box:box(f.getBoundingClientRect()),nw:i?i.naturalWidth:0,nh:i?i.naturalHeight:0,
fit:s?s.objectFit:'',pos:s?s.objectPosition:''}});
var shots=[].map.call(p.querySelectorAll('figure.ph'),function(f){return f.getBoundingClientRect()});
var panels=[];[p].concat([].slice.call(p.querySelectorAll('*'))).forEach(function(e){if(e.closest('svg'))return;var s=getComputedStyle(e),c=rgb(s.backgroundColor),img=s.backgroundImage!=='none';
if(img||(c&&c.a>0)){var r=e.getBoundingClientRect();if(r.width&&r.height)panels.push({r:r,c:img?null:c,s:r.width*r.height,i:panels.length})}});
function inside(q,x,y){return x>q.left&&x<q.right&&y>q.top&&y<q.bottom}
function backdrop(r){var x=(r.left+r.right)/2,y=(r.top+r.bottom)/2,shot=shots.filter(function(q){return inside(q,x,y)})[0],area=shot?shot.width*shot.height*.99:0;
var under=panels.filter(function(q){return inside(q.r,x,y)}).sort(function(a,b){return a.s-b.s||b.i-a.i}),mix={r:0,g:0,b:0},left=1;
function add(c,a){mix.r+=c.r*a*left;mix.g+=c.g*a*left;mix.b+=c.b*a*left;left*=1-a}
for(var k=0;k<under.length&&left>.001;k++){var q=under[k];if((shot&&q.s>=area)||!q.c)return null;add(q.c,q.c.a)}
if(left>.001){if(shot)return null;add({r:255,g:255,b:255},1)}
return{r:Math.round(mix.r),g:Math.round(mix.g),b:Math.round(mix.b),a:1}}
function col(c){return c?[c.r,c.g,c.b]:null}
var els=[],seen=[],w=document.createTreeWalker(p,NodeFilter.SHOW_TEXT),n,k=0;
while(n=w.nextNode()){var e=n.parentElement;if(!n.nodeValue.trim()||e.closest('svg,style,script'))continue;
var s=getComputedStyle(e);if(s.visibility==='hidden'||+s.opacity===0)continue;var g=document.createRange();g.selectNodeContents(n);
var rects=[].filter.call(g.getClientRects(),function(r){return r.width&&r.height});if(!rects.length)continue;
var host=e.closest('p,li,h1,h2,h3,th,td,div')||e,idx=seen.indexOf(host);if(idx<0){idx=seen.length;seen.push(host)}
var broken=0,re=/\d (MUSD|MM\$|%|pp\b|millones\b|miles\b)/g,m;
while(m=re.exec(n.nodeValue)){var a=document.createRange();a.setStart(n,m.index);a.setEnd(n,m.index+1);var b=document.createRange();b.setStart(n,m.index+2);b.setEnd(n,m.index+3);
if(Math.abs(a.getBoundingClientRect().top-b.getBoundingClientRect().top)>2)broken++}
var pt=parseFloat(s.fontSize)*.75,lh=parseFloat(s.lineHeight);
els.push({i:k++,h:idx,role:role(e),text:n.nodeValue.replace(/\s+/g,' ').trim(),pt:n2(pt),lead:lh?n2(lh/parseFloat(s.fontSize)):null,
fg:col(rgb(s.color)),bg:col(backdrop(rects[0])),r:rects.map(box),svg:0,broken:broken,dense:e.closest('.fin.dense')?1:0})}
var hosts=seen.map(function(host,idx){var tag=host.tagName.toLowerCase();if(tag!=='p'&&tag!=='h1'&&tag!=='h2')return null;
var words=[],tw=document.createTreeWalker(host,NodeFilter.SHOW_TEXT),t;while(t=tw.nextNode()){if(t.parentElement.closest('.chip,.mk,sup'))continue;var rx=/[^\s\u00a0]+/g,q;while(q=rx.exec(t.nodeValue)){var g=document.createRange();g.setStart(t,q.index);g.setEnd(t,q.index+q[0].length);var r=g.getClientRects()[0];if(r)words.push([r.top,r.bottom,q[0]])}}
var lines=[];words.forEach(function(x){var last=lines[lines.length-1],mid=(x[0]+x[1])/2;if(last&&mid>last[0]&&mid<last[1])last[2].push(x[2]);else lines.push([x[0],x[1],[x[2]]])});
return{h:idx,lines:lines.length,chars:host.textContent.replace(/\s+/g,' ').trim().length,tail:lines.length>1?lines[lines.length-1][2]:[]}}).filter(Boolean);
var charts=[];[].forEach.call(p.querySelectorAll('svg.chart'),function(svg){var R=svg.getBoundingClientRect(),vb=svg.viewBox.baseVal,sc=R.width/(vb.width||1);
charts.push({box:box(R),type:svg.getAttribute('data-chart')||''});var rs=[].slice.call(svg.querySelectorAll('rect'));
[].forEach.call(svg.querySelectorAll('text'),function(t){var r=t.getBoundingClientRect(),s=getComputedStyle(t),x=(r.left+r.right)/2,y=(r.top+r.bottom)/2,bg=backdrop(r);
rs.forEach(function(q){var b=q.getBoundingClientRect(),c=rgb(getComputedStyle(q).fill);if(c&&x>b.left&&x<b.right&&y>b.top&&y<b.bottom)bg=c});
if(r.width&&r.height)els.push({i:k++,h:-1,role:'chart',text:t.textContent.replace(/\s+/g,' ').trim(),pt:n2(parseFloat(s.fontSize)*sc*.75),lead:null,fg:col(rgb(s.fill)),bg:col(bg),r:[box(r)],svg:charts.length,broken:0,dense:0})})});
var blocks={};[['content','.content'],['run','.run'],['headline','.headline,.sumh'],['cbody','.cbody'],['foot','.foot'],['col','.cbody>.col'],
['ex','.row-ex>.ex'],['st','.sts>.st,.cards>.card']].forEach(function(b){blocks[b[0]]=[].map.call(p.querySelectorAll(b[1]),function(e){return box(e.getBoundingClientRect())})});
var gap=0,body=p.querySelector('.cbody');if(body){var spans=[];
body.querySelectorAll('p,li,tr,h2,h3,svg.chart,.fg,.n').forEach(function(e){var r=e.getBoundingClientRect();
if(e.tagName.toLowerCase()==='svg'){var b=e.getBBox(),sc=r.height/(e.viewBox.baseVal.height||1);spans.push([r.top+b.y*sc,r.top+(b.y+b.height)*sc])}
else if(r.height)spans.push([r.top,r.bottom])});
var B=body.getBoundingClientRect(),foot=p.querySelector('.foot'),end=foot?foot.getBoundingClientRect().top:B.bottom,at=B.top;
spans.sort(function(a,b){return a[0]-b[0]});spans.forEach(function(s){if(s[0]-at>gap)gap=s[0]-at;if(s[1]>at)at=s[1]});if(end-at>gap)gap=end-at}
var align=[];p.querySelectorAll('table').forEach(function(t){var cols={};[].forEach.call(t.querySelectorAll('tbody tr'),function(tr){
[].forEach.call(tr.children,function(c,i){if(/^[(+\u2212-]?\d/.test(c.textContent.trim()))(cols[i]=cols[i]||{})[getComputedStyle(c).textAlign]=1})});
for(var i in cols)if(Object.keys(cols[i]).length>1)align.push('columna '+(+i+1))});
out.push({kind:p.getAttribute('data-kind')||'',cls:p.className,size:box(P).slice(2),els:els,hosts:hosts,charts:charts,photos:photos,
blocks:blocks,gap:Math.round(gap/MM),align:align})});
var pre=document.createElement('pre');pre.id='cer-layout';pre.textContent=JSON.stringify(out);document.body.appendChild(pre)})()</script>"""

_RESULT = re.compile(r'<pre id="cer-layout">(.*?)</pre>', re.S)
TIMEOUT_S = 120
ATTEMPTS = 3      # el lanzador de Edge puede volver sin salida (IA-17, causa no determinada): se repite antes de abstenerse


def measure(doc: str, timeout: float = TIMEOUT_S):
    """[modelo de cada página] o None si no hay navegador local o no se pudo medir."""
    edge = pdf_build.find_edge()
    if edge is None or "</body>" not in doc:
        return None
    head, _sep, tail = doc.rpartition("</body>")
    with tempfile.TemporaryDirectory(prefix="layout-", ignore_cleanup_errors=True) as tmp:
        source = os.path.join(tmp, "layout.html")
        with open(source, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(head + SCRIPT + "</body>" + tail)
        command = [edge, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                   "--disable-component-update", "--user-data-dir=" + os.path.join(tmp, "profile"), "--dump-dom",
                   pathlib.Path(source).as_uri()]
        for _attempt in range(ATTEMPTS):
            try:
                done = subprocess.run(command, capture_output=True, timeout=timeout, check=False)
            except (OSError, subprocess.TimeoutExpired):
                return None
            found = _RESULT.findall(done.stdout.decode("utf-8", "replace"))
            if found:
                break
    if not found:
        return None
    try:
        return json.loads(html.unescape(found[-1]))
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------ lecturas comunes del modelo
def contrast(fg, bg) -> float:
    def luminance(colour):
        parts = [c / 255 for c in colour]
        r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = luminance(fg), luminance(bg)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def low_contrast(element) -> float | None:
    """Razón de contraste si no llega a lo que pide su tamaño; None si llega o no se puede medir (foto o degradado)."""
    if not element["fg"] or not element["bg"]:
        return None
    ratio = contrast(element["fg"], element["bg"])
    return ratio if ratio < (3.0 if element["pt"] >= 18 else 4.5) - 0.05 else None


def overlaps(page) -> list:
    """Parejas de textos que se pisan: [(es_de_gráfico, texto, texto)]. Se mira el centro de cada línea, no su caja entera."""
    boxes = [(x, y, w, h, el) for el in page["els"] for x, y, w, h in el["r"]]
    out = []
    for i, (ax, ay, aw, ah, a) in enumerate(boxes):
        for bx, by, bw, bh, b in boxes[i + 1:]:
            if a["i"] == b["i"]:
                continue
            ox = min(ax + aw, bx + bw) - max(ax, bx)
            oy = min(ay + ah * 0.8, by + bh * 0.8) - max(ay + ah * 0.2, by + bh * 0.2)
            if ox > 0.4 and oy > min(ah, bh) * 0.6 * 0.3:
                out.append((bool(a["svg"] and b["svg"]), a["text"][:18], b["text"][:18]))
    return out


def outside(page) -> list:
    width, height = page["size"]
    return [el["text"][:18] for el in page["els"] for x, y, w, h in el["r"]
            if x + w > width + 0.3 or x < -0.3 or y + h > height + 0.3]
