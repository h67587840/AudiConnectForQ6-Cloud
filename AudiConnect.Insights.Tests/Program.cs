using AudiConnect;
using System.Text.Json.Nodes;
using System.Text.Json;
void Check(bool value,string label){if(!value)throw new Exception(label);Console.WriteLine("PASS: "+label);}
var at=DateTimeOffset.Parse("2026-12-01T00:00:00Z");
var source=JsonNode.Parse("""{"charging":{"plugStatus":{"value":{"carCapturedTimestamp":"2026-12-01T00:00:00Z","ledColor":"green"}},"chargingStatus":{"value":{"carCapturedTimestamp":"2026-12-01T00:00:00Z","chargingScenario":"immediate"}}},"climatisation":{"climatisationSettings":{"value":{"climatisationMode":"comfort"}}},"vehicleHealthWarnings":{"warningLights":{"value":{}}},"userCapabilities":{"capabilitiesStatus":{"value":[{"id":"climatisation","expirationDate":"2028-01-01","userDisablingAllowed":true,"status":[0,1]},{"id":"WAUZZZ12345678901","userDisablingAllowed":false}]}}}""");
var fields=VehicleInsights.Project(source,at);
Check(fields.Any(x=>x.Id=="charge_led"&&x.Display=="綠色"&&x.CapturedAt==at),"LED");
Check(fields.Any(x=>x.Id=="climate_mode"&&x.Display=="舒適模式"),"climate mode");
Check(fields.Any(x=>x.Id=="health_warnings"&&x.Quality=="unrecognized"),"empty warnings not confirmed healthy");
Check(fields.Any(x=>x.Id=="capability_expiry_0"&&x.Display=="2028-01-01"),"expiry");
Check(!JsonSerializer.Serialize(fields).Contains("WAUZZZ12345678901"),"VIN rejected");
FieldValue F(string id,string display,double? n=null,DateTimeOffset? stamp=null,string quality="ok")=>new(id,"/test/"+id,"energy",id,display,n,stamp??at,quality);
var snap=new Snapshot(at.AddMinutes(1),new("off",at,60,at,0),[F("charging","充電中"),F("charge_power","7 kW",7),F("battery","60 %",60),F("charge_type","交流 AC"),F("plug","已連接")],true,[]);
var sample=ChargeProjection.FromSnapshot(snap);Check(sample?.PowerKw==7&&sample.Soc==60&&sample.Type=="AC","charge projection");
var old=snap with{Fields=[F("charging","充電中"),F("charge_power","7 kW",7,at.AddMinutes(-1))]};Check(ChargeProjection.FromSnapshot(old)?.PowerKw==null,"power timestamp must agree");
var bad=snap with{Fields=[F("charging","充電中"),F("plug","未連接")]};Check(ChargeProjection.FromSnapshot(bad)?.State=="unknown","conflicting plug state");
var dir=Path.Combine(Path.GetTempPath(),"audi-insights-test-"+Guid.NewGuid().ToString("N"));try{using var data=new PrivateData(dir);using var ledger=new Ledger(data);ledger.Save(snap);ledger.Save(snap);Check(ledger.Charges(at.AddHours(-1),at.AddHours(1)).Records.Count==1,"SQLite deduplication");ledger.Reset();Check(ledger.Charges(at.AddHours(-1),at.AddHours(1)).Records.Count==0,"reset clears charges");}finally{if(Directory.Exists(dir))Directory.Delete(dir,true);}
