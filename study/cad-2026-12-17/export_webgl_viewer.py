"""Zero-CDN offline WebGL2 3D interactive CAD explorer exporter for Bagong Daungan.

Tessellates `out/bagong-daungan-2026-12-16.FCStd` plus high-detail F13 & BMP-1 overlays into
base64-encoded float32 vertex/normal + uint32 index buffers inside a self-contained single HTML
file `out/bagong-cad-explorer.html` featuring:
  - Orbit / Pan / Zoom camera + 7 one-click engineering presets
  - Live WebGL2 shader X / Y / Z section clipping sliders
  - Provenance group visibility toggles
  - GPU ID-picking HUD displaying Name, EvidenceStatus, Material, Volume_m3, Mass_t, SourceRef

Note: `import FreeCAD as App` precedes stdlib imports (`Init.py` globals guard).
"""

import FreeCAD as App
import Part
import base64
import json
import numpy as np
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "out"
MM = 1000.0

GROUP_COLORS = {
    "01_Backed_Structure": [0.46, 0.56, 0.68],
    "02_Backed_FEA_Candidates": [0.85, 0.68, 0.25],
    "03_Backed_Seal_And_Shielding": [0.14, 0.74, 0.55],
    "04_Settled_Canon_Envelopes": [0.35, 0.68, 0.42],
    "05_Closed_Engineered_Mechanisms": [0.18, 0.72, 0.56],
    "06_Asteroid_And_External_Arrays": [0.28, 0.45, 0.64],
    "07_Tier10_Fusion_And_Refuge": [0.20, 0.72, 0.88],
}

NAME_COLORS = {
    "F26_Air": [0.12, 0.68, 0.66],
    "Harbour_Hollow": [0.24, 0.50, 0.78],
    "YardBay": [0.20, 0.46, 0.70],
    "Seals": [0.12, 0.78, 0.56],
    "Bellows": [0.92, 0.58, 0.14],
    "HotArray": [0.90, 0.30, 0.15],
    "Cryo": [0.15, 0.72, 0.90],
    "CropDeck": [0.22, 0.72, 0.36],
    "Endcap": [0.74, 0.80, 0.88],
}


def compute_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    norms = np.zeros_like(verts, dtype=np.float32)
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(norms, tris[:, 0], fn)
    np.add.at(norms, tris[:, 1], fn)
    np.add.at(norms, tris[:, 2], fn)
    lens = np.linalg.norm(norms, axis=1, keepdims=True)
    lens = np.maximum(lens, 1e-8)
    return (norms / lens).astype(np.float32)


def find_group_map(doc) -> dict:
    gmap = {}
    for g in doc.Objects:
        if g.TypeId == "App::DocumentObjectGroup":
            for child in g.Group:
                gmap[child.Name] = g.Name
    return gmap


def main() -> int:
    doc = App.openDocument(str(OUT_DIR / "bagong-daungan-2026-12-17.FCStd"))
    gmap = find_group_map(doc)

    parts_meta = []
    for idx, obj in enumerate(doc.Objects):
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        grp = gmap.get(obj.Name, "01_Backed_Structure")
        tol_m = 4.5 if ("k1_to_k7" in obj.Name or "Spheres" in obj.Name) else 1.8
        raw_v, raw_t = obj.Shape.tessellate(tol_m * MM)
        if not raw_v or not raw_t:
            continue
        verts = np.array([(v.x / MM, v.y / MM, v.z / MM) for v in raw_v], dtype=np.float32)
        tris = np.array(raw_t, dtype=np.uint32)
        norms = compute_vertex_normals(verts, tris)

        col = GROUP_COLORS.get(grp, [0.6, 0.65, 0.7])
        for key, ov in NAME_COLORS.items():
            if key in obj.Name:
                col = ov
                break

        parts_meta.append(
            {
                "id": len(parts_meta) + 1,
                "name": obj.Name,
                "group": grp,
                "status": str(getattr(obj, "EvidenceStatus", "")),
                "material": str(getattr(obj, "Material", "")),
                "volume_m3": round(float(getattr(obj, "Volume_m3", 0.0)), 2),
                "mass_t": round(float(getattr(obj, "Mass_t", 0.0)), 1),
                "source_ref": str(getattr(obj, "SourceRef", "")),
                "color": col,
                "n_verts": int(len(verts)),
                "n_indices": int(tris.size),
                "pos_b64": base64.b64encode(verts.tobytes()).decode("ascii"),
                "nrm_b64": base64.b64encode(norms.tobytes()).decode("ascii"),
                "idx_b64": base64.b64encode(tris.reshape(-1).tobytes()).decode("ascii"),
            }
        )

    App.closeDocument(doc.Name)
    payload_json = json.dumps(parts_meta, separators=(",", ":"))

    html = HTML_TEMPLATE.replace("__PARTS_JSON__", payload_json)
    out_html = OUT_DIR / "bagong-cad-explorer.html"
    out_html.write_text(html, encoding="utf-8")
    print(f"PASS: Exported offline WebGL2 3D CAD explorer -> {out_html} ({len(parts_meta)} parts, {out_html.stat().st_size / 1e6:.2f} MB)")
    return 0


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Bagong Daungan 3D CAD Explorer (Offline WebGL2)</title>
<style>
  * { box-sizing: border-box; font-family: "Segoe UI", system-ui, sans-serif; }
  html, body { margin: 0; height: 100%; overflow: hidden; background: #0b1322; color: #e2e8f0; }
  #gl { width: 100%; height: 100%; display: block; cursor: grab; }
  #gl:active { cursor: grabbing; }
  .panel { position: fixed; top: 12px; left: 12px; width: 320px; max-height: calc(100vh - 24px); overflow-y: auto;
           background: rgba(15, 23, 42, 0.88); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 10px;
           padding: 12px; backdrop-filter: blur(8px); font-size: 12px; box-shadow: 0 8px 30px rgba(0,0,0,0.45); }
  h1 { font-size: 14px; margin: 0 0 4px; color: #f8fafc; }
  .sub { font-size: 11px; color: #7dd3fc; margin-bottom: 10px; }
  .sec { margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(148,163,184,0.2); }
  .sec-t { font-weight: 700; font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: #94a3b8; margin-bottom: 6px; }
  .btn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
  button { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px; padding: 5px 7px; font-size: 11px; cursor: pointer; }
  button:hover { background: #0284c7; border-color: #38bdf8; color: #fff; }
  label { display: flex; align-items: center; justify-content: space-between; margin: 4px 0; font-size: 11px; }
  input[type=range] { width: 155px; accent-color: #38bdf8; }
  .chk { justify-content: flex-start; gap: 7px; cursor: pointer; }
  #hud { position: fixed; top: 12px; right: 12px; width: 320px; background: rgba(15,23,42,0.88);
         border: 1px solid rgba(148,163,184,0.3); border-radius: 10px; padding: 12px; font-size: 12px; }
  .kv { margin: 3px 0; }
  .k { color: #94a3b8; font-weight: 600; }
</style>
</head>
<body>
<canvas id="gl"></canvas>
<div class="panel">
  <h1>Bagong Daungan 3D CAD</h1>
  <div class="sub">FreeCAD 26.3 / OCCT B-Rep | Drag: Orbit | Right-Drag: Pan | Wheel: Zoom</div>
  <div class="sec">
    <div class="sec-t">Camera Presets</div>
    <div class="btn-grid">
      <button onclick="setCam([0,800,-200],4200,0.65,0.55)">Whole Base</button>
      <button onclick="setCam([0,1300,-480],650,0.55,0.35)">k0 Drum</button>
      <button onclick="setCam([0,582,-480],95,0.65,0.3)">F13 Hub &amp; Seal</button>
      <button onclick="setCam([0,820,-480],220,0.4,0.25)">BMP-1 Bearing</button>
      <button onclick="setCam([-100,800,-950],2600,0.55,0.4)">Harbour &amp; Yards</button>
      <button onclick="setCam([-700,800,-1450],680,0.65,0.38)">F26 Tank Farm</button>
      <button onclick="setCam([480,1200,0],580,0.55,0.3)">k2 Farm Drum</button>
      <button onclick="resetClip()">Reset Clipping</button>
    </div>
  </div>
  <div class="sec">
    <div class="sec-t">Live Section Clipping (m)</div>
    <label>Clip X &lt;= <span id="vx">4500</span><input id="cx" type="range" min="-2000" max="4500" value="4500" step="20"></label>
    <label>Clip Y &lt;= <span id="vy">3500</span><input id="cy" type="range" min="-500" max="3500" value="3500" step="20"></label>
    <label>Clip Z &lt;= <span id="vz">3500</span><input id="cz" type="range" min="-2500" max="3500" value="3500" step="20"></label>
  </div>
  <div class="sec" id="groups">
    <div class="sec-t">Provenance Groups</div>
  </div>
</div>
<div id="hud">
  <div class="sec-t">Selected Component (Click Any Part)</div>
  <div id="hudBody">Click a 3D component in the viewport to inspect its FreeCAD provenance, material, OCCT volume, and mass.</div>
</div>
<script>
const PARTS = __PARTS_JSON__;
const canvas = document.getElementById("gl");
const gl = canvas.getContext("webgl2", { antialias: true, preserveDrawingBuffer: true });
if (!gl) { document.body.innerHTML = "<h2 style='padding:24px'>WebGL2 is required.</h2>"; }

function b64ToArr(b64, Typed) {
  const bin = atob(b64); const u8 = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  return new Typed(u8.buffer);
}

const vsSrc = `#version 300 es
layout(location=0) in vec3 aPos;
layout(location=1) in vec3 aNrm;
uniform mat4 uMVP;
out vec3 vPos;
out vec3 vNrm;
void main() {
  vPos = aPos; vNrm = aNrm;
  gl_Position = uMVP * vec4(aPos, 1.0);
}`;

const fsSrc = `#version 300 es
precision highp float;
in vec3 vPos;
in vec3 vNrm;
uniform vec3 uClip;
uniform vec3 uColor;
uniform vec3 uIdColor;
uniform float uPickMode;
out vec4 frag;
void main() {
  if (vPos.x > uClip.x || vPos.y > uClip.y || vPos.z > uClip.z) discard;
  if (uPickMode > 0.5) { frag = vec4(uIdColor, 1.0); return; }
  vec3 n = normalize(vNrm);
  if (!gl_FrontFacing) n = -n;
  vec3 l1 = normalize(vec3(0.55, -0.5, 0.65));
  vec3 l2 = normalize(vec3(-0.6, 0.4, -0.5));
  float d = max(dot(n, l1), 0.0) * 0.78 + max(dot(n, l2), 0.0) * 0.32 + 0.25;
  frag = vec4(uColor * d, 1.0);
}`;

function mkShader(type, src) {
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  return s;
}
const prog = gl.createProgram();
gl.attachShader(prog, mkShader(gl.VERTEX_SHADER, vsSrc));
gl.attachShader(prog, mkShader(gl.FRAGMENT_SHADER, fsSrc));
gl.linkProgram(prog);
gl.useProgram(prog);

const uMVP = gl.getUniformLocation(prog, "uMVP");
const uClip = gl.getUniformLocation(prog, "uClip");
const uColor = gl.getUniformLocation(prog, "uColor");
const uIdColor = gl.getUniformLocation(prog, "uIdColor");
const uPickMode = gl.getUniformLocation(prog, "uPickMode");

const meshes = PARTS.map(p => {
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const pos = b64ToArr(p.pos_b64, Float32Array);
  const nrm = b64ToArr(p.nrm_b64, Float32Array);
  const idx = b64ToArr(p.idx_b64, Uint32Array);
  const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  const nb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, nb); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
  const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
  return { meta: p, vao, count: idx.length };
});

const groupVis = {};
const grpBox = document.getElementById("groups");
[...new Set(PARTS.map(p => p.group))].sort().forEach(g => {
  groupVis[g] = true;
  const lbl = document.createElement("label"); lbl.className = "chk";
  const cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = true;
  cb.onchange = () => { groupVis[g] = cb.checked; };
  lbl.appendChild(cb); lbl.appendChild(document.createTextNode(g));
  grpBox.appendChild(lbl);
});

let target = [0, 800, -200], dist = 4200, yaw = 0.65, pitch = 0.55;
function setCam(t, d, y, p) { target = t; dist = d; yaw = y; pitch = p; }
function resetClip() {
  [["cx","vx",4500],["cy","vy",3500],["cz","vz",3500]].forEach(([a,b,v]) => {
    document.getElementById(a).value = v; document.getElementById(b).textContent = v;
  });
}
[["cx","vx"],["cy","vy"],["cz","vz"]].forEach(([a,b]) => {
  const el = document.getElementById(a);
  el.oninput = () => { document.getElementById(b).textContent = el.value; };
});

function mat4Persp(fovy, asp, n, f) {
  const t = 1.0 / Math.tan(fovy * 0.5);
  return new Float32Array([t/asp,0,0,0, 0,t,0,0, 0,0,(f+n)/(n-f),-1, 0,0,(2*f*n)/(n-f),0]);
}
function mat4Look(eye, cen, up) {
  const zx=eye[0]-cen[0], zy=eye[1]-cen[1], zz=eye[2]-cen[2];
  let l = Math.hypot(zx,zy,zz)||1; const f=[zx/l,zy/l,zz/l];
  const sx=up[1]*f[2]-up[2]*f[1], sy=up[2]*f[0]-up[0]*f[2], sz=up[0]*f[1]-up[1]*f[0];
  l = Math.hypot(sx,sy,sz)||1; const r=[sx/l,sy/l,sz/l];
  const u=[f[1]*r[2]-f[2]*r[1], f[2]*r[0]-f[0]*r[2], f[0]*r[1]-f[1]*r[0]];
  return new Float32Array([
    r[0],u[0],f[0],0, r[1],u[1],f[1],0, r[2],u[2],f[2],0,
    -(r[0]*eye[0]+r[1]*eye[1]+r[2]*eye[2]), -(u[0]*eye[0]+u[1]*eye[1]+u[2]*eye[2]), -(f[0]*eye[0]+f[1]*eye[1]+f[2]*eye[2]), 1
  ]);
}
function mul(a, b) {
  const o = new Float32Array(16);
  for (let c=0;c<4;c++) for (let r=0;r<4;r++) o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];
  return o;
}

let drag = 0, lx = 0, ly = 0, selectedId = 0, downX = 0, downY = 0;
canvas.oncontextmenu = e => e.preventDefault();
canvas.onmousedown = e => { drag = (e.button === 2 || e.shiftKey) ? 2 : 1; lx = e.clientX; ly = e.clientY; downX = lx; downY = ly; };
window.onmouseup = e => {
  if (drag === 1 && Math.hypot(e.clientX - downX, e.clientY - downY) < 4) pickAt(e.clientX, e.clientY);
  drag = 0;
};
window.onmousemove = e => {
  if (!drag) return;
  const dx = e.clientX - lx, dy = e.clientY - ly; lx = e.clientX; ly = e.clientY;
  if (drag === 1) { yaw -= dx * 0.006; pitch = Math.max(-1.45, Math.min(1.45, pitch + dy * 0.006)); }
  else {
    const s = dist * 0.0014;
    target[0] -= Math.cos(yaw) * dx * s; target[1] -= Math.sin(yaw) * dx * s; target[2] += dy * s;
  }
};
canvas.onwheel = e => { e.preventDefault(); dist = Math.max(25, Math.min(14000, dist * (e.deltaY > 0 ? 1.12 : 0.89))); };

function drawScene(pick) {
  const asp = canvas.width / Math.max(1, canvas.height);
  const eye = [target[0] + dist*Math.cos(pitch)*Math.sin(yaw), target[1] - dist*Math.cos(pitch)*Math.cos(yaw), target[2] + dist*Math.sin(pitch)];
  const mvp = mul(mat4Persp(0.75, asp, 5.0, 25000.0), mat4Look(eye, target, [0, 0, 1]));
  gl.uniformMatrix4fv(uMVP, false, mvp);
  gl.uniform3f(uClip, +cx.value, +cy.value, +cz.value);
  gl.uniform1f(uPickMode, pick ? 1.0 : 0.0);
  gl.clearColor(pick ? 0 : 0.043, pick ? 0 : 0.075, pick ? 0 : 0.133, 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  for (const m of meshes) {
    if (!groupVis[m.meta.group]) continue;
    const id = m.meta.id;
    gl.uniform3f(uIdColor, ((id >> 16) & 255) / 255, ((id >> 8) & 255) / 255, (id & 255) / 255);
    const col = m.meta.color;
    const boost = id === selectedId ? 1.35 : 1.0;
    gl.uniform3f(uColor, Math.min(1, col[0]*boost), Math.min(1, col[1]*boost), Math.min(1, col[2]*boost));
    gl.bindVertexArray(m.vao);
    gl.drawElements(gl.TRIANGLES, m.count, gl.UNSIGNED_INT, 0);
  }
}

function pickAt(cxPt, cyPt) {
  const rect = canvas.getBoundingClientRect();
  const px = Math.floor((cxPt - rect.left) * canvas.width / rect.width);
  const py = Math.floor((rect.height - (cyPt - rect.top)) * canvas.height / rect.height);
  drawScene(true);
  const buf = new Uint8Array(4);
  gl.readPixels(px, py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, buf);
  const id = (buf[0] << 16) | (buf[1] << 8) | buf[2];
  selectedId = id;
  const hit = PARTS.find(p => p.id === id);
  document.getElementById("hudBody").innerHTML = hit ? (
    `<div class="kv"><span class="k">Part:</span> ${hit.name}</div>` +
    `<div class="kv"><span class="k">Status:</span> ${hit.status}</div>` +
    `<div class="kv"><span class="k">Material:</span> ${hit.material}</div>` +
    `<div class="kv"><span class="k">Volume:</span> ${hit.volume_m3.toLocaleString()} m&sup3;</div>` +
    `<div class="kv"><span class="k">Mass:</span> ${hit.mass_t.toLocaleString()} t</div>` +
    `<div class="kv"><span class="k">Source:</span> ${hit.source_ref}</div>`
  ) : "No solid at cursor.";
}

function frame() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); }
  drawScene(false);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</body>
</html>
"""


if __name__ in ("__main__", "export_webgl_viewer"):
    sys.exit(main())
