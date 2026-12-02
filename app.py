import os,sqlite3,json,csv,io,time,asyncio
from fastapi import FastAPI,Header,HTTPException
from fastapi.responses import StreamingResponse,FileResponse
from fastapi.staticfiles import StaticFiles
DB=os.getenv("DB","/data/game.db");ADM=os.getenv("ADMIN_PASSWORD","admin")
os.makedirs(os.path.dirname(DB),exist_ok=True)
db=sqlite3.connect(DB,check_same_thread=False);db.row_factory=sqlite3.Row
V=[0]
def q(s,*a):return [dict(r) for r in db.execute(s,a)]
def x(s,*a):
    c=db.execute(s,a);db.commit();V[0]+=1;return c.lastrowid
db.executescript("""create table if not exists cfg(k text primary key,v text);
create table if not exists teams(id integer primary key,name text,color text,pin text,cool integer default 0);
create table if not exists districts(n integer primary key,area real,lat real,lon real);
create table if not exists cards(id integer primary key,title text,descr text,pts integer,cat text,var integer default 0);
create table if not exists hand(team integer,card integer);
create table if not exists done(team integer,card integer);
create table if not exists score(team integer,n integer,pts integer,primary key(team,n));
create table if not exists log(id integer primary key,ts integer,txt text,team integer,n integer,pts integer);""")
# POZOR: rozlohy kromě Prahy 1, 2 a 22 jsou orientační – upravte v /admin. Souřadnice = přibližné středy (fallback mapy).
DIST=[(1,5.54,50.087,14.420),(2,4.19,50.075,14.430),(3,6.52,50.080,14.460),(4,23.9,50.030,14.450),(5,27.4,50.050,14.380),(6,41.1,50.100,14.350),(7,7.1,50.100,14.430),(8,21.9,50.130,14.460),(9,26.7,50.110,14.520),(10,35.2,50.070,14.500),(11,10.6,50.030,14.530),(12,13.3,50.000,14.430),(13,18.0,50.040,14.330),(14,13.6,50.100,14.580),(15,22.1,50.050,14.580),(16,30.2,49.980,14.360),(17,15.3,50.060,14.300),(18,9.5,50.130,14.510),(19,35.0,50.140,14.580),(20,21.2,50.100,14.620),(21,19.4,50.120,14.670),(22,15.62,50.030,14.600)]
CARDS=[("Nejvyšší budova","Vyfoť celý tým před nejvyšší budovou v obvodu.",150,"foto",0),
("Tramvají napříč","Projeď obvod tramvají z jedné strany na druhou.",300,"doprava",0),
("Socha zvířete","Najdi sochu zvířete a vyfoť se s ní.",120,"foto",0),
("Místní zmrzlina","Kup zmrzlinu v obvodu a sněz ji na místě.",100,"jídlo",0),
("Nejvyšší bod","Vylez na nejvyšší bod obvodu, který najdeš.",250,"pohyb",0),
("Pamětní deska","Najdi pamětní desku a přečti nahlas jméno.",100,"kultura",0),
("Nejmenší kavárna","Najdi nejmenší kavárnu v obvodu a dej si v ní kávu.",150,"jídlo",0),
("Tři zastávky pěšky","Projdi pěšky tři zastávky MHD a vyfoť jejich názvy.",180,"pohyb",0),
("Hřiště výzva","10 shybů nebo 20 dřepů na hřišti, celý tým.",200,"pohyb",0),
("Most Wanted","Výzva podle domluvy s ostatními týmy (body 0–1000).",0,"speciál",1)]
if not q("select 1 from districts"):
    db.executemany("insert into districts values(?,?,?,?)",DIST)
    db.executemany("insert into cards(title,descr,pts,cat,var) values(?,?,?,?,?)",CARDS)
    db.executemany("insert into teams(name,color,pin) values(?,?,?)",[("Modří","#2563eb","1111"),("Červení","#dc2626","2222"),("Zelení","#16a34a","3333")]);db.commit()
D0=dict(discard_mode="cooldown",discard_cd=600,mull_cd=1200,mull_pen=0,end=0)
def cfg():
    c=dict(D0)
    for r in q("select * from cfg"):c[r['k']]=r['v'] if r['k']=='discard_mode' else int(float(r['v']))
    return c
def owner(n):
    r=q("select team,pts from score where n=? and pts>0 order by pts desc",n)
    return r[0]['team'] if r and (len(r)==1 or r[0]['pts']>r[1]['pts']) else None
def log(txt,t=None,n=None,p=None):x("insert into log(ts,txt,team,n,pts) values(?,?,?,?,?)",int(time.time()),txt,t,n,p)
def deal(t):
    while q("select count(*) c from hand where team=?",t)[0]['c']<5:
        r=q("select id from cards where id not in (select card from hand where team=?) and id not in (select card from done where team=?) order by random() limit 1",t,t) or q("select id from cards where id not in (select card from hand where team=?) order by random() limit 1",t)
        if not r:break
        db.execute("insert into hand values(?,?)",(t,r[0]['id']))
    db.commit();V[0]+=1
def auth(t,p):
    r=q("select * from teams where id=? and pin=?",t or 0,p)
    if not r:raise HTTPException(401,"Špatný tým nebo PIN")
    return r[0]
def adm(a):
    if a!=ADM:raise HTTPException(401,"Špatné admin heslo")
def ready(t):
    if t['cool']>time.time():raise HTTPException(429,"Tým má cooldown")
    e=cfg()['end']
    if e and time.time()>e:raise HTTPException(400,"Hra skončila")
app=FastAPI()
@app.get("/api/state")
def state():
    T=q("select id,name,color,cool from teams");Dd=q("select * from districts order by n");S=q("select * from score")
    for d in Dd:d['pts']={s['team']:s['pts'] for s in S if s['n']==d['n']};d['owner']=owner(d['n'])
    for t in T:
        o=[d for d in Dd if d['owner']==t['id']];t['count']=len(o);t['area']=round(sum(d['area'] for d in o),2);t['owned']=[d['n'] for d in o]
    return dict(now=int(time.time()),teams=T,districts=Dd,cfg=cfg(),log=q("select * from log order by id desc limit 100"))
@app.get("/api/stream")
async def stream():
    async def g():
        last=-1
        while True:
            if V[0]!=last:last=V[0];yield f"data: {last}\n\n"
            else:yield ": k\n\n"
            await asyncio.sleep(1)
    return StreamingResponse(g(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
@app.get("/api/geo")
def geo():
    p=os.path.join(os.path.dirname(DB),"praha.geojson")
    if os.path.exists(p):return FileResponse(p,media_type="application/json")
    raise HTTPException(404)
@app.post("/api/login")
def login(b:dict,x_team:int=Header(None),x_pin:str=Header("")):
    t=auth(x_team,x_pin);deal(t['id']);log(f"{b.get('name','Hráč')[:30]} se připojil(a) k týmu {t['name']}",t['id']);return {"ok":1}
@app.get("/api/hand")
def hand(x_team:int=Header(None),x_pin:str=Header("")):
    t=auth(x_team,x_pin);deal(t['id'])
    return dict(cool=t['cool'],cards=q("select c.* from hand h join cards c on c.id=h.card where h.team=?",t['id']))
@app.post("/api/complete")
def complete(b:dict,x_team:int=Header(None),x_pin:str=Header("")):
    t=auth(x_team,x_pin);ready(t);i=t['id']
    c=q("select c.* from hand h join cards c on c.id=h.card where h.team=? and c.id=?",i,b['card'])
    n=int(b['n']);p=max(0,int(b['pts']))
    if not c or not 1<=n<=22:raise HTTPException(400,"Neplatný úkol nebo obvod")
    before=owner(n)
    db.execute("insert into score values(?,?,?) on conflict(team,n) do update set pts=pts+?",(i,n,p,p))
    db.execute("delete from hand where team=? and card=?",(i,c[0]['id']));db.execute("insert into done values(?,?)",(i,c[0]['id']))
    deal(i);txt=f"{t['name']} splnil(a) „{c[0]['title']}“ (+{p} b.) v Praha {n}"
    if owner(n)==i and before!=i:txt+=" a přebírá vedení!"
    if b.get('note'):txt+=f" – {b['note'][:140]}"
    log(txt,i,n,p);return {"ok":1}
@app.post("/api/discard")
def discard(b:dict,x_team:int=Header(None),x_pin:str=Header("")):
    t=auth(x_team,x_pin);ready(t);c=cfg();i=t['id']
    if not q("select 1 from hand where team=? and card=?",i,b['card']):raise HTTPException(400,"Karta není na ruce")
    db.execute("delete from hand where team=? and card=?",(i,b['card']));db.execute("insert into done values(?,?)",(i,b['card']));deal(i)
    if c['discard_mode']=='return':db.execute("delete from done where team=? and card=?",(i,b['card']))
    else:db.execute("update teams set cool=? where id=?",(int(time.time())+c['discard_cd'],i))
    log(f"{t['name']} zahodil(a) kartu",i);return {"ok":1}
@app.post("/api/mulligan")
def mulligan(x_team:int=Header(None),x_pin:str=Header("")):
    t=auth(x_team,x_pin);ready(t);c=cfg();i=t['id']
    db.execute("delete from hand where team=?",(i,))
    if c['mull_pen']:db.execute("update score set pts=max(0,pts-?) where team=? and n=(select n from score where team=? order by pts desc limit 1)",(c['mull_pen'],i,i))
    db.execute("update teams set cool=? where id=?",(int(time.time())+c['mull_cd'],i));deal(i)
    log(f"{t['name']} vyměnil(a) celou ruku"+(f" (−{c['mull_pen']} b.)" if c['mull_pen'] else ""),i);return {"ok":1}
# ---- admin ----
@app.get("/api/admin/check")
def chk(x_admin:str=Header("")):adm(x_admin);return {"ok":1}
@app.get("/api/admin/teams")
def get_teams(x_admin:str=Header("")):adm(x_admin);return q("select id,name,color,pin from teams")
@app.put("/api/admin/teams")
def put_teams(b:list,x_admin:str=Header("")):
    adm(x_admin);ids=[]
    for t in b:
        if t.get('id'):db.execute("update teams set name=?,color=?,pin=? where id=?",(t['name'],t['color'],t['pin'],t['id']));ids.append(t['id'])
        else:ids.append(db.execute("insert into teams(name,color,pin) values(?,?,?)",(t['name'],t['color'],t['pin'])).lastrowid)
    ph=",".join("?"*len(ids))
    for tb,col in(("teams","id"),("hand","team"),("done","team"),("score","team")):db.execute(f"delete from {tb} where {col} not in ({ph})",ids)
    db.commit();V[0]+=1;return {"ok":1}
@app.put("/api/admin/cfg")
def put_cfg(b:dict,x_admin:str=Header("")):
    adm(x_admin)
    for k,v in b.items():
        if k in D0:db.execute("insert into cfg values(?,?) on conflict(k) do update set v=?",(k,str(v),str(v)))
    db.commit();V[0]+=1;return {"ok":1}
@app.get("/api/admin/cards")
def exp(x_admin:str=Header("")):adm(x_admin);return q("select title,descr,pts,cat,var from cards")
@app.post("/api/admin/cards")
def imp(b:dict,x_admin:str=Header("")):
    adm(x_admin)
    try:rows=json.loads(b['data']) if b['fmt']=='json' else list(csv.DictReader(io.StringIO(b['data'])))
    except Exception:raise HTTPException(400,"Soubor nelze přečíst")
    if b.get('replace'):
        for tb in("cards","hand","done"):db.execute(f"delete from {tb}")
    for r in rows:db.execute("insert into cards(title,descr,pts,cat,var) values(?,?,?,?,?)",(r['title'],r.get('descr',''),int(r.get('pts') or 0),r.get('cat',''),int(r.get('var') or 0)))
    db.commit()
    for t in q("select id from teams"):deal(t['id'])
    return {"n":len(rows)}
@app.post("/api/admin/adjust")
def adjust(b:dict,x_admin:str=Header("")):
    adm(x_admin);d=int(b['delta'])
    db.execute("insert into score values(?,?,?) on conflict(team,n) do update set pts=max(0,pts+?)",(b['team'],b['n'],max(0,d),d))
    log(f"Admin upravil body: {d:+d} b. v Praha {b['n']}",b['team'],b['n'],d);return {"ok":1}
@app.post("/api/admin/cooldown")
def cd(b:dict,x_admin:str=Header("")):adm(x_admin);x("update teams set cool=0 where id=?",b['team']);return {"ok":1}
@app.delete("/api/admin/log/{i}")
def dl(i:int,x_admin:str=Header("")):adm(x_admin);x("delete from log where id=?",i);return {"ok":1}
@app.put("/api/admin/district")
def dd(b:dict,x_admin:str=Header("")):adm(x_admin);x("update districts set area=? where n=?",float(b['area']),b['n']);return {"ok":1}
@app.post("/api/admin/reset")
def reset(x_admin:str=Header("")):
    adm(x_admin)
    for tb in("hand","done","score","log"):db.execute(f"delete from {tb}")
    db.execute("update teams set cool=0");db.commit()
    for t in q("select id from teams"):deal(t['id'])
    V[0]+=1;return {"ok":1}
@app.get("/")
@app.get("/admin")
def index():return FileResponse("static/index.html")
app.mount("/static",StaticFiles(directory="static"),name="static")
