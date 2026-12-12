from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime,timezone,timedelta
import re
p=Path(__file__).resolve().parents[1]/'AudiConnect.Web/wwwroot'
html=re.sub(r'<script\b[^>]*>\s*</script>|<link\b[^>]*>','',(p/'index.html').read_text())
now=datetime.now(timezone.utc);stamp=now.isoformat();records=[]
for i,(km,kwh) in enumerate([(38,6.23),(25,4.31),(20,3.33),(92,14.15),(12,2.4)]):
 records.append(dict(kind='trip_short',endAt=(now-timedelta(days=i)).isoformat(),distanceKm=km,energyKwh=kwh,efficiencyKmPerKwh=km/kwh,averageSpeedKmh=40,durationMinutes=45,startOdometerKm=2000-i*100,endOdometerKm=2000-i*100+km,conflict=False))
records.extend([dict(kind='trip_long',endAt=(now-timedelta(hours=2)).isoformat(),distanceKm=800,energyKwh=140,startOdometerKm=1000,endOdometerKm=1800,durationMinutes=1800,conflict=False),dict(kind='trip_long',endAt=stamp,distanceKm=850,energyKwh=150,startOdometerKm=1000,endOdometerKm=1850,durationMinutes=1900,averageSpeedKmh=26.84,conflict=False)])
state={'mode':'live','controlsEnabled':False,'vehicleConfigured':True,'busy':False,'recoveryRequired':False,'observation':{'battery':60,'state':'off'},'camper':{'sessionId':None,'phase':'idle','active':False,'totalMinutes':0,'minBatteryPercent':None,'cycles':0,'remainingSeconds':0,'nextCheckAt':None,'reason':None,'cleanupError':None,'stopConfirmed':False,'roundRemainingSeconds':None}}
response={'mapsEmbedKey':'synthetic-test-only','csrf':'test','status':state,'auth':{'hasTokens':True,'blocked':False,'displayName':'Demo'},'snapshot':{'savedAt':stamp,'fields':[{'id':'position_lat','group':'position','label':'停車位置緯度','path':'/data/parkingposition/data/lat','display':'25.01 度','number':25.01,'capturedAt':stamp,'quality':'ok'},{'id':'position_lon','group':'position','label':'停車位置經度','path':'/data/parkingposition/data/lon','display':'121.01 度','number':121.01,'capturedAt':stamp,'quality':'ok'}],'complete':True,'errors':[]}}
with sync_playwright() as w:
 b=w.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=b.new_page(viewport={'width':1280,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html);page.add_style_tag(content=(p/'site.css').read_text());page.evaluate('''data=>{window.testResponse=data.status;window.testTrips=data.trips;window.testRequests=[];window.fetch=async (url,opts)=>{testRequests.push([url,opts?.method||'GET']);return {ok:true,json:async()=>url.startsWith('/api/trips?')?{records:testTrips,mode:'Live',truncated:false}:testResponse};};window.saved={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>saved[k]??null,setItem:(k,v)=>saved[k]=v}});}''',{'status':response,'trips':records})
 for s in ['theme.js','app.js','tabs.js','trips.js']:page.add_script_tag(content=(p/s).read_text())
 page.locator('#tab-guard').click();assert page.locator('#fields').get_by_text('停車位置緯度').count()==0;assert page.locator('#parking iframe').count()==0
 page.locator('#tab-parking').click();page.wait_for_selector('#parkingLocationFrame iframe',state='attached');assert page.locator('#parkingChargeFrame iframe').count()==1
 assert 'q=25.01%2C121.01' in page.locator('#parkingLocationFrame iframe').get_attribute('src');assert 'center=25.01%2C121.01' in page.locator('#parkingChargeFrame iframe').get_attribute('src');assert page.locator('#parkingRaw').is_hidden();page.locator('#parkingMore summary').click();assert page.locator('#parkingRaw').is_visible();page.locator('#parkingMore summary').click()
 page.evaluate("window.oldParkingFrame=document.querySelector('#parkingLocationFrame iframe');window.oldChargeFrame=document.querySelector('#parkingChargeFrame iframe')");page.evaluate('update()');assert page.evaluate("oldParkingFrame===document.querySelector('#parkingLocationFrame iframe')&&oldChargeFrame===document.querySelector('#parkingChargeFrame iframe')")
 page.locator('#parkingZoom').select_option('13');assert 'zoom=13' in page.locator('#parkingChargeFrame iframe').get_attribute('src');assert page.evaluate("oldParkingFrame===document.querySelector('#parkingLocationFrame iframe')&&oldChargeFrame!==document.querySelector('#parkingChargeFrame iframe')")
 for width in [1280,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for theme in ['white','dark','racing']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme);assert page.locator('#parking').is_visible()
 page.evaluate("testResponse.mapsEmbedKey=''");page.evaluate('update()');assert page.locator('#parking iframe').count()==0;assert page.locator('#parkingMapExternal').is_visible();assert '尚未設定' in page.locator('#parkingMapNotice').inner_text()
 page.evaluate("testResponse.mapsEmbedKey='synthetic-test-only';testResponse.status.mode='simulation'");page.evaluate('update()');assert page.locator('#parking iframe').count()==0;assert page.locator('#parkingMaps').is_hidden()
 page.evaluate("testResponse.status.mode='live'");page.evaluate('update()');assert page.locator('#parking iframe').count()==2
 page.evaluate("testResponse.auth.blocked=true");page.evaluate('update()');assert page.locator('#parking iframe').count()==0;assert page.locator('#parkingMaps').is_hidden();page.evaluate("testResponse.auth.blocked=false");page.evaluate('update()');assert page.locator('#parking iframe').count()==2
 page.locator('#tab-trips').click();assert page.locator('#parking iframe').count()==0;page.set_viewport_size({'width':1280,'height':900});page.locator('#tripPreset').select_option('week');page.wait_for_function("document.getElementById('tripCount').textContent==='5'");assert page.locator('#tripKm').inner_text()=='187 km';assert page.locator('#tripRows tr').count()==5;assert page.locator('#tripDistanceChart svg').count()==1
 assert page.locator('#tripRate').input_value()=='2.3';assert page.locator('#tripCost').inner_text()=='69.97 元';page.locator('#tripRate').fill('5');assert page.locator('#tripCost').inner_text()=='152.1 元';assert page.locator('#tripCostKm').inner_text()=='0.81 元/km';page.locator('#tripKind').select_option('trip_long');assert page.locator('#tripRows tr').count()==2;assert '850' in page.locator('#tripRows').inner_text();assert page.locator('#tripKm').inner_text()=='850 km';assert page.locator('#tripDeltaKm').inner_text()=='50 km';assert page.locator('#tripDeltaEnergy').inner_text()=='10 kWh';assert page.locator('#tripCost').inner_text()=='750 元';assert page.locator('#tripDeltaCost').inner_text()=='50 元'
 page.locator('#tripKind').select_option('trip_short');page.locator('[data-trip-sort="distanceKm"]').click();assert '92' in page.locator('#tripRows tr').first.inner_text()
 with page.expect_download() as dl:page.locator('#tripExport').click()
 assert dl.value.suggested_filename.endswith('.csv')
 for width in [1280,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  for theme in ['white','dark','racing']:
   page.evaluate('(t)=>document.documentElement.dataset.theme=t',theme);assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,theme);assert page.locator('#trips').is_visible()
 page.set_viewport_size({'width':1280,'height':900});page.evaluate("document.documentElement.dataset.theme='white'");page.locator('#tripKind').select_option('trip_long');page.locator('#tripRate').fill('2.3');pass
 assert not errors,errors;assert page.evaluate("testRequests.every(r=>r[1]==='GET'||(r[0]==='/api/vehicle/identity'&&r[1]==='POST'))");b.close();print('PASS trip tab, summary, long separation, sorting, CSV download, parking tab, 18 theme/viewport checks; no control requests or browser errors')
