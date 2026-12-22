"""FastAPI gateway factory; no default credentials, no public scientific data."""
import json,os,re
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from .store import Store,Conflict,Missing,Capacity,Denied,check_token,digest_token
from .schema import MAX_BODY,epoch_now
def bearer(r):
    v=r.headers.get("authorization","")
    a,sep,b=v.partition(" ")
    if not sep or a.lower()!="bearer" or not b or len(b)>256 or any(ch.isspace() for ch in b):raise HTTPException(401,"Credential required",headers={"WWW-Authenticate":"Bearer"})
    return b
def validate_key(v):
    if not isinstance(v,str) or not 32<=len(v)<=256 or not re.fullmatch(r"[A-Za-z0-9_-]+",v):
        raise ValueError("Set a high-entropy URL-safe token (32–256 characters); no defaults")
    return digest_token(v)
def raw_json(r):
    out={}
    for k,v in r:
        if k in out:raise ValueError("Duplicate JSON key")
        out[k]=v
    return out
def invalid_constant(v):raise ValueError("Invalid JSON constant")
async def read_json(req,limit=MAX_BODY):
    if req.headers.get("content-type","").split(";",1)[0].strip().lower()!="application/json":raise HTTPException(415,"JSON required")
    try:
        size=req.headers.get("content-length")
        if size is not None and not 0<=int(size)<=limit:raise HTTPException(413,"Request exceeds byte limit")
    except ValueError:raise HTTPException(400,"Invalid content length")
    data=bytearray()
    async for chunk in req.stream():
        if len(data)+len(chunk)>limit:raise HTTPException(413,"Request exceeds byte limit")
        data.extend(chunk)
    try:return json.loads(data,object_pairs_hook=raw_json,parse_constant=invalid_constant)
    except (ValueError,UnicodeError,RecursionError):raise HTTPException(400,"Invalid JSON")
def create_app(db_path,admin_token,read_token):
    admin,reader=validate_key(admin_token),validate_key(read_token)
    if admin==reader:raise ValueError("Admin and reader credentials must differ")
    store=Store(db_path)
    app=FastAPI(title="Seismic Research Gateway",version="1.0F",docs_url=None,redoc_url=None,openapi_url=None)
    app.state.store=store
    def require(r,expected):
        if not check_token(bearer(r),expected):raise HTTPException(403,"Insufficient credential")
    @app.middleware("http")
    async def no_cache(req,call_next):
        r=await call_next(req);r.headers["Cache-Control"]="no-store";return r
    for cls,status in [(Conflict,409),(Missing,404),(Capacity,507),(Denied,403),(ValueError,422)]:
        def handle(req,e,status=status):return JSONResponse({"detail":str(e)},status_code=status)
        app.add_exception_handler(cls,handle)
    @app.get("/health")
    def health():return {"service":"seismic-research-gateway","status":"ok","api_version":"1"}
    @app.post("/v1/stations",status_code=201)
    async def register(req:Request):
        require(req,admin);v=await read_json(req,8192);d,t=await run_in_threadpool(store.register,v)
        return {"station":d,"station_token":t,"warning":"Store securely now; not returned again."}
    @app.post("/v1/stations/{id}/rotate")
    def rotate(id:str,req:Request):
        require(req,admin);return {"station_id":id,"station_token":store.rotate(id)}
    @app.post("/v1/stations/{id}/disable")
    def disable(id:str,req:Request):
        require(req,admin);store.disable(id);return {"station_id":id,"enabled":False}
    @app.post("/v1/telemetry/{id}")
    async def ingest(id:str,req:Request):
        token=bearer(req)
        def check():
            with store.db() as c:store.authorize(c,id,token)
        await run_in_threadpool(check)
        v=await read_json(req);return await run_in_threadpool(store.ingest,id,token,v)
    @app.post("/v1/heartbeat/{id}")
    def heartbeat(id:str,req:Request):return store.heartbeat(id,bearer(req))
    @app.get("/v1/stations")
    def stations(req:Request):
        require(req,reader);now=epoch_now();return {"server_time":now,"stations":store.stations(now)}
    @app.get("/v1/stats")
    def stats(req:Request):require(req,reader);return store.stats()
    @app.get("/v1/stations/{id}/history")
    def history(id:str,req:Request,limit:int=30,offset:int=0):
        require(req,reader);return {"station_id":id,"packets":store.history(id,limit,offset)}
    @app.get("/v1/stations/{id}/latest")
    def latest(id:str,req:Request):
        require(req,reader);return store.waveform(id)
    @app.get("/v1/stations/{id}/waveforms/{packet_id}")
    def waveform(id:str,packet_id:str,req:Request):
        require(req,reader)
        if not re.fullmatch("[0-9a-f]{64}",packet_id):raise HTTPException(422,"Invalid packet ID")
        return store.waveform(id,packet_id)
    return app
