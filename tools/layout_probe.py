#!/usr/bin/env python3
"""Modelo de maquetación de un informe ya escrito (**[EXPERIMENTAL]**, CER-QUALITY-01-R1).

El navegador local coloca el documento y devuelve, por página, los textos con su función, tamaño, color, fondo y líneas, los
bloques de la retícula, los huecos y las cajas de gráficos y fotografías. En cada gráfico anota además lo que el navegador no
deja ver (`seen`): estilos calculados, tamaño, posición, texto encima y qué hay en los puntos donde se dibuja cada marca, en
pantalla y con las reglas de impresión; no compara píxeles. No juzga nada: lo usan `quality.py` y `quality_diff.py`.

El modelo vuelve por la salida de `--dump-dom` y, si llega vacía, dentro de un PDF temporal impreso por el mismo navegador
(sin abrir puertos ni usar la red). Sin navegador o sin respuesta por ninguna vía devuelve None, con su motivo en
`measure_detail`, y quien lo llama declara sus controles como no probados.
"""

from __future__ import annotations

import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import zlib

import pdf_build

# Control visual de gráficos (RA-04): `watch` trae, por gráfico, sus marcas, claves, líneas y rótulos con el fondo de cada uno.
_SEEN = r"""
var SHOWN=.35,OPAQUE=.6,APART=1.12;
function lum(c){var v=[c.r,c.g,c.b].map(function(x){x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)});return .2126*v[0]+.7152*v[1]+.0722*v[2]}
function apart(a,b){var x=lum(a),y=lum(b);return(Math.max(x,y)+.05)/(Math.min(x,y)+.05)}
function chain(e){var op=1;for(var n=e;n&&n.nodeType===1;n=n.parentElement){var s=getComputedStyle(n);
var why=s.display==='none'?'no se muestra (display:none)':s.contentVisibility==='hidden'?'tiene el contenido oculto':s.clipPath!=='none'?'está recortado (clip-path)':
s.maskImage&&s.maskImage!=='none'?'lleva una máscara':s.filter!=='none'?'lleva un filtro':s.mixBlendMode!=='normal'?'se mezcla con el fondo':'';
if(why)return{why:why,op:0};op*=+s.opacity}
if(getComputedStyle(e).visibility!=='visible')return{why:'está oculto (visibility)',op:0};
return{why:op<SHOWN?'es casi transparente (opacidad '+n2(op)+')':'',op:op}}
function shade(e){var op=1;for(var n=e;n&&n.nodeType===1;n=n.parentElement)op*=+getComputedStyle(n).opacity;return getComputedStyle(e).visibility==='visible'?op:0}
function stops(v){var m=/#([^"')]+)/.exec(v),g=m&&document.getElementById(m[1]);if(!g)return 0;return Math.max.apply(null,[0].concat([].map.call(g.querySelectorAll('stop'),
function(t){var s=getComputedStyle(t),c=rgb(s.stopColor);return(c?c.a:1)*+s.stopOpacity})))}
function paints(e,op){var s=getComputedStyle(e),out=[],tag=e.tagName.toLowerCase();
function add(v,o){if(!v||v==='none')return;if(v.indexOf('url(')===0){var a=stops(v)*o*op;if(a>0)out.push({c:null,a:a});return}var c=rgb(v);if(c&&c.a*o*op>0)out.push({c:c,a:c.a*o*op})}
if(tag!=='line')add(s.fill,+s.fillOpacity);if(parseFloat(s.strokeWidth)>0)add(s.stroke,+s.strokeOpacity);return out}
function solid(s){var c=rgb(s.backgroundColor);return s.backgroundImage!=='none'||!!(c&&c.a>=OPAQUE)}
function veil(e){return['::before','::after'].some(function(k){var q=getComputedStyle(e,k);return q.content!=='none'&&q.content!=='normal'&&q.position!=='static'&&solid(q)})}
function covers(e,m,svg,isText){if(e.contains(m))return veil(e);var tag=e.tagName.toLowerCase(),op=shade(e);if(op<OPAQUE)return false;
if(e instanceof SVGElement&&tag!=='svg'){if(tag==='text'||tag==='tspan')return false;if(tag==='image'||tag==='use'||tag==='foreignobject')return true;
var own=e.ownerSVGElement===svg;if(own&&!isText&&e.hasAttribute('data-t'))return false;
if(own&&(tag==='line'||tag==='polyline')&&parseFloat(getComputedStyle(e).strokeWidth)<=5)return false;
return paints(e,op).some(function(p){return p.a>=OPAQUE})}
return/^(img|video|canvas|iframe|object|embed)$/.test(tag)||solid(getComputedStyle(e))||veil(e)}
function hit(X,Y,m,svg,isText){window.scrollTo(X-innerWidth/2,Y-innerHeight/2);
var list=document.elementsFromPoint(X-window.scrollX,Y-window.scrollY),i=list.indexOf(m),above=i<0?list:list.slice(0,i),top=null;
for(var k=0;k<above.length;k++)if(covers(above[k],m,svg,isText)){top=above[k];break}
return{reached:i>=0,top:top,below:i<0?[]:list.slice(i+1)}}
function under(below,svg,other){for(var k=0;k<below.length;k++){var b=below[k];if(b.ownerSVGElement===svg&&b.tagName.toLowerCase()==='rect'){
var p=paints(b,shade(b)).filter(function(q){return q.c&&q.a>=OPAQUE});if(p.length)return p[0].c}}return other}
function samples(e){var tag=e.tagName.toLowerCase(),sx=window.scrollX,sy=window.scrollY,out=[];
if(tag==='polyline'||tag==='line'){var M=e.getScreenCTM(),pts=[],i;
if(tag==='line')pts=[{x:e.x1.baseVal.value,y:e.y1.baseVal.value},{x:e.x2.baseVal.value,y:e.y2.baseVal.value}];
else for(i=0;i<e.points.numberOfItems;i++)pts.push(e.points.getItem(i));
var step=Math.max(1,Math.ceil((pts.length-1)/8));for(i=0;i<pts.length-1;i+=step)[.25,.5,.75].forEach(function(t){var q=e.ownerSVGElement.createSVGPoint();
q.x=pts[i].x+(pts[i+1].x-pts[i].x)*t;q.y=pts[i].y+(pts[i+1].y-pts[i].y)*t;q=q.matrixTransform(M);out.push([q.x+sx,q.y+sy])})}
else{var r=e.getBoundingClientRect();(tag==='text'?[[.25,.5],[.5,.5],[.75,.5]]:[[.5,.5],[.3,.5],[.7,.5],[.5,.3],[.5,.7]]).forEach(function(f){
out.push([r.left+r.width*f[0]+sx,r.top+r.height*f[1]+sy])})}return out}
function named(e){var c=(e.getAttribute('class')||'').trim().split(/\s+/)[0];return'<'+e.tagName.toLowerCase()+(c?'.'+c:'')+'>'}
function see(item,w,stats){var e=item.e,svg=w.svg,tag=e.tagName.toLowerCase(),text=tag==='text',key=e.hasAttribute('data-key');
if(text&&!e.textContent.trim())return null;
if(tag==='rect'&&!key&&(+e.getAttribute('width')<=.6||+e.getAttribute('height')<=.6))return null; /* cifra cero: no hay barra */
stats.n++;var what=key?'la clave de la leyenda':e.hasAttribute('data-t')?'la marca «'+e.getAttribute('data-t')+'»':text?'el rótulo «'+e.textContent.trim().slice(0,40)+'»':
'la línea'+(e.getAttribute('data-series')?' «'+e.getAttribute('data-series')+'»':'');
var c=chain(e);if(c.why)return what+' '+c.why;var ps=paints(e,c.op).filter(function(p){return p.a>=SHOWN});if(!ps.length)return what+' no tiene relleno ni trazo visibles';
var r=e.getBoundingClientRect(),S=svg.getBoundingClientRect(),P=w.page.getBoundingClientRect(),x=(r.left+r.right)/2,y=(r.top+r.bottom)/2;
if(!r.width&&!r.height)return what+' no ocupa sitio en pantalla';
if(x<P.left-1||x>P.right+1||y<P.top-1||y>P.bottom+1||x<S.left-8||x>S.right+8||y<S.top-8||y>S.bottom+8)return what+' cae fuera del área visible';
if((tag==='circle'||tag==='rect')&&Math.max(r.width,r.height)<1.9||text&&r.height<5)return what+' es imperceptible en la página';
if(tag==='circle'||tag==='rect'){var b=[(r.left-P.left)/MM,(r.top-P.top)/MM,r.width/MM,r.height/MM],sum=0;
w.text.forEach(function(el){el.r.forEach(function(q){var ox=Math.min(b[0]+b[2],q[0]+q[2])-Math.max(b[0],q[0]),oy=Math.min(b[1]+b[3],q[1]+q[3])-Math.max(b[1],q[1]);
if(ox>0&&oy>0)sum+=ox*oy})});var cov=Math.min(1,sum/(b[2]*b[3]||1));if(cov>stats.cover)stats.cover=n2(cov);if(cov>.85&&!key)return what+' queda tapada por texto'}
var da=getComputedStyle(e).strokeDasharray,whole=e.style.strokeDasharray;
if(da&&da!=='none'){var v=da.split(/[\s,]+/).map(parseFloat);if(v.length%2)v=v.concat(v);var on=0,all=0;v.forEach(function(x,i){all+=x;if(i%2===0)on+=x});
if(all&&on/all<.2)return what+' casi no se dibuja (trazo discontinuo)';e.style.strokeDasharray='none'} /* los huecos no son «tapado» */
var pts=samples(e),reached=0,covered=0,by=null,back=null;pts.forEach(function(q){var h=hit(q[0],q[1],e,svg,text);
if(h.reached){reached++;if(!back)back=under(h.below,svg,item.under)}if(h.top){covered++;by=by||h.top}});e.style.strokeDasharray=whole;
if(covered>pts.length*(tag==='polyline'?.5:.6))return what+' queda bajo '+named(by);
if(!reached)return what+' no se ve donde se dibuja (recortado o fuera de la vista)';
if(back&&!ps.some(function(p){return!p.c||apart(p.c,back)>=APART}))return what+' no se distingue del fondo';
return null}
function toPrint(){var n=0;[].forEach.call(document.styleSheets,function(sh){try{if(sh.media&&/print/i.test(sh.media.mediaText)){sh.media.mediaText='all';n++}
(function walk(rules){[].forEach.call(rules,function(r){if(r.media&&!r.href){var t=r.media.mediaText;if(/print/i.test(t)){r.media.mediaText='all';n++}else if(/screen/i.test(t)){r.media.mediaText='print';n++}}
if(r.cssRules)walk(r.cssRules)})})(sh.cssRules)}catch(e){}});return n}
function lookAll(watch){[].forEach.call(document.querySelectorAll('*'),function(e){if(e.style)e.style.setProperty('pointer-events','auto','important')});
var hittable=document.createElement('style');hittable.textContent='*::before,*::after{pointer-events:auto!important}';
(document.head||document.documentElement).appendChild(hittable); /* una capa de pseudoelemento no puede esconderse del muestreo */
function pass(note){watch.forEach(function(w){var seen=w.info.seen,c=chain(w.svg);
if(c.why){seen.hidden.push('el gráfico '+c.why+note);seen.n++;return}var R=w.svg.getBoundingClientRect();
if(R.width<20*MM||R.height<8*MM){seen.hidden.push('el gráfico es diminuto en la página'+note);seen.n++;return}
var n=seen.n;seen.n=0;w.els.forEach(function(item){var why=see(item,w,seen);if(why&&seen.hidden.indexOf(why)<0&&seen.hidden.indexOf(why+note)<0)seen.hidden.push(why+note)});
seen.n=Math.max(n,seen.n)})}
pass('');if(toPrint())pass(' (al imprimir)');window.scrollTo(0,0)}
"""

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
var out=[],watch=[];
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
charts.push({box:box(R),type:svg.getAttribute('data-chart')||'',seen:{n:0,hidden:[],cover:0}});var rs=[].slice.call(svg.querySelectorAll('rect'));
watch.push({svg:svg,page:p,info:charts[charts.length-1],text:els,els:[].map.call(svg.querySelectorAll('rect[data-t],circle[data-t],[data-key],polyline,text'),
function(e){return{e:e,under:backdrop(e.getBoundingClientRect())}})});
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
""" + _SEEN + r"""
lookAll(watch);
var pre=document.createElement('pre');pre.id='cer-layout';pre.textContent=JSON.stringify(out);document.body.appendChild(pre)})()</script>"""

# Solo para la vía PDF: el modelo se escribe en las direcciones de unos enlaces (bytes exactos, sin depender de fuentes ni de
# paginado) y sustituye al documento, de modo que el PDF temporal no lleva otra cosa. El dominio reservado `.invalid` no resuelve.
_CARRY = r"""<script>(function(){var pre=document.getElementById('cer-layout');if(!pre)return;
var bytes=new TextEncoder().encode(pre.textContent),a=1,b=0,h=[];
for(var i=0;i<bytes.length;i++){a=(a+bytes[i])%65521;b=(b+a)%65521;h.push((bytes[i]+256).toString(16).slice(1))}
var sum=(b*65536+a)>>>0,hex=h.join(''),S=40000,n=Math.max(1,Math.ceil(hex.length/S));
document.documentElement.removeAttribute('style');document.head.innerHTML='<style>@page{size:A4;margin:10mm}a{display:block;font:6pt sans-serif}</style>';
document.body.removeAttribute('style');document.body.removeAttribute('class');document.body.innerHTML='';
for(var k=0;k<n;k++){var l=document.createElement('a');l.href='https://cer.invalid/m/'+k+'/'+n+'/'+sum+'/'+hex.substr(k*S,S);l.textContent='x';
document.body.appendChild(l)}})()</script>"""

_RESULT = re.compile(r'<pre id="cer-layout">(.*?)</pre>', re.S)
_LINK = re.compile(rb"/URI\s*\(https://cer\.invalid/m/(\d+)/(\d+)/(\d+)/([0-9a-f]*)\)")
TIMEOUT_S = 120
ATTEMPTS = 3      # el lanzador de Edge puede volver sin salida (RA-03): se repite antes de probar la otra vía


def _write_probe(doc: str, path: str, extra: str = "") -> None:
    head, _sep, tail = doc.rpartition("</body>")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + SCRIPT + extra + "</body>" + tail)


def _by_stdout(edge: str, doc: str, tmp: str, timeout: float) -> tuple:
    """(modelo | None, motivo) leyendo la salida de `--dump-dom`."""
    source = os.path.join(tmp, "layout.html")
    _write_probe(doc, source)
    command = [edge, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
               "--disable-component-update", "--user-data-dir=" + os.path.join(tmp, "profile"), "--dump-dom",
               pathlib.Path(source).as_uri()]
    for _attempt in range(ATTEMPTS):
        try:
            done = subprocess.run(command, capture_output=True, timeout=timeout, check=False, env=pdf_build.browser_env())
        except (OSError, subprocess.TimeoutExpired) as exc:
            return None, f"--dump-dom: {type(exc).__name__}"
        found = _RESULT.findall((done.stdout or b"").decode("utf-8", "replace"))
        if found:
            try:
                return json.loads(html.unescape(found[-1])), ""
            except ValueError:
                return None, "--dump-dom: respuesta ilegible"
    return None, (f"--dump-dom no devolvió el modelo en {ATTEMPTS} intentos (código {getattr(done, 'returncode', '?')}, "
                  f"{len(done.stdout or b'')} bytes de salida)")


def from_pdf(data: bytes):
    """Modelo escrito en los enlaces del PDF de la sonda; None si falta algún tramo o la suma de control no coincide."""
    parts = {int(i): (int(n), int(total), piece) for i, n, total, piece in _LINK.findall(data)}
    if not parts:
        return None
    count, total, _piece = next(iter(parts.values()))
    if sorted(parts) != list(range(count)) or any(p[:2] != (count, total) for p in parts.values()):
        return None
    try:
        raw = bytes.fromhex(b"".join(parts[i][2] for i in range(count)).decode("ascii"))
        return json.loads(raw.decode("utf-8")) if zlib.adler32(raw) == total else None
    except ValueError:
        return None


def _by_pdf(edge: str, doc: str, tmp: str, timeout: float) -> tuple:
    """(modelo | None, motivo) imprimiendo a un PDF temporal: no depende de la salida estándar del navegador."""
    source, target = os.path.join(tmp, "carry.html"), os.path.join(tmp, "carry.pdf")
    _write_probe(doc, source, _CARRY)
    try:
        pdf_build.print_to_pdf(edge, source, target, timeout=timeout)
        with open(target, "rb") as fh:
            model = from_pdf(fh.read())
    except Exception as exc:        # cualquier fallo de esta vía es una abstención con motivo, nunca un resultado
        return None, f"impresión PDF: {getattr(exc, 'message', type(exc).__name__)}"
    return (model, "") if model is not None else (None, "impresión PDF: el PDF no trae el modelo completo")


def measure_detail(doc: str, timeout: float = TIMEOUT_S) -> dict:
    """{"model": [...] | None, "via": "dump-dom" | "pdf" | None, "reason": por qué no se usó la vía directa o no se midió}."""
    edge = pdf_build.find_edge()
    if edge is None or "</body>" not in doc:
        return {"model": None, "via": None, "reason": "sin navegador local" if edge is None else "el documento no tiene </body>"}
    tmp = tempfile.mkdtemp(prefix="layout-")
    try:
        model, first = _by_stdout(edge, doc, tmp, timeout)
        if model is not None:
            return {"model": model, "via": "dump-dom", "reason": ""}
        if not os.path.isfile(edge):
            return {"model": None, "via": None, "reason": first}
        model, second = _by_pdf(edge, doc, tmp, timeout)
        if model is not None:
            return {"model": model, "via": "pdf", "reason": first}
        return {"model": None, "via": None, "reason": f"{first}; {second}"}
    finally:        # el navegador puede seguir cerrándose: un perfil temporal ocupado no detiene la medición
        shutil.rmtree(tmp, ignore_errors=True)


def measure(doc: str, timeout: float = TIMEOUT_S):
    """[modelo de cada página] o None si no hay navegador local o no se pudo medir por ninguna vía."""
    return measure_detail(doc, timeout)["model"]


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
