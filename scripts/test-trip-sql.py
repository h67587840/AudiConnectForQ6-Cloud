# Exercise the exact SQL embedded in TripHistory.cs using SQLite (not C# integration).
import sqlite3,re
from pathlib import Path
s=(Path(__file__).resolve().parents[1]/'AudiConnect.Web/Services/TripHistory.cs').read_text()
schema=re.search(r'TripSchema="""(.*?)"""',s,re.S).group(1)
upsert=re.search(r'c.CommandText="""(.*?)"""',s,re.S).group(1)
c=sqlite3.connect(':memory:');c.executescript(schema)
p=dict(kind='trip_short',end='2026-12-01T00:00:00.0000000+00:00',first='2026-12-01T01:00:00.0000000+00:00',last='2026-12-01T01:00:00.0000000+00:00',km=20,kwh=None,eff=None,speed=None,min=15,start=100,finish=120,conflict=0)
def add(**kw):c.execute(upsert,{**p,**kw})
add();add();add(kwh=4,last='2026-12-01T02:00:00.0000000+00:00');add(kind='trip_long',km=200)
assert c.execute('select count(*) from TripHistory').fetchone()[0]==2
assert c.execute("select distance_km,energy_kwh,conflict from TripHistory where kind='trip_short'").fetchone()==(20,4,0)
add(km=30);assert c.execute("select distance_km,conflict from TripHistory where kind='trip_short'").fetchone()==(20,1)
add(kind='trip_long',conflict=1);assert c.execute("select conflict from TripHistory where kind='trip_long'").fetchone()[0]==1
c.execute('delete from TripHistory');assert c.execute('select count(*) from TripHistory').fetchone()[0]==0
print('PASS SQLite schema, repeated upsert, partial enrichment, distinct kinds, conflict persistence, reset')
add(kind='trip_long',end='2026-11-29T00:00:00.0000000+00:00',km=100)
add(kind='trip_long',end='2026-11-30T00:00:00.0000000+00:00',km=120,conflict=1)
add(kind='trip_long',end='2026-12-01T00:00:00.0000000+00:00',km=150)
assert c.execute("SELECT distance_km,conflict FROM TripHistory WHERE kind='trip_long' AND end_at < :from ORDER BY end_at DESC LIMIT 1",{'from':'2026-12-01T00:00:00.0000000+00:00'}).fetchone()==(120,1)
print('PASS prior long baseline preserves conflict marker')
