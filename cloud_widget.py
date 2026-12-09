"""
CLOUD WIDGET: the interactive word cloud shown in the app.

    cloud_html(words, shape, accent, horizontal) -> a self-contained HTML page for st.components.v1.html

It is drawn in the reader's browser, so it can respond: hover a word to see its count, click it to read
the passages it comes from. The layout follows the same method as the wordcloud package: the most
frequent word first and largest, then each next word at a random free spot inside the shape, shrinking
a word until it fits, and stopping when the shape is full. Word size and colour come only from the
counts made in analysis.py.

words: [(word, count, per_10k, colour, [(left, word as written, right), ...]), ...] most frequent first
"""
import base64
import json

import settings as S


def _data_url(path, mime):
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def cloud_html(words, shape, accent, horizontal):
    mask = S.ASSETS / "masks" / f"{shape}.png"
    if not mask.exists():
        mask = S.ASSETS / "masks" / f"{S.DEFAULT_SHAPE[0]}.png"
    data = {
        "words": [[w, c, round(p, 1), col, ctx] for w, c, p, col, ctx in words],
        "mask": _data_url(mask, "image/png") if mask.exists() else "",
        "accent": accent, "horizontal": horizontal, "ink": S.INK, "cream": S.CREAM,
        "seed": S.RANDOM_SEED,
    }
    font = _data_url(S.CLOUD_FONT, "font/ttf") if S.CLOUD_FONT.exists() else ""
    return (TEMPLATE.replace("__FONT__", font)
            .replace("__DATA__", json.dumps(data).replace("</", "<\\/")))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>
@font-face{font-family:"Cloud Serif";src:url(__FONT__) format("truetype");font-weight:600;font-display:block}
:root{--ink:#1F1B16;--muted:#5b5249;--cream:#F6E9D6;--card:#FBF4E8;--line:#E3D3B8;--accent:#7A1F2B}
*{box-sizing:border-box;min-width:0}
html,body{margin:0;background:transparent;color:var(--ink);font:15px/1.5 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
.wrap{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:18px;align-items:start}
.stage{position:relative;background:var(--cream);border:1px solid var(--line);border-radius:18px;padding:12px;box-shadow:0 1px 2px rgba(31,27,22,.06),0 8px 24px rgba(31,27,22,.06)}
canvas{display:block;width:100%;height:auto;cursor:default;touch-action:manipulation}
canvas.pointing{cursor:pointer}
.hint{font-size:13px;color:var(--muted);margin:0 0 8px 4px}
.tip{position:absolute;pointer-events:none;background:var(--ink);color:#fff8ee;font-size:13px;line-height:1.3;padding:7px 10px;border-radius:10px;
     white-space:nowrap;opacity:0;transform:translateY(4px);transition:opacity .15s,transform .15s;box-shadow:0 6px 18px rgba(0,0,0,.18)}
.tip.on{opacity:1;transform:none}
.tip b{font-weight:600}
.panel{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:18px;max-height:640px;overflow:auto}
.panel h3{font:600 30px/1.05 "Cloud Serif",Georgia,serif;margin:0 0 4px;letter-spacing:-.01em;color:var(--accent);overflow-wrap:anywhere}
.panel .meta{font-size:13px;color:var(--muted);margin:0 0 14px;font-variant-numeric:tabular-nums}
.panel .empty{color:var(--muted);font-size:14px;margin:4px 0 0}
.panel ol{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.panel li{font:16px/1.45 "Cloud Serif",Georgia,serif;background:#fffaf2;border:1px solid var(--line);border-radius:12px;padding:10px 12px;
          animation:rise .35s cubic-bezier(.22,1,.36,1) both}
.panel li mark{background:none;color:var(--accent);font-weight:600}
.panel .more{font-size:12.5px;color:var(--muted);margin:12px 0 0}
@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@media (max-width:720px){.wrap{grid-template-columns:minmax(0,1fr)}.panel{max-height:none}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
</style></head><body>
<div class="wrap">
  <div>
    <p class="hint">Hover a word for its count. Click it to read where it is used.</p>
    <div class="stage" id="stage">
      <canvas id="cloud" role="img" aria-label="Word cloud of the most frequent words"></canvas>
      <div class="tip" id="tip" role="status"></div>
    </div>
  </div>
  <aside class="panel" id="panel" aria-live="polite">
    <h3>Read a word in context</h3>
    <p class="empty">Click any word in the cloud. Its count, its rate per 10,000 words and a few of the passages it comes from appear here.</p>
  </aside>
</div>
<script>
{
const D=__DATA__;
const words=D.words, S=600, CELL=2, G=S/CELL, M=4, SCALE=2;
const canvas=document.getElementById("cloud"), ctx=canvas.getContext("2d"), tip=document.getElementById("tip"), panel=document.getElementById("panel");
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=n=>n.toLocaleString("en-US");
function rng(seed){return()=>{seed|=0;seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const loadImg=src=>new Promise((ok,no)=>{const i=new Image();i.onload=()=>ok(i);i.onerror=no;i.src=src});

let placed=[], inside=null, outline=null, maskImg=null, crop=[0,S], hover=-1, selected=-1;

function makeOutline(){
  // A smooth outline: the shape drawn at full resolution (smoothed), grown by 1.6px in every direction,
  // minus the shape itself, tinted in the accent colour.
  const R=S*SCALE, small=document.createElement("canvas");small.width=small.height=R;const sx=small.getContext("2d");
  sx.imageSmoothingEnabled=true;sx.imageSmoothingQuality="high";sx.filter="blur(1.5px)";sx.drawImage(maskImg,0,0,R,R);sx.filter="none";
  const px=sx.getImageData(0,0,R,R);   // the full-size mask, blurred, then sharpened back to a soft-edged shape
  for(let i=0;i<R*R;i++){const a=Math.max(0,Math.min(255,(127-px.data[i*4])*3+128));px.data[i*4+3]=a;px.data[i*4]=px.data[i*4+1]=px.data[i*4+2]=0}
  sx.putImageData(px,0,0);
  const big=document.createElement("canvas");big.width=big.height=R;const bx=big.getContext("2d");
  bx.imageSmoothingEnabled=true;bx.imageSmoothingQuality="high";
  const grow=1.6*SCALE;
  for(let a=0;a<16;a++){const t=a/16*Math.PI*2;bx.drawImage(small,Math.cos(t)*grow,Math.sin(t)*grow,R,R)}
  bx.globalCompositeOperation="destination-out";bx.drawImage(small,0,0,R,R);
  bx.globalCompositeOperation="source-in";bx.fillStyle=D.accent;bx.fillRect(0,0,R,R);
  return big;
}

async function layout(){
  if(D.mask){try{const img=await loadImg(D.mask);maskImg=img;const c=document.createElement("canvas");c.width=c.height=S;const x=c.getContext("2d");
    x.drawImage(img,0,0,S,S);const d=x.getImageData(0,0,S,S).data;inside=new Uint8Array(S*S);for(let i=0;i<S*S;i++)inside[i]=d[i*4]<128?1:0}catch(e){inside=null}}
  const rand=rng(D.seed), occ=new Uint8Array(G*G), sat=new Int32Array((G+1)*(G+1));
  for(let gy=0;gy<G;gy++)for(let gx=0;gx<G;gx++) if(inside&&!inside[(gy*CELL+1)*S+gx*CELL+1]) occ[gy*G+gx]=1;
  const rebuild=()=>{for(let y=0;y<G;y++){let row=0;for(let x=0;x<G;x++){row+=occ[y*G+x];sat[(y+1)*(G+1)+x+1]=sat[y*(G+1)+x+1]+row}}};
  const free=(x,y,w,h)=>sat[(y+h)*(G+1)+x+w]-sat[y*(G+1)+x+w]-sat[(y+h)*(G+1)+x]+sat[y*(G+1)+x]===0;
  function spot(w,h){let n=0;for(let y=0;y+h<=G;y++)for(let x=0;x+w<=G;x++)if(free(x,y,w,h))n++;
    if(!n)return null;let k=Math.floor(rand()*n);
    for(let y=0;y+h<=G;y++)for(let x=0;x+w<=G;x++)if(free(x,y,w,h)&&k--===0)return[x,y];}
  const ink=document.createElement("canvas");ink.width=ink.height=S;const ix=ink.getContext("2d",{willReadFrequently:true});
  ix.textBaseline="alphabetic";rebuild();
  let size=S*0.2,last=words.length?words[0][1]:1;
  words.forEach((entry,i)=>{
    if(placed.length<i)return;                                   // an earlier word did not fit: the shape is full
    const [word,f]=entry;size=Math.round((0.5*f/last+0.5)*size);last=f;
    let vert=rand()>=D.horizontal;
    for(let s=size,flipped=false;s>=8;){
      const font=`600 ${s}px "Cloud Serif",Georgia,serif`;ix.font=font;const m=ix.measureText(word);
      const asc=m.actualBoundingBoxAscent,h=asc+m.actualBoundingBoxDescent,w=m.width;
      const bw=Math.ceil(((vert?h:w)+M)/CELL),bh=Math.ceil(((vert?w:h)+M)/CELL);
      const p=bw<G&&bh<G?spot(bw,bh):null;
      if(p){
        const X=p[0]*CELL+M/2,Y=p[1]*CELL+M/2;
        ix.save();ix.font=font;ix.fillStyle="#000";
        if(vert){ix.translate(X+asc,Y+w);ix.rotate(-Math.PI/2);ix.fillText(word,0,0)}else ix.fillText(word,X,Y+asc);ix.restore();
        const px=ix.getImageData(p[0]*CELL,p[1]*CELL,bw*CELL,bh*CELL).data;
        for(let y=0;y<bh;y++)for(let x=0;x<bw;x++){let on=0;for(let dy=0;dy<CELL&&!on;dy++)for(let dx=0;dx<CELL;dx++)if(px[((y*CELL+dy)*bw*CELL+x*CELL+dx)*4+3]>0){on=1;break}if(on)occ[(p[1]+y)*G+p[0]+x]=1}
        rebuild();size=s;
        placed.push({i,word,font,X,Y,asc,w,h,vert,box:vert?[X,Y,h,w]:[X,Y,w,h],colour:entry[3]});
        break;
      }
      if(!flipped){vert=!vert;flipped=true}else{s-=2;flipped=false}
    }
  });
  if(inside)outline=makeOutline();
  if(inside){let y0=S,y1=0;for(let y=0;y<S;y++)for(let x=0;x<S;x++)if(inside[y*S+x]){if(y<y0)y0=y;if(y>y1)y1=y}crop=[Math.max(0,y0-10),Math.min(S,y1+10)]}
  canvas.width=S*SCALE;canvas.height=(crop[1]-crop[0])*SCALE;
}

function draw(progress){
  ctx.setTransform(SCALE,0,0,SCALE,0,-crop[0]*SCALE);
  ctx.fillStyle=D.cream;ctx.fillRect(0,crop[0],S,crop[1]-crop[0]);
  if(outline)ctx.drawImage(outline,0,0,S,S);
  const n=placed.length, focus=hover>=0?hover:selected;
  placed.forEach((p,k)=>{
    const start=k/Math.max(n,1)*0.65, t=Math.min(1,Math.max(0,(progress-start)/0.35));  // most frequent words appear first
    if(t<=0)return;
    const e=1-Math.pow(1-t,3);
    ctx.save();ctx.globalAlpha=e*(focus>=0&&focus!==k?0.28:1);
    ctx.font=p.font;ctx.fillStyle=p.colour;ctx.textBaseline="alphabetic";
    const cx=p.box[0]+p.box[2]/2, cy=p.box[1]+p.box[3]/2, sc=(0.92+0.08*e)*(focus===k?1.06:1);
    ctx.translate(cx,cy);ctx.scale(sc,sc);ctx.translate(-cx,-cy);
    if(p.vert){ctx.translate(p.X+p.asc,p.Y+p.w);ctx.rotate(-Math.PI/2);ctx.fillText(p.word,0,0)}else ctx.fillText(p.word,p.X,p.Y+p.asc);
    ctx.restore();
  });
}

function hit(ev){
  const r=canvas.getBoundingClientRect(), x=(ev.clientX-r.left)/r.width*S, y=(ev.clientY-r.top)/r.height*(crop[1]-crop[0])+crop[0];
  for(let k=placed.length-1;k>=0;k--){const b=placed[k].box;if(x>=b[0]-1&&x<=b[0]+b[2]+1&&y>=b[1]-1&&y<=b[1]+b[3]+1)return k}
  return -1;
}
function showTip(k,ev){
  if(k<0){tip.classList.remove("on");return}
  const w=words[placed[k].i];
  tip.innerHTML=`<b>${esc(w[0])}</b> &nbsp;${fmt(w[1])} times &middot; ${w[2]} per 10,000 words`;
  const st=document.getElementById("stage").getBoundingClientRect();
  let x=ev.clientX-st.left+14, y=ev.clientY-st.top+14;
  x=Math.min(x, st.width-tip.offsetWidth-8);tip.style.left=x+"px";tip.style.top=y+"px";tip.classList.add("on");
}
function showPanel(k){
  const p=placed[k], w=words[p.i];
  const lines=w[4].map(([l,m,r])=>`<li>&hellip;${esc(l)}<mark>${esc(m)}</mark>${esc(r)}&hellip;</li>`).join("");
  panel.innerHTML=`<h3>${esc(w[0])}</h3><p class="meta">Rank ${p.i+1} &middot; ${fmt(w[1])} times &middot; ${w[2]} per 10,000 words</p>`+
    (lines?`<ol>${lines}</ol>`:"")+(w[1]>w[4].length?`<p class="more">The first ${w[4].length} of ${fmt(w[1])}. The In context tab lists more.</p>`:"");
}
canvas.addEventListener("pointermove",ev=>{const k=hit(ev);canvas.classList.toggle("pointing",k>=0);if(k!==hover){hover=k;draw(1)}showTip(k,ev)});
canvas.addEventListener("pointerleave",()=>{hover=-1;tip.classList.remove("on");draw(1)});
canvas.addEventListener("click",ev=>{const k=hit(ev);if(k<0)return;selected=k;showPanel(k);draw(1)});

(async()=>{
  try{await document.fonts.load('600 40px "Cloud Serif"')}catch(e){}
  await layout();
  const still=matchMedia("(prefers-reduced-motion: reduce)").matches;
  if(still){draw(1);return}
  const t0=performance.now(), dur=1100;
  const step=now=>{const t=Math.min(1,(now-t0)/dur);draw(t);if(t<1)requestAnimationFrame(step)};
  requestAnimationFrame(step);
})();
}
</script></body></html>"""
