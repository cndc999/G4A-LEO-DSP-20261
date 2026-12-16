"""Generate an offline, self-contained HTML animation from the real L0 case data.

Only the presentation reads truth to display reference Doppler and receiver point;
the algorithm never reads it. No external JavaScript/CSS/CDN required.
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np


def build_demo(case_dir: Path, html_path: Path) -> Path:
    case_dir = Path(case_dir)
    html_path = Path(html_path)
    eph = np.loadtxt(case_dir/'input'/'ephemeris.csv', delimiter=',', skiprows=1)
    truth = np.loadtxt(case_dir/'truth'/'truth_doppler.csv', delimiter=',', skiprows=1)
    est_file = case_dir/'output'/'doppler_estimates.csv'
    estimates = np.loadtxt(est_file, delimiter=',', skiprows=1) if est_file.exists() else np.empty((0,5))
    gt = json.loads((case_dir/'truth'/'ground_truth.json').read_text(encoding='utf-8'))
    meta = json.loads((case_dir/'input'/'meta.json').read_text(encoding='utf-8'))
    result_file = case_dir/'output'/'result.json'
    metrics_file = case_dir/'output'/'metrics.json'
    result = json.loads(result_file.read_text(encoding='utf-8')) if result_file.exists() else {}
    metrics = json.loads(metrics_file.read_text(encoding='utf-8')) if metrics_file.exists() else {}
    # Round only for drawing. Source CSVs remain full precision.
    eph = eph[(eph[:,0] >= -0.01) & (eph[:,0] <= (meta['num_samples']-1)/meta['fs_hz']+1.0)]
    data = {
        'eph': np.round(eph[:, :4], 2).tolist(),
        'truth': np.round(truth[::10, [0, 1]], 4).tolist(),
        'estimate': np.round(estimates[:, :2], 4).tolist(),
        'receiver_ecef': np.round(gt['rx_ecef_m'], 2).tolist(),
        'receiver_latlon': [gt['rx_lat_deg'], gt['rx_lon_deg']],
        'result_latlon': [result.get('lat_deg'), result.get('lon_deg')],
        'meta': {k: meta[k] for k in ('fc_hz', 'fs_hz', 'el_mask_deg', 'case_id')},
        'duration_s': (meta['num_samples'] - 1)/meta['fs_hz'],
        'metrics': metrics,
        'orbit_h_m': gt['orbit']['a_m'] - 6378137.0,
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = _TEMPLATE.replace('/*__INLINE_DATA__*/null', payload)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(html, encoding='utf-8')
    return html_path


_TEMPLATE = r'''<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LEO Satellite Positioning | Project 5 - L0 Simulation</title>
<style>
:root{color-scheme:dark;--bg:#070d1e;--card:#0c1731;--edge:#26375d;--ink:#eef5ff;--muted:#9fb1cf;--cyan:#55e9ec;--gold:#ffc969;--green:#82ecaa}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 10% -10%,#19345c 0,#070d1e 48%);font-family:Inter,'Segoe UI',Arial,sans-serif;color:var(--ink)}
.wrap{width:min(1500px,96%);margin:0 auto;padding:24px 0 34px}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:18px;flex-wrap:wrap;margin-bottom:18px}h1{font-size:clamp(1.4rem,2.7vw,2.25rem);line-height:1.12;margin:8px 0 12px;letter-spacing:-.04em}h2{font-size:1.06rem;margin:0 0 12px}
.eyebrow{color:var(--cyan);font-weight:800;letter-spacing:.13em;font-size:11px;text-transform:uppercase}.sub{font-size:14px;color:var(--muted);max-width:810px;line-height:1.55;margin:0}
.badge{border:1px solid #276b72;background:#0b303d;color:#a2fff3;border-radius:24px;padding:9px 15px;font-size:12px;font-weight:700;white-space:nowrap}
.grid{display:grid;grid-template-columns:minmax(0,1.38fr) minmax(330px,.62fr);gap:15px}.panel{border:1px solid var(--edge);background:linear-gradient(160deg,#0e1934,#091125);border-radius:16px;padding:18px;box-shadow:0 15px 35px #0003;min-width:0}
.orbitpanel{position:relative;overflow:hidden}.sceneWrap{height:clamp(340px,41vw,560px);min-height:340px;position:relative}.sceneWrap canvas{width:100%;height:100%;display:block;cursor:grab}.sceneWrap canvas:active{cursor:grabbing}
.sceneTag{position:absolute;left:12px;bottom:13px;font-size:12px;background:#0b152bcc;border:1px solid #344969;padding:9px 11px;border-radius:10px;line-height:1.6;color:#c9d8f2;pointer-events:none}.sceneTag strong{color:var(--cyan)}
.metrics{display:grid;grid-template-columns:1fr 1fr;gap:10px}.metric{background:#101e3b;border:1px solid #25385d;border-radius:11px;padding:13px 12px;min-height:80px}.metric b{display:block;font-size:clamp(17px,2.2vw,25px);color:#fff;margin-top:8px;letter-spacing:-.03em}.metric span{font-size:11px;color:var(--muted)}.metric .accent{color:var(--cyan)}.metric .warm{color:var(--gold)}
.sectionlabel{font-size:11px;font-weight:700;text-transform:uppercase;color:var(--gold);letter-spacing:.13em;margin:19px 0 10px}.chain{display:grid;grid-template-columns:repeat(3,1fr);gap:7px}.chain div{background:#101f3d;border:1px solid #2b4168;border-radius:11px;text-align:center;padding:10px 6px;font-size:12px}.chain small{display:block;color:var(--muted);font-size:10px;margin-top:6px}
.controls{margin-top:15px;display:flex;align-items:center;gap:12px;flex-wrap:wrap}.btn{border:1px solid #4e7490;background:#16364d;color:white;border-radius:10px;padding:10px 16px;font-weight:800;cursor:pointer}.btn:hover{background:#205172}.small{padding:8px 11px}input[type=range]{flex:1;min-width:155px;accent-color:#4ce4e6;cursor:pointer}.clock{color:var(--cyan);font-variant-numeric:tabular-nums;font-size:15px;font-weight:800;min-width:92px}.controlLabel{font-size:12px;color:var(--muted)}select{background:#112244;color:#e9f3ff;border:1px solid #3a5577;border-radius:9px;padding:9px}
.full{grid-column:1/-1}.chartWrap{height:265px;position:relative}.chartWrap canvas{width:100%;height:100%;display:block}.legend{display:flex;gap:20px;flex-wrap:wrap;color:#c2d0e8;font-size:12px;margin:10px 0 0}.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}.note{font-size:12px;color:var(--muted);line-height:1.55;margin-top:13px}.notice{font-size:12px;border-left:3px solid var(--gold);padding:10px 13px;background:#171c2d;color:#d1d8e8;line-height:1.5;border-radius:3px 10px 10px 3px;margin-top:15px}
footer{margin:17px 1px 0;color:#788eae;font-size:11px;line-height:1.5}
@media(max-width:900px){.grid{grid-template-columns:1fr}.full{grid-column:auto}.sceneWrap{height:380px}}@media(max-width:520px){.wrap{width:97%;padding:12px 0}.panel{padding:12px}.metrics{gap:6px}.metric{padding:10px 8px}.chain{grid-template-columns:1fr 1fr 1fr}.chartWrap{height:215px}}
</style></head>
<body><main class="wrap">
<header><div><div class="eyebrow">DIGITAL SIGNAL PROCESSING · PROJECT 5 · PHASE 1</div><h1>ĐỊNH VỊ BẰNG VỆ TINH LEO</h1><p class="sub">Mô phỏng quỹ đạo tròn do Python tự sinh, tín hiệu Doppler thay đổi theo thời gian, ước lượng tần số từ mẫu I/Q và định vị máy thu trên mặt đất.</p></div><div class="badge">L0 • SYNTHETIC BASELINE • OFFLINE HTML</div></header>
<div class="grid">
<section class="panel orbitpanel"><h2>01 · Chuyển động vệ tinh theo ECEF</h2><div class="sceneWrap"><canvas id="globe"></canvas><div class="sceneTag"><strong>CHÚ GIẢI</strong><br>🟢 Máy thu mặt đất (cố định)<br><span style="color:#55e9ec">●</span> Vệ tinh LEO (di chuyển)<br><span style="color:#ffc969">—</span> Đường ngắm vệ tinh → máy thu<br><small>Quỹ đạo dùng dữ liệu <code>ephemeris.csv</code> của Python.<br>Độ cao vẽ phóng đại 3× cho dễ quan sát. Kéo để xoay.</small></div></div></section>
<section class="panel"><h2>02 · Thông số thời gian thực</h2><div class="metrics">
<div class="metric"><span>Thời gian kể từ mẫu đầu</span><b id="tVal" class="accent">0 s</b></div>
<div class="metric"><span>Khoảng cách vệ tinh–máy thu</span><b id="rangeVal">– km</b></div>
<div class="metric"><span>Độ cao góc (elevation)</span><b id="elVal">–°</b></div>
<div class="metric"><span>Doppler hình học</span><b id="fdVal" class="warm">– Hz</b></div>
<div class="metric"><span>Ước lượng từ I/Q</span><b id="fhatVal" class="accent">– Hz</b></div>
<div class="metric"><span>Sai số định vị L0</span><b id="errVal">– m</b></div>
</div><div class="sectionlabel">Chuỗi xử lý tín hiệu</div><div class="chain"><div>QUỸ ĐẠO<small>r(t), v(t)</small></div><div>I/Q + FFT<small>f̂(t)</small></div><div>ĐỊNH VỊ<small>lat, lon</small></div></div>
<div class="notice"><strong>Chú ý khi bảo vệ:</strong> Dữ liệu tọa độ thật chỉ dùng để mô phỏng và chấm điểm. Thuật toán ước lượng vị trí chỉ đọc <code>input/</code>, không đọc <code>truth/</code>.</div>
</section>
<section class="panel full"><h2>03 · Đường cong Doppler trong một lần vệ tinh bay qua</h2><div class="chartWrap"><canvas id="dopplerChart"></canvas></div><div class="legend"><span><i class="dot" style="background:#55e9ec"></i>Doppler lý thuyết (chỉ để minh họa/chấm điểm)</span><span><i class="dot" style="background:#ffc969"></i>Doppler ước lượng từ I/Q (FFT + de-chirp)</span><span><i class="dot" style="background:#81edaa"></i>Mốc thời gian hiện tại</span></div>
<div class="controls"><button id="play" class="btn">⏸ Tạm dừng</button><button id="reset" class="btn small">↺ Về đầu</button><span class="controlLabel">Tốc độ</span><select id="speed"><option value="1">1×</option><option value="5">5×</option><option value="20" selected>20×</option><option value="60">60×</option><option value="120">120×</option></select><input id="seek" type="range" min="0" max="1000" step="1" value="0" aria-label="Tua thời gian"><output class="clock" id="counter">00:00 / 00:00</output></div>
<div class="note">Mô phỏng này là hình ảnh tương tác, <strong>không phải vệ tinh thật hay dữ liệu GNSS thực tế</strong>. Một pass, một vệ tinh, máy thu tĩnh, quỹ đạo tròn 550 km, nghiêng 53°, tần số mang 137,5 MHz. Máy thu có độ cao và vùng prior đã biết để giới hạn nghiệm định vị.</div>
</section></div><footer>Team 04 · Project 5 LEO · Python reference baseline v0.1-draft · Không cần Internet. Nguồn dữ liệu: generator Python và file output/truth của case L0. Kết quả chỉ chứng minh một kịch bản mô phỏng, chưa phải kiểm chứng hiệu năng thực tế.</footer>
</main>
<script>
'use strict';
const DATA = /*__INLINE_DATA__*/null;
const R=6378137, C=299792458, EPS=1e-8;
const eph=DATA.eph, truth=DATA.truth, est=DATA.estimate;
const rec=DATA.receiver_ecef.map(v=>v/R), duration=DATA.duration_s;
let simT=0, playing=true, speed=20, cameraLat=23*Math.PI/180, cameraLon=106*Math.PI/180, dragging=false, lastDrag=null;
function vdot(a,b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]}
function vsub(a,b){return [a[0]-b[0],a[1]-b[1],a[2]-b[2]]}
function norm(a){return Math.sqrt(vdot(a,a))}
function unit(a){const n=norm(a)||1;return a.map(x=>x/n)}
function lerp(a,b,k){return a+(b-a)*k}
function interp(rows,t){let lo=0,hi=rows.length-1; if(t<=rows[0][0])return rows[0].slice(1);if(t>=rows[hi][0])return rows[hi].slice(1);while(hi-lo>1){let m=(lo+hi)>>1;if(rows[m][0]<=t)lo=m;else hi=m;}const q=(t-rows[lo][0])/(rows[hi][0]-rows[lo][0]);return rows[lo].slice(1).map((v,i)=>lerp(v,rows[hi][i+1],q))}
function satState(t){return interp(eph,t).map(v=>v/R)}
function geoLatLon(r){return [Math.atan2(r[2],Math.hypot(r[0],r[1]))*180/Math.PI,Math.atan2(r[1],r[0])*180/Math.PI]}
function camera(){const eye=[Math.cos(cameraLat)*Math.cos(cameraLon),Math.cos(cameraLat)*Math.sin(cameraLon),Math.sin(cameraLat)],right=[-Math.sin(cameraLon),Math.cos(cameraLon),0],up=[-Math.sin(cameraLat)*Math.cos(cameraLon),-Math.sin(cameraLat)*Math.sin(cameraLon),Math.cos(cameraLat)];return {eye,right,up}}
const canvas=document.getElementById('globe'), ctx=canvas.getContext('2d');const chart=document.getElementById('dopplerChart'), g=chart.getContext('2d');
function resize(canvas){let r=canvas.getBoundingClientRect(),dpr=Math.min(window.devicePixelRatio||1,2),w=Math.round(r.width*dpr),h=Math.round(r.height*dpr);if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}return {w,h,dpr}}
function project(r,c,w,h,sc){const x=vdot(r,c.right),y=vdot(r,c.up),z=vdot(r,c.eye);return {x:w*0.5+x*sc,y:h*0.51-y*sc,z}}
function circle(ctx,p,r,fill,stroke){ctx.beginPath();ctx.arc(p.x,p.y,r,0,2*Math.PI);if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.strokeStyle=stroke;ctx.stroke()}}
function drawGlobe(){const {w,h,dpr}=resize(canvas),cx=w*.5,cy=h*.51,sc=Math.min(w*.36,h*.38),cam=camera();ctx.clearRect(0,0,w,h);
const stars=160;for(let k=0;k<stars;k++){const sx=((k*73.79)%1031)/1031*w,sy=((k*139.37)%701)/701*h;ctx.fillStyle=k%5===0?'#8ca7c5aa':'#5d718577';ctx.fillRect(sx,sy,k%9===0?1.8*dpr:1*dpr,k%9===0?1.8*dpr:1*dpr)}
// Far-side orbit path (muted) and a circular globe with dynamic shading.
function orbitPath(front){ctx.beginPath();let active=false;for(const e of eph){let r=e.slice(1).map(v=>v/R),dir=unit(r),radius=1+(norm(r)-1)*3;let p=project(dir.map(v=>v*radius),cam,w,h,sc);let isFront=p.z>0.04;if(isFront===front){if(!active)ctx.moveTo(p.x,p.y);else ctx.lineTo(p.x,p.y);active=true}else active=false}ctx.strokeStyle=front?'#53ddf9ab':'#5075a155';ctx.lineWidth=(front?2.0:1.1)*dpr;ctx.setLineDash(front?[]:[5*dpr,5*dpr]);ctx.stroke();ctx.setLineDash([])}
orbitPath(false);
const grad=ctx.createRadialGradient(cx-sc*.4,cy-sc*.47,sc*.13,cx,cy,sc*1.1);grad.addColorStop(0,'#245e9b');grad.addColorStop(.43,'#13395f');grad.addColorStop(.82,'#071e3c');grad.addColorStop(1,'#0b1732');circle(ctx,{x:cx,y:cy},sc,grad,'#4aa6bd78');
// Latitude and longitude grid, clipped to near hemisphere.
function drawLine(points){let active=false;ctx.beginPath();for(const xyz of points){let p=project(xyz,cam,w,h,sc);if(p.z>=0){if(!active)ctx.moveTo(p.x,p.y);else ctx.lineTo(p.x,p.y);active=true}else active=false}ctx.stroke()}
ctx.lineWidth=.8*dpr;ctx.strokeStyle='#4f9ec146';for(let la=-75;la<=75;la+=15){let pts=[];for(let lo=-180;lo<=180;lo+=3){let lat=la*Math.PI/180,lon=lo*Math.PI/180;pts.push([Math.cos(lat)*Math.cos(lon),Math.cos(lat)*Math.sin(lon),Math.sin(lat)])}drawLine(pts)}for(let lo=-180;lo<180;lo+=20){let pts=[];for(let la=-90;la<=90;la+=3){let lat=la*Math.PI/180,lon=lo*Math.PI/180;pts.push([Math.cos(lat)*Math.cos(lon),Math.cos(lat)*Math.sin(lon),Math.sin(lat)])}drawLine(pts)}
// Geodetic receiver dot; orbit is displayed with 3x exaggerated altitude.
let recv=project(unit(rec),cam,w,h,sc),sat=satState(simT),satScaled=unit(sat).map(v=>v*(1+(norm(sat)-1)*3)),sp=project(satScaled,cam,w,h,sc);
orbitPath(true);
if(sp.z>-.05){ctx.setLineDash([8*dpr,5*dpr]);ctx.strokeStyle='#ffcf6899';ctx.lineWidth=1.7*dpr;ctx.beginPath();ctx.moveTo(recv.x,recv.y);ctx.lineTo(sp.x,sp.y);ctx.stroke();ctx.setLineDash([])}
if(recv.z>0){circle(ctx,recv,7*dpr,'#82ecaa','#dafee4');circle(ctx,recv,14*dpr,null,'#7de5a677');ctx.fillStyle='#ddffeb';ctx.font=`${13*dpr}px Segoe UI,Arial`;ctx.fillText('Máy thu',recv.x+12*dpr,recv.y-11*dpr)}
if(sp.z>-.15){ctx.shadowColor='#56e9ed';ctx.shadowBlur=23*dpr;circle(ctx,sp,9*dpr,'#55e9ec','#e7ffff');ctx.shadowBlur=0;ctx.fillStyle='#e9ffff';ctx.font=`${13*dpr}px Segoe UI,Arial`;ctx.fillText('LEO',sp.x+13*dpr,sp.y-10*dpr)}
ctx.font=`${12*dpr}px Segoe UI,Arial`;ctx.fillStyle='#9aabc6';ctx.fillText('ECEF Earth-fixed reference frame',12*dpr,24*dpr);
}
function drawChart(){const {w,h,dpr}=resize(chart),pL=75*dpr,pR=23*dpr,pT=18*dpr,pB=45*dpr;g.clearRect(0,0,w,h);const all=truth.map(e=>e[1]).concat(est.map(e=>e[1]));const fmin=Math.floor(Math.min(...all)/500)*500-150,fmax=Math.ceil(Math.max(...all)/500)*500+150;const X=t=>pL+(t/duration)*(w-pL-pR),Y=f=>h-pB-(f-fmin)/(fmax-fmin)*(h-pB-pT);
g.font=`${11*dpr}px Segoe UI,Arial`;g.strokeStyle='#2b4160';g.fillStyle='#a9b9d5';g.lineWidth=1*dpr;
for(let i=0;i<=6;i++){let tt=i/6*duration,x=X(tt);g.beginPath();g.moveTo(x,pT);g.lineTo(x,h-pB);g.stroke();g.fillText(Math.round(tt)+'s',x-12*dpr,h-20*dpr)}for(let i=0;i<=4;i++){let f=fmin+(fmax-fmin)*i/4,y=Y(f);g.beginPath();g.moveTo(pL,y);g.lineTo(w-pR,y);g.stroke();g.fillText(Math.round(f)+' Hz',6*dpr,y+4*dpr)}g.setLineDash([5*dpr,5*dpr]);g.strokeStyle='#c2cde755';g.beginPath();g.moveTo(pL,Y(0));g.lineTo(w-pR,Y(0));g.stroke();g.setLineDash([]);
g.beginPath();truth.forEach((e,i)=>{let x=X(e[0]),y=Y(e[1]);if(i)g.lineTo(x,y);else g.moveTo(x,y)});g.strokeStyle='#55e9ec';g.lineWidth=2.5*dpr;g.stroke();
g.fillStyle='#ffc969';for(let i=0;i<est.length;i+=3){let e=est[i];g.fillRect(X(e[0])-1*dpr,Y(e[1])-1*dpr,2.2*dpr,2.2*dpr)}
let x=X(simT);g.strokeStyle='#83edab';g.lineWidth=2*dpr;g.beginPath();g.moveTo(x,pT);g.lineTo(x,h-pB);g.stroke();g.fillStyle='#83edab';circle(g,{x,y:Y(interp(truth,simT)[0])},5*dpr,'#83edab','#fff')}
function readout(){const sat=satState(simT),rx=rec;const los=vsub(sat,rx),range=norm(los)*R,up=unit(rx),el=Math.asin(Math.max(-1,Math.min(1,vdot(unit(los),up))))*180/Math.PI;
const fmt=(x,d=1)=>x.toLocaleString('vi-VN',{minimumFractionDigits:d,maximumFractionDigits:d});
document.getElementById('tVal').textContent=fmt(simT,1)+' s';document.getElementById('rangeVal').textContent=fmt(range/1000,1)+' km';document.getElementById('elVal').textContent=fmt(el,1)+'°';
let fd=interp(truth,simT)[0],fhat=interp(est,simT)[0];document.getElementById('fdVal').textContent=(fd>0?'+':'')+fmt(fd,1)+' Hz';document.getElementById('fhatVal').textContent=(fhat>0?'+':'')+fmt(fhat,1)+' Hz';
let pe=DATA.metrics.position_error_horizontal_m;document.getElementById('errVal').textContent=pe===undefined?'Chưa có':fmt(pe,2)+' m';
document.getElementById('counter').textContent=Math.floor(simT/60).toString().padStart(2,'0')+':'+Math.floor(simT%60).toString().padStart(2,'0')+' / '+Math.floor(duration/60).toString().padStart(2,'0')+':'+Math.floor(duration%60).toString().padStart(2,'0');document.getElementById('seek').value=Math.round(simT/duration*1000);
}
function draw(){drawGlobe();drawChart();readout()}
document.getElementById('play').onclick=()=>{playing=!playing;document.getElementById('play').textContent=playing?'⏸ Tạm dừng':'▶ Tiếp tục'};
document.getElementById('reset').onclick=()=>{simT=0;draw()};document.getElementById('speed').onchange=e=>{speed=Number(e.target.value)};
document.getElementById('seek').oninput=e=>{simT=duration*Number(e.target.value)/1000;draw()};
canvas.addEventListener('pointerdown',e=>{dragging=true;lastDrag=[e.clientX,e.clientY];canvas.setPointerCapture(e.pointerId)});canvas.addEventListener('pointerup',()=>{dragging=false});canvas.addEventListener('pointermove',e=>{if(!dragging)return;cameraLon-=(e.clientX-lastDrag[0])*.007;cameraLat=Math.max(-1.48,Math.min(1.48,cameraLat+(e.clientY-lastDrag[1])*.007));lastDrag=[e.clientX,e.clientY];drawGlobe()});
let prev=performance.now();function tick(now){const dt=Math.min((now-prev)/1000,.1);prev=now;if(playing){simT+=dt*speed;if(simT>=duration){simT=duration;playing=false;document.getElementById('play').textContent='▶ Phát lại'}draw()}requestAnimationFrame(tick)}
window.addEventListener('resize',draw);draw();requestAnimationFrame(tick);
</script></body></html>'''
