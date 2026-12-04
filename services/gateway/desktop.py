"""Canonical owner-scoped appearance, themes and private background assets."""
from __future__ import annotations
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import struct
import shutil
import asyncio
from uuid import uuid4
import zlib
from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse

_SOURCE = Path(__file__).resolve().parent.parent.parent / "apps/shell/lib"
def source_file(name):
    path = _SOURCE / name
    return path if path.is_file() else Path("/desktop-" + name)
SCHEMA = json.loads(source_file("appearance.schema.json").read_text(encoding="utf-8"))
BUILTINS = json.loads(source_file("themes.json").read_text(encoding="utf-8"))
DEFAULTS = {k:r["default"] for k,r in SCHEMA["properties"].items()}
THEME_IDS = {t["id"] for t in BUILTINS} | {"system"}
COLOR_KEYS = {"surface","text","muted","accent","accentText","backdrop","tint","border"}
HEX = re.compile(r"#[a-fA-F0-9]{6}\Z")
ASSET = re.compile(r"[a-f0-9]{32}\Z")
MAX_IMAGE = 128 * 1024 * 1024
MAX_IMAGE_PIXELS = 256_000_000
MAX_IMAGE_SIDE = 32768


def validate(value, existing=None):
    if type(value) is not dict or set(value)-set(DEFAULTS) or not set(SCHEMA["required"]) <= set(value):
        raise ValueError("Invalid appearance settings")
    value = {**DEFAULTS, **(existing or {}), **value}
    for key, rule in SCHEMA["properties"].items():
        item = value[key]
        if rule["type"] == "number" and not (type(item) in (int,float) and math.isfinite(item) and rule["minimum"] <= item <= rule["maximum"]):
            raise ValueError("Invalid appearance value: " + key)
        if rule["type"] == "boolean" and type(item) is not bool:
            raise ValueError("Invalid appearance value: " + key)
        if rule["type"] == "string" and not (type(item) is str and (item in rule["enum"] if "enum" in rule else re.fullmatch(rule["pattern"], item))):
            raise ValueError("Invalid appearance value: " + key)
    return value


def validate_theme(value):
    if type(value) is not dict or set(value) != {"name","mode","colors"} or value.get("mode") not in ("dark","light"):
        raise ValueError("Invalid theme")
    name, colors = value.get("name"), value.get("colors")
    if type(name) is not str or not name.strip() or len(name)>60 or any(ord(c)<32 for c in name):
        raise ValueError("Theme names must contain 1–60 characters")
    if type(colors) is not dict or set(colors)!=COLOR_KEYS or any(type(c) is not str or not HEX.fullmatch(c) for c in colors.values()):
        raise ValueError("Theme colours must be six-digit hex values")
    return {"name":name.strip(),"mode":value["mode"],"colors":{k:v.lower() for k,v in colors.items()}}


def background_storage_allowance(path):
    disk=shutil.disk_usage(path)
    reserve=min(512*1024*1024,disk.total//20)
    return max(0,(disk.free-reserve)//4)


def available_background_memory():
    memory=512*1024*1024
    try:
        entries=dict(line.split(":",1) for line in Path("/proc/meminfo").read_text().splitlines())
        memory=int(entries["MemAvailable"].split()[0])*1024
    except (OSError,ValueError,KeyError): pass
    try:
        ceiling=Path("/sys/fs/cgroup/memory.max").read_text().strip()
        if ceiling!="max":memory=min(memory,max(0,int(ceiling)-int(Path("/sys/fs/cgroup/memory.current").read_text())))
    except (OSError,ValueError): pass
    return memory


def image_shape(data):
    """Read bounded raster headers, without an external parser, executable formats or decompression."""
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data)>=33 and data[12:16]==b"IHDR" and data[8:12]==b"\0\0\0\r":
        if zlib.crc32(data[12:29]) & 0xffffffff != int.from_bytes(data[29:33],"big"):
            raise ValueError("Invalid PNG header")
        offset=8; chunks=set()
        while offset+12<=len(data):
            size=int.from_bytes(data[offset:offset+4],"big"); kind=data[offset+4:offset+8]; end=offset+12+size
            if end>len(data) or zlib.crc32(data[offset+4:end-4]) & 0xffffffff != int.from_bytes(data[end-4:end],"big"): raise ValueError("Invalid PNG image")
            chunks.add(kind); offset=end
            if kind==b"IEND":
                if size: raise ValueError("Invalid PNG trailer")
                break
        # IEND ends the raster datastream. Some image editors leave extra bytes
        # afterwards; preserve the original file but never interpret that tail.
        # Private reads force raster MIME, nosniff and a restrictive CSP.
        if not {b"IDAT",b"IEND"}<=chunks: raise ValueError("Incomplete PNG image")
        w,h=struct.unpack(">II",data[16:24]); mime="image/png"
    elif data[:3]==b"\xff\xd8\xff":
        offset=2; w=h=0; mime="image/jpeg"
        for _ in range(10000):
            if offset>=len(data) or data[offset]!=255: break
            while offset<len(data) and data[offset]==255: offset+=1
            if offset>=len(data): break
            marker=data[offset]; offset+=1
            if marker in (0xd9,0xda): break
            if marker in (0x01,*range(0xd0,0xd9)): continue
            if offset+2>len(data): break
            length=int.from_bytes(data[offset:offset+2],"big")
            if length<2 or offset+length>len(data): break
            if marker in (0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf) and length>=7:
                h,w=struct.unpack(">HH",data[offset+3:offset+7]); break
            offset+=length
        if not w or b"\xff\xda" not in data[offset:] or not data.endswith(b"\xff\xd9"): raise ValueError("Incomplete JPEG image")
    elif len(data)>=30 and data[:4]==b"RIFF" and data[8:12]==b"WEBP":
        if int.from_bytes(data[4:8],"little")+8!=len(data): raise ValueError("Incomplete WebP image")
        offset=12; chunks=set()
        while offset+8<=len(data):
            size=int.from_bytes(data[offset+4:offset+8],"little"); kind=data[offset:offset+4]; offset+=8+size+(size%2)
            if offset>len(data): raise ValueError("Invalid WebP image")
            chunks.add(kind)
        if offset!=len(data) or not chunks & {b"VP8 ",b"VP8L",b"ANMF"}: raise ValueError("Incomplete WebP image")
        mime="image/webp"; chunk=data[12:16]
        if chunk==b"VP8X": w=int.from_bytes(data[24:27],"little")+1; h=int.from_bytes(data[27:30],"little")+1
        elif chunk==b"VP8L" and data[20]==0x2f:
            bits=int.from_bytes(data[21:25],"little"); w=(bits&0x3fff)+1; h=((bits>>14)&0x3fff)+1
        elif chunk==b"VP8 " and len(data)>=30 and data[23:26]==b"\x9d\x01\x2a":
            w=int.from_bytes(data[26:28],"little")&0x3fff; h=int.from_bytes(data[28:30],"little")&0x3fff
        else: raise ValueError("Unsupported WebP header")
    else: raise ValueError("Choose a PNG, JPEG or WebP image")
    if not (0<w<=MAX_IMAGE_SIDE and 0<h<=MAX_IMAGE_SIDE and w*h<=MAX_IMAGE_PIXELS): raise ValueError("Choose a background at most 256 megapixels and 32,768 pixels per side")
    return mime,w,h


class AppearanceStore:
    def __init__(self, root):
        self.path=Path(root)/"desktop.sqlite3"; self.assets=Path(root)/"desktop-assets"
        self.assets.mkdir(mode=0o700,exist_ok=True)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS appearance (owner TEXT PRIMARY KEY, revision INTEGER NOT NULL, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS themes (owner TEXT NOT NULL, id TEXT NOT NULL, revision INTEGER NOT NULL, value TEXT NOT NULL, PRIMARY KEY(owner,id))")
            db.execute("CREATE TABLE IF NOT EXISTS backgrounds (owner TEXT NOT NULL,id TEXT NOT NULL,name TEXT NOT NULL,mime TEXT NOT NULL,width INTEGER NOT NULL,height INTEGER NOT NULL,size INTEGER NOT NULL,PRIMARY KEY(owner,id))")
        self.path.chmod(0o600)

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
        try:
            with db: yield db
        finally: db.close()

    def _read(self, db, owner):
        row=db.execute("SELECT revision,value FROM appearance WHERE owner=?",(owner,)).fetchone()
        return {"revision":row[0],"appearance":validate(json.loads(row[1]))} if row else {"revision":0,"appearance":None}

    def get(self, owner):
        with self.connect() as db: return self._read(db,owner)

    def context(self, owner):
        with self.connect() as db:
            return {**self._read(db,owner),"backgroundLimits":self.background_limits(),"themes":[{"id":r[0],"revision":r[1],**json.loads(r[2])} for r in db.execute("SELECT id,revision,value FROM themes WHERE owner=? ORDER BY rowid",(owner,))],
                    "backgrounds":[dict(zip(("id","name","mime","width","height","bytes"),r)) for r in db.execute("SELECT id,name,mime,width,height,size FROM backgrounds WHERE owner=? ORDER BY rowid DESC",(owner,))]}

    def put(self,owner,revision,value):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE"); current=self._read(db,owner)
            if revision!=current["revision"]: raise HTTPException(409,"Appearance changed in another window. Reload saved settings before trying again.")
            value=validate(value,current["appearance"])
            if value["theme"] not in THEME_IDS and not db.execute("SELECT 1 FROM themes WHERE owner=? AND id=?",(owner,value["theme"])).fetchone(): raise ValueError("Theme not found")
            if value["background"] not in ("default","none") and not db.execute("SELECT 1 FROM backgrounds WHERE owner=? AND id=?",(owner,value["background"])).fetchone(): raise ValueError("Background not found")
            db.execute("INSERT INTO appearance VALUES(?,?,?) ON CONFLICT(owner) DO UPDATE SET revision=excluded.revision,value=excluded.value",(owner,revision+1,json.dumps(value)))
        return {"revision":revision+1,"appearance":value}

    def save_theme(self,owner,value,id=None,revision=0):
        value=validate_theme(value)
        if type(revision) is not int or revision < 0: raise ValueError("Invalid theme revision")
        if id is not None and (type(id) is not str or not re.fullmatch(r"custom-[a-f0-9]{32}",id)): raise ValueError("Built-in themes cannot be overwritten")
        id=id or "custom-"+uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT revision FROM themes WHERE owner=? AND id=?",(owner,id)).fetchone()
            if revision!=(row[0] if row else 0): raise HTTPException(409,"Theme changed in another window. Reload it before saving.")
            if not row and db.execute("SELECT count(*) FROM themes WHERE owner=?",(owner,)).fetchone()[0]>=100: raise ValueError("This workspace has reached 100 custom themes")
            db.execute("INSERT INTO themes VALUES(?,?,?,?) ON CONFLICT(owner,id) DO UPDATE SET revision=excluded.revision,value=excluded.value",(owner,id,revision+1,json.dumps(value)))
        return {"id":id,"revision":revision+1,**value}

    def delete_theme(self,owner,id,revision):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT revision FROM themes WHERE owner=? AND id=?",(owner,id)).fetchone()
            if not row: raise HTTPException(404,"Custom theme not found")
            if row[0]!=revision: raise HTTPException(409,"Theme changed in another window")
            current=self._read(db,owner)
            if current["appearance"] and current["appearance"]["theme"]==id:
                value={**current["appearance"],"theme":"graphite"}
                db.execute("UPDATE appearance SET revision=?,value=? WHERE owner=?",(current["revision"]+1,json.dumps(value),owner))
            db.execute("DELETE FROM themes WHERE owner=? AND id=?",(owner,id))
        return self.context(owner)

    def asset_path(self,owner,id):
        if not ASSET.fullmatch(id): raise HTTPException(404,"Background not found")
        return self.assets/hashlib.sha256(owner.encode()).hexdigest()/id

    def background_limits(self):
        memory=available_background_memory()
        return {"maxBytes":max(0,min(MAX_IMAGE,memory//4,background_storage_allowance(self.assets))),"maxPixels":MAX_IMAGE_PIXELS,"maxSide":MAX_IMAGE_SIDE}

    def add_background(self,owner,name,data,allowance=None):
        # The route reserves its memory allowance before reading the body.
        limit=self.background_limits()["maxBytes"] if allowance is None else min(MAX_IMAGE,allowance,background_storage_allowance(self.assets))
        if len(data)>limit: raise ValueError("The image exceeds the workspace's current memory or storage allowance. Free space and try again.")
        mime,w,h=image_shape(data); id=uuid4().hex; path=self.asset_path(owner,id)
        path.parent.mkdir(mode=0o700,exist_ok=True)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM backgrounds WHERE owner=?",(owner,)).fetchone()[0]>=20: raise ValueError("Remove an old background before adding another")
            try:
                with path.open("xb") as f: f.write(data)
                path.chmod(0o600)
                db.execute("INSERT INTO backgrounds VALUES(?,?,?,?,?,?,?)",(owner,id,name,mime,w,h,len(data)))
            except Exception:
                path.unlink(missing_ok=True); raise
        return {"id":id,"name":name,"mime":mime,"width":w,"height":h,"bytes":len(data)}

    def background(self,owner,id):
        path=self.asset_path(owner,id)
        with self.connect() as db: row=db.execute("SELECT mime FROM backgrounds WHERE owner=? AND id=?",(owner,id)).fetchone()
        if not row or not path.is_file(): raise HTTPException(404,"Background not found")
        return path,row[0]

    def delete_background(self,owner,id):
        path,_=self.background(owner,id)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE"); current=self._read(db,owner)
            if current["appearance"] and current["appearance"]["background"]==id:
                db.execute("UPDATE appearance SET revision=?,value=? WHERE owner=?",(current["revision"]+1,json.dumps({**current["appearance"],"background":"none"}),owner))
            db.execute("DELETE FROM backgrounds WHERE owner=? AND id=?",(owner,id))
        path.unlink(missing_ok=True)
        return self.context(owner)


def register_desktop(app,config,require_session,require_csrf,json_body):
    store=AppearanceStore(config.state_dir)
    @app.get("/gateway/desktop")
    def desktop(principal=Depends(require_session)):
        return {**store.context(principal.owner_id),"ownerId":principal.owner_id,"origins":{"shell":config.authority_origin,**config.target_origins}}

    @app.post("/gateway/desktop/appearance")
    async def save(request:Request,principal=Depends(require_csrf)):
        body=await json_body(request)
        if set(body)!={"revision","appearance"} or type(body.get("revision")) is not int or body["revision"]<0: raise HTTPException(400,"Invalid appearance revision")
        try: return store.put(principal.owner_id,body["revision"],body["appearance"])
        except ValueError as exc: raise HTTPException(400,str(exc)) from None

    @app.post("/gateway/desktop/themes")
    async def save_theme(request:Request,principal=Depends(require_csrf)):
        body=await json_body(request)
        if set(body)-{"theme","id","revision"} or type(body.get("revision",0)) is not int: raise HTTPException(400,"Invalid theme request")
        try: return store.save_theme(principal.owner_id,body.get("theme"),body.get("id"),body.get("revision",0))
        except ValueError as exc: raise HTTPException(400,str(exc)) from None

    @app.post("/gateway/desktop/themes/delete")
    async def delete_theme(request:Request,principal=Depends(require_csrf)):
        body=await json_body(request)
        if set(body)!={"id","revision"} or type(body.get("id")) is not str or type(body.get("revision")) is not int: raise HTTPException(400,"Invalid theme request")
        return store.delete_theme(principal.owner_id,body["id"],body["revision"])

    upload_serial=asyncio.Semaphore(1)
    @app.post("/gateway/desktop/backgrounds")
    async def upload(request:Request,principal=Depends(require_csrf)):
        from urllib.parse import unquote
        # Backpressure concurrent large uploads before allocating their bodies.
        async with upload_serial:
            allowance=store.background_limits()["maxBytes"]
            if allowance<1: raise HTTPException(507,"Free some workspace resources before adding a background.")
            data=bytearray()
            async for chunk in request.stream():
                if len(data)+len(chunk)>allowance: raise HTTPException(413,"The image exceeds the current workspace upload allowance. Free space and try again.")
                data.extend(chunk)
            name=unquote(request.headers.get("x-file-name","Background"))[:120]
            name="".join(c for c in name if ord(c)>=32).replace(chr(92),"/").rsplit("/",1)[-1] or "Background"
            try: return store.add_background(principal.owner_id,name,bytes(data),allowance)
            except ValueError as exc: raise HTTPException(400,str(exc)) from None

    @app.get("/gateway/desktop/backgrounds/{id}")
    def background(id:str,principal=Depends(require_session)):
        path,mime=store.background(principal.owner_id,id)
        return FileResponse(path,media_type=mime)

    @app.post("/gateway/desktop/backgrounds/delete")
    async def delete_background(request:Request,principal=Depends(require_csrf)):
        body=await json_body(request)
        if set(body)!={"id"} or type(body.get("id")) is not str: raise HTTPException(400,"Invalid background request")
        return store.delete_background(principal.owner_id,body["id"])
