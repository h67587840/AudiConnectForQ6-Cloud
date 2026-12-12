import sqlite3,re
from pathlib import Path
s=(Path(__file__).resolve().parents[1]/'AudiConnect.Web/Services/ChargeHistory.cs').read_text()
schema=re.search(r'ChargeSchema="""(.*?)"""',s,re.S).group(1)
upsert=re.search(r'c.CommandText="""(.*?)"""',s,re.S).group(1)
db=sqlite3.connect(':memory:');db.executescript(schema)
def put(power=7,soc=60,state='charging',type='AC'):
 db.execute(upsert,dict(at='2026-12-01T00:00:00.0000000+00:00',seen='2026-12-01T00:10:00.0000000+00:00',state=state,power=power,soc=soc,type=type))
put(None);put();put();assert db.execute('select count(*),power_kw,conflict from ChargeHistory').fetchone()==(1,7,0)
put(8);assert db.execute('select power_kw,conflict from ChargeHistory').fetchone()==(7,1)
print('PASS: SQL deduplication, enrichment, conflict preservation')
