"use strict";

const $ = id => document.getElementById(id);
const set = (id, value) => { $(id).textContent = value; };
const pressed = (node, active) => node.setAttribute("aria-pressed", String(active));
const fmt = n => n.toLocaleString("en-US");
const count = (n, word) => fmt(n) + " " + word + (n === 1 ? "" : "s");
const link = (a, b) => Math.min(a,b) + "/" + Math.max(a,b);
const sheet = $("sheet");
const ctx = sheet.getContext("2d");
let data, side, group, raster, selected, focusPixel, chosen;
let back = false, showIds = false, clockwise = 0, zoom = 1, dx = 0, dy = 0;
let inverse, drag, pinnedPixel;

async function unpack(scan) {
  const bytes = Uint8Array.from(atob(scan.bytes), c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
  scan.raw = new Uint8Array(await new Response(stream).arrayBuffer());
  if (scan.raw.length !== side * side * 3) throw Error("Invalid scan size");
  delete scan.bytes;
}

// Pixel centers rotate on the integer lattice. Remember the original record
// and byte offset for each visible point, independent of the camera transform.
function visit(scan, emit) {
  for (let i = 0; i < scan.raw.length; i += 3) {
    if (!scan.raw[i]) continue;
    let x = (i / 3) % side, y = Math.floor(i / 3 / side);
    for (let k = 0; k < scan.r; k++) [x, y] = [y, side - 1 - x];
    emit(scan.x + x, scan.y + y, i);
  }
}

function thumbnail(g, thumb) {
  let left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity;
  for (const s of g.scans) {
    let area = 0, cx = 0, cy = 0;
    visit(s, (x, y) => {
      left = Math.min(left, x); top = Math.min(top, y);
      right = Math.max(right, x); bottom = Math.max(bottom, y);
      cx += x; cy += y; area++;
    });
    s.cx = cx / area; s.cy = cy / area;
  }
  const w = right + 1 - left, h = bottom + 1 - top;
  g.bounds = {left, top, w, h};
  const t = document.createElement("canvas");
  t.width = w; t.height = h;
  const context = t.getContext("2d");
  const pixels = context.createImageData(w, h);
  for (const s of g.scans) visit(s, (x, y, i) => {
    const j = ((y - top) * w + x - left) * 4;
    pixels.data.fill(s.raw[i+1], j, j+3);
    pixels.data[j+3] = 255;
  });
  context.putImageData(pixels, 0, 0);
  thumb.width = 90; thumb.height = 102;
  const scale = Math.min(75/w, 87/h);
  thumb.getContext("2d").drawImage(t, (90-w*scale)/2, (102-h*scale)/2, w*scale, h*scale);
}

function build(g) {
  const {w,h,left,top} = g.bounds;
  const owner = new Int32Array(w*h).fill(-1), offset = new Uint32Array(w*h);
  const scans = new Map(), edges = new Map(), outlines = new Map();
  const gap = new Path2D(), contact = new Path2D();
  for (const [a,b] of g.joins) edges.set(link(a,b), new Path2D());
  for (const s of g.scans) {
    scans.set(s.id,s);
    outlines.set(s.id,new Path2D());
    let best = Infinity;
    visit(s, (x,y,i) => {
      const j = (y-top)*w + x-left;
      if (owner[j] !== -1) throw Error("Pixel collision");
      owner[j] = s.id; offset[j] = i;
      const distance = (x-s.cx)**2 + (y-s.cy)**2;
      if (distance < best) { best = distance; s.center = j; }
    });
  }
  function segment(a,b,x,y,u,v) {
    if (a === b) return;
    function add(p) { p.moveTo(x,y); p.lineTo(u,v); }
    if (a >= 0) add(outlines.get(a));
    if (b >= 0) add(outlines.get(b));
    if (a < 0 || b < 0) add(gap);
    else add(edges.get(link(a,b)) || contact);
  }
  for (let y=0, j=0; y<h; y++) for (let x=0; x<w; x++, j++) {
    const id = owner[j];
    segment(id, x ? owner[j-1] : -1, x,y,x,y+1);
    segment(id, y ? owner[j-w] : -1, x,y,x+1,y);
    if (x===w-1) segment(id,-1,x+1,y,x+1,y+1);
    if (y===h-1) segment(id,-1,x,y+1,x+1,y+1);
  }
  return {owner,offset,scans,edges,outlines,gap,contact};
}

function paintSource() {
  const {w,h} = group.bounds;
  const {owner,offset,scans} = raster;
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  const context = c.getContext("2d");
  const pixels = context.createImageData(w,h);
  for (let j=0; j<owner.length; j++) {
    if (owner[j]<0) continue;
    const gray = scans.get(owner[j]).raw[offset[j]+(back ? 2 : 1)];
    pixels.data.fill(gray, j*4, j*4+3);
    pixels.data[j*4+3] = 255;
  }
  context.putImageData(pixels,0,0);
  raster.image = c;
}

function paint() {
  if (!raster) return;
  const {w,h} = group.bounds;
  const width = sheet.clientWidth, height = sheet.clientHeight;
  const d = window.devicePixelRatio;
  sheet.width = Math.round(width*d); sheet.height = Math.round(height*d);
  ctx.translate(width/2+dx, height/2+dy);
  ctx.rotate(clockwise*Math.PI/2);
  ctx.scale(back ? -zoom : zoom, zoom);
  ctx.translate(-w/2,-h/2);
  const matrix = ctx.getTransform();
  inverse = matrix.inverse();
  ctx.setTransform(new DOMMatrix().scale(d).multiply(matrix));
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(raster.image,0,0);
  function stroke(path, color, thickness) {
    ctx.strokeStyle = color; ctx.lineWidth = thickness/zoom;
    ctx.lineCap = "square"; ctx.stroke(path);
  }
  stroke(raster.gap,"#47534f80",0.8);
  const active = chosen ? chosen.slice(0,2) : [selected.id];
  for (const id of active) {
    stroke(raster.outlines.get(id),"#00483e",4.4);
    stroke(raster.outlines.get(id),"#20e3c0",3.5);
  }
  // Keep contact type visible even through a selected outline.
  for (const path of raster.edges.values()) stroke(path,"#bd6114",1.15);
  stroke(raster.contact,"#3152a3",1.2);
  if (chosen) stroke(raster.edges.get(link(...active)),"#873a08",2);
  if (pinnedPixel && !chosen) {
    const ring = new Path2D();
    ring.arc(focusPixel%w+.5,Math.floor(focusPixel/w)+.5,Math.max(1,6/zoom),0,2*Math.PI);
    stroke(ring,"white",3); stroke(ring,"#005e4f",1.5);
  }
  if (showIds || chosen) {
    ctx.setTransform(d,0,0,d,0,0);
    ctx.font = "bold 11px monospace"; ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (const s of group.scans) {
      if (!showIds && !active.includes(s.id)) continue;
      const p = matrix.transformPoint({x:s.center%w+.5, y:Math.floor(s.center/w)+.5});
      const size = ctx.measureText(s.id).width + 9;
      ctx.fillStyle = active.includes(s.id) ? "#005e4f" : "#172c2be0";
      ctx.fillRect(p.x-size/2,p.y-8,size,16);
      ctx.fillStyle = "white"; ctx.fillText(s.id,p.x,p.y);
    }
  }
  set("zoom", Math.round(zoom*100) + "%");
}

function fit() {
  if (!group) return;
  let {w,h} = group.bounds;
  if (clockwise%2) [w,h] = [h,w];
  zoom = Math.min(Math.max(sheet.clientWidth-64,30)/w, Math.max(sheet.clientHeight-116,30)/h, 64);
  dx = 0; dy = -24;
  paint();
}

function magnify(factor, x = sheet.clientWidth/2, y = sheet.clientHeight/2) {
  const scale = Math.max(0.01, Math.min(128, zoom*factor)) / zoom;
  dx = (dx + sheet.clientWidth/2-x)*scale + x-sheet.clientWidth/2;
  dy = (dy + sheet.clientHeight/2-y)*scale + y-sheet.clientHeight/2;
  zoom *= scale;
  paint();
}

function sample(j) {
  const {left,top,w} = group.bounds;
  const id = raster.owner[j], scan = raster.scans.get(id);
  const i = raster.offset[j];
  return {
    scan, x:(i/3)%side, y:Math.floor(i/3/side),
    ax:left+j%w, ay:top+Math.floor(j/w), gray:scan.raw[i+(back?2:1)]
  };
}

function updateDetails() {
  const p = sample(focusPixel);
  set("pieceId","Fragment " + selected.id);
  set("side",back ? "Back" : "Front");
  set("sourceXY", p.x + ", " + p.y);
  set("placedXY", p.ax + ", " + p.ay);
  set("intensity", String(p.gray));
  set("origin", selected.x + ", " + selected.y);
  set("angle", selected.r*90 + "°" + (selected.r ? " CCW" : ""));
  set("sha",selected.sha);
  const raw = $("raw");
  raw.width = raw.height = side;
  const c = raw.getContext("2d");
  const image = c.createImageData(side,side);
  for (let i=0,j=0; i<selected.raw.length; i+=3,j+=4) {
    if (!selected.raw[i]) continue;
    image.data.fill(selected.raw[i+(back?2:1)],j,j+3);
    image.data[j+3] = 255;
  }
  c.putImageData(image,0,0);
  c.strokeStyle = "#008c78"; c.lineWidth = Math.max(.6,side/90);
  c.beginPath(); c.arc(p.x+.5,p.y+.5, Math.max(1.6,side/25),0,2*Math.PI); c.stroke();
}

function tabs(edges) {
  $("piece").hidden = edges;
  $("edges").hidden = !edges;
  pressed($("tabPiece"),!edges); pressed($("tabEdges"),edges);
  if (!edges) {
    chosen = null;
    $("pair").hidden = true;
    for (const row of $("edgeList").children) pressed(row,false);
  }
  paint();
}

function inspect(j, pinned = false) {
  pinnedPixel = pinned;
  focusPixel = j;
  selected = raster.scans.get(raster.owner[j]);
  updateDetails(); tabs(false);
  $("piece").scrollTop = 0;
}

function showJoins() {
  const list = $("edgeList");
  list.replaceChildren();
  $("edges").scrollTop = 0;
  set("edgeCount",fmt(group.joins.length));
  if (!group.joins.length) set("edgeList","No joins in this assembly.");
  for (const edge of group.joins) {
    const [a,b,score] = edge;
    const row = document.createElement("button"), value = document.createElement("span");
    row.textContent = a + " ↔ " + b;
    value.textContent = (score/1000000).toFixed(6);
    row.append(value);
    row.onclick = () => {
      chosen = edge;
      $("pair").hidden = false;
      for (const [id, endpoint] of [["endA",a],["endB",b]]) {
        set(id,String(endpoint));
        $(id).onclick = () => inspect(raster.scans.get(endpoint).center);
      }
      for (const other of list.children) pressed(other,other===row);
      paint();
    };
    list.append(row);
  }
}

function library(visible) {
  $("library").classList.toggle("open",visible);
  $("scrim").hidden = !visible;
}

function openGroup(g, scan=g.scans[0]) {
  group = g;
  raster = build(g);
  clockwise = g.id === (data.start ?? data.groups[0].id) ? data.rotate/90 : 0;
  set("title","Assembly " + g.id);
  set("subtitle",count(g.scans.length,"fragment") + " · " + count(g.joins.length,"join"));
  set("sample","");
  for (const item of data.groups) pressed(item.button,item===g);
  library(false);
  showJoins();
  paintSource();
  inspect(scan.center);
  fit();
}

function pick(x, y) {
  const p = inverse.transformPoint({x,y});
  const {w,h} = group.bounds;
  if (p.x < 0 || p.y < 0 || p.x >= w || p.y >= h) return -1;
  const j = Math.floor(p.y)*w + Math.floor(p.x);
  return raster.owner[j] >= 0 ? j : -1;
}

function actions() {
  $("showLib").onclick = () => library(true);
  $("scrim").onclick = $("hideLib").onclick = () => library(false);
  $("search").oninput = () => {
    const q = $("search").value.trim();
    for (const g of data.groups) {
      g.hit = g.scans.find(s => String(s.id)===q) ||
              g.scans.find(s => String(s.id).includes(q));
      g.button.hidden = !g.hit;
    }
    $("empty").hidden = data.groups.some(g => g.hit);
  };
  $("search").onkeydown = e => {
    if (e.key !== "Enter") return;
    const q = $("search").value.trim();
    for (const g of data.groups) {
      const scan = g.scans.find(s => String(s.id)===q);
      if (scan) openGroup(g,scan);
    }
  };
  $("tabPiece").onclick = () => tabs(false);
  $("tabEdges").onclick = () => { tabs(true); if (group.joins.length) $("edgeList").firstChild.click(); };
  $("front").onclick = $("back").onclick = e => {
    back = e.currentTarget === $("back");
    pressed($("front"),!back); pressed($("back"),back);
    paintSource(); updateDetails(); paint();
  };
  $("ids").onclick = () => { showIds = !showIds; pressed($("ids"),showIds); paint(); };
  $("turn").onclick = () => { clockwise = (clockwise+1)%4; fit(); };
  $("center").onclick = fit;
  $("in").onclick = () => magnify(1.25);
  $("out").onclick = () => magnify(.8);
  sheet.onwheel = e => {
    e.preventDefault();
    magnify(Math.exp(-Math.sign(e.deltaY)*.15),e.offsetX,e.offsetY);
    set("sample","");
  };
  sheet.onpointerdown = e => {
    if (!e.isPrimary) return;
    sheet.setPointerCapture(e.pointerId);
    drag = {x:e.offsetX,y:e.offsetY,dx,dy,moved:false};
  };
  sheet.onpointermove = e => {
    if (!e.isPrimary) return;
    if (drag) {
      const x = e.offsetX-drag.x, y = e.offsetY-drag.y;
      if (drag.moved || Math.hypot(x,y)>3) {
        drag.moved = true; dx = drag.dx+x; dy = drag.dy+y; paint();
      }
      set("sample",""); return;
    }
    const j = pick(e.offsetX,e.offsetY);
    if (j<0) { set("sample",""); return; }
    const p = sample(j);
    set("sample","#" + p.scan.id + " · (" + p.x + ", " + p.y + ") · gray " + p.gray);
  };
  sheet.onpointerup = e => {
    if (!e.isPrimary) return;
    const j = pick(e.offsetX,e.offsetY);
    if (drag && !drag.moved && j>=0) inspect(j,true);
    drag = null;
  };
  sheet.onpointercancel = () => { drag = null; };
  sheet.onpointerleave = () => set("sample","");
  document.addEventListener("keydown", e => {
    if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog").open) return;
    if (e.key==="Escape") { library(false); pinnedPixel = false; paint(); }
    if (e.target.tagName==="INPUT") return;
    const id = {"+":"in","=":"in","-":"out","0":"center","?":"help",
                r:"turn", i:"ids", b:back ? "front" : "back"}[e.key.toLowerCase()];
    if (id) $(id).click();
  });
  new ResizeObserver(fit).observe(sheet);
}

async function start() {
  const payload = $("payload");
  if (!window.crypto.subtle || !window.DecompressionStream)
    throw Error("Use a recent browser to open this file locally or on localhost.");
  const digest = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(payload.textContent));
  const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2,"0")).join("");
  if (hex !== payload.dataset.hash) throw Error("Embedded data checksum mismatch");
  data = JSON.parse(payload.textContent);
  side = data.side;
  const scans = data.groups.flatMap(g => g.scans);
  for (let i=0;i<scans.length;i+=32) await Promise.all(scans.slice(i,i+32).map(unpack));
  for (const g of data.groups) {
    const button = g.button = document.createElement("button");
    const thumb = document.createElement("canvas");
    thumbnail(g,thumb);
    const text = document.createElement("div");
    const title = document.createElement("strong"), details = document.createElement("small");
    title.textContent = "Assembly " + g.id;
    details.textContent = count(g.scans.length,"fragment");
    text.append(title,details);
    button.append(thumb,text);
    button.onclick = () => openGroup(g,g.hit);
    $("groups").append(button);
  }
  const empty = document.createElement("p");
  empty.id = "empty"; empty.hidden = true; empty.textContent = "No matching fragment in this export.";
  $("groups").append(empty);
  const scope = fmt(data.count)+" of "+count(data.total,"fragment")+" in "+
                fmt(data.groups.length)+" of "+fmt(data.assemblies)+" assemblies";
  set("qty",fmt(data.groups.length)); set("scope",scope); set("count",scope);
  set("manifest",data.manifest);
  set("trust","Manifest SHA-256 · " + (data.pinned ? "pinned" : "unpinned"));
  set("status","Local export");
  set("labelText",data.benchmark ? "Surrogate benchmark" : "Unverified origin");
  $("help").onclick = $("integrity").onclick = () => document.querySelector("dialog").showModal();
  $("dismiss").onclick = () => document.querySelector("dialog").close();
  $("loading").hidden = true;
  document.querySelector("main").hidden = false;
  const initial = data.groups.find(g => g.id===data.start) || data.groups[0];
  openGroup(initial);
  initial.button.scrollIntoView({block:"nearest"});
  actions();
}
start().catch(error => {
  set("loading", "Cannot display this export. " + error.message);
  set("status","Export error");
  document.querySelector("main").hidden = true;
  $("loading").hidden = false;
});
