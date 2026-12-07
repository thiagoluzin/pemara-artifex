"""Scene lighting measurements. Regions are for metering only; no pixels are edited."""
import hashlib
import io
import json
import math
import sqlite3
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


class LightingError(ValueError):
    pass


def read_profile(folder):
    path = Path(folder) / "scene_lighting.sqlite"
    if not path.is_file():
        return None
    with sqlite3.connect(path) as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='profiles'").fetchone():
            return None
        row = conn.execute("SELECT data FROM profiles ORDER BY rowid DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else None


def _lab(rgb):
    v = np.array(rgb, dtype=float) / 255
    v = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
    xyz = (np.array([[.4124564,.3575761,.1804375],[.2126729,.7151522,.0721750],
                     [.0193339,.1191920,.9503041]]) @ v) / [.95047,1,1.08883]
    x,y,z = np.where(xyz > (6/29)**3, np.cbrt(xyz), xyz/(3*(6/29)**2)+4/29)
    return np.round([116*y-16,500*(x-y),200*(y-z)], 3).tolist()


def _points(items):
    if not isinstance(items,list) or len(items)!=3:
        raise LightingError("Marque três superfícies fixas visíveis.")
    out = []
    for p in items:
        if not isinstance(p,dict) or not isinstance(p.get("name"),str):
            raise LightingError("Identifique cada superfície.")
        name = p["name"].strip()
        if not 1 <= len(name) <= 80 or any(type(p.get(k)) not in (int,float) or not .02 <= p[k] <= .98 for k in ("x","y")):
            raise LightingError("Use um nome e marque um ponto dentro da imagem.")
        if any(q["name"].casefold()==name.casefold() or math.hypot(q["x"]-p["x"],q["y"]-p["y"])<.035 for q in out):
            raise LightingError("Use três superfícies distintas.")
        out.append({"name":name,"x":p["x"],"y":p["y"]})
    return out


def sample(image,points):
    im=ImageOps.exif_transpose(image).convert("RGB")
    w,h=im.size
    return [_lab(np.median(np.asarray(im.crop((int((p["x"]-.012)*w),int((p["y"]-.012)*h),
            math.ceil((p["x"]+.012)*w),math.ceil((p["y"]+.012)*h)))),axis=(0,1))) for p in points]


def differences(reference, measured, points):
    rows=[]
    for a,b,p in zip(reference,measured,points,strict=True):
        lum,red,blue=np.subtract(b,a)
        rows.append({"surface":p["name"],"deltaL":round(float(lum),2),
                     "deltaChroma":round(math.hypot(red,blue),2)})
    return rows


def deviations(rows):
    return [r for r in rows if abs(r["deltaL"])>4 or r["deltaChroma"]>5]


def save_profile(folder, image_path, source, payload):
    points=_points(payload.get("points"))
    direction=payload.get("direction")
    if not isinstance(direction,str) or not 1<=len(direction.strip())<=1200:
        raise LightingError("Descreva as fontes de luz e as mudanças previstas.")
    mode=payload.get("mode","master")
    if mode not in ("master","angle"):
        raise LightingError("Selecione mestre ou novo ângulo.")
    with Path(image_path).open("rb") as f:
        digest=hashlib.file_digest(f,"sha256").hexdigest()
        f.seek(0)
        with Image.open(f) as im:
            measured=sample(im,points)
    data={"source":str(source),"sha256":digest,"points":points,"samples":measured}
    with sqlite3.connect(Path(folder)/"scene_lighting.sqlite") as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS profiles(data TEXT NOT NULL)")
        last=conn.execute("SELECT data FROM profiles ORDER BY rowid DESC LIMIT 1").fetchone()
        last=json.loads(last[0]) if last else {}
        if last.get("version")!=payload.get("expectedVersion"):
            raise LightingError("A referência mudou. Reabra a configuração antes de salvar.")
        master=data
        if mode=="angle":
            master=last.get("master")
            if not master or [p["name"] for p in master["points"]]!=[p["name"] for p in points]:
                raise LightingError("Localize os mesmos três materiais do mestre no novo ângulo.")
            if deviations(differences(master["samples"],measured,points)):
                raise LightingError("A luz deste ângulo diverge do mestre. Refaça a referência.")
        profile={"version":uuid.uuid4().hex,"master":master,"view":data,"direction":direction.strip()}
        conn.execute("INSERT INTO profiles(data) VALUES (?)",(json.dumps(profile,ensure_ascii=False),))
    return profile


def check_image(profile,image,label):
    pts=profile["view"]["points"]
    values=sample(image,pts)
    for ref in ("master","view"):
        bad=deviations(differences(profile[ref]["samples"],values,pts))
        if bad:
            r=bad[0]
            raise LightingError(f"{label}: confira {r['surface']} (ΔL* {r['deltaL']}, Δab {r['deltaChroma']}). "
                                "Verifique o enquadramento, a oclusão e a iluminação antes do render.")
    return values


def check_anchors(profile,paths):
    if profile is None:
        return
    if not paths or any(not path for path in paths):
        raise LightingError("Vincule as âncoras da cena ao quadro-mestre antes de gerar.")
    readings=[]
    for path,label in zip(paths,["Âncora inicial","Âncora final","Guia"]):
        with Image.open(io.BytesIO(path) if isinstance(path, bytes) else path) as im:
            readings.append(check_image(profile,im,label))
    if len(readings)>1 and deviations(differences(readings[0],readings[1],profile["view"]["points"])):
        raise LightingError("A luz muda entre as âncoras. Revise o par.")


def inspect_video(profile,path):
    """Screen every decoded frame. An occlusion or planned light cue still needs review."""
    import cv2
    cap=cv2.VideoCapture(str(path))
    fps=cap.get(cv2.CAP_PROP_FPS)
    count=0
    intervals=[]
    pts=profile["view"]["points"]
    try:
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            im=Image.fromarray(cv2.cvtColor(cv2.resize(bgr,(384,216)),cv2.COLOR_BGR2RGB))
            values=sample(im,pts)
            bad=deviations(differences(profile["master"]["samples"],values,pts))+deviations(differences(profile["view"]["samples"],values,pts))
            if bad:
                names=sorted({r["surface"] for r in bad})
                if intervals and intervals[-1]["endFrame"]==count-1 and intervals[-1]["surfaces"]==names:
                    intervals[-1]["endFrame"]=count
                else:
                    intervals.append({"startFrame":count,"endFrame":count,"surfaces":names})
            count+=1
        expected=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    finally:
        cap.release()
    if not count or not fps or (expected>0 and expected!=count):
        raise LightingError("Não foi possível conferir o vídeo completo.")
    return {"version":profile["version"],"masterSha256":profile["master"]["sha256"],"frames":count,
            "fps":fps,"intervals":intervals,"status":"REVIEW_LIGHTING" if intervals else "MEASUREMENTS_OK"}
