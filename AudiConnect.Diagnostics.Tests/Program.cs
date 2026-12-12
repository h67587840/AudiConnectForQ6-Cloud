using AudiConnect;
using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
void Check(bool condition,string name){if(!condition)throw new Exception(name);Console.WriteLine("PASS: "+name);}
var raw=JsonNode.Parse("""{"charging":{"batteryStatus":{"value":{"currentSOC_pct":70,"newMeasurement":42,"newState":"private-free-text","accessToken":"secret-token","latitude":24.1,"longitude":120.9,"carCapturedTimestamp":"2026-12-01T01:00:00Z"}}},"WAUZZZ12345678901":{"secret":"hidden"},"lvBattery":{"state":true}}""")!;
using var response=new HttpResponseMessage(HttpStatusCode.OK);response.Headers.TryAddWithoutValidation("X-RateLimit-Remaining","17");response.Headers.TryAddWithoutValidation("Authorization","Bearer secret-token");response.Headers.TryAddWithoutValidation("X-RateLimit-Limit","not-numeric-secret");
var quota=ApiDiagnostics.Quota(response);Check(quota.Count==1&&quota["X-RateLimit-Remaining"]=="17","quota allowlist and numeric validation");
var source=new Dictionary<string,JsonNode>{{"selectivestatus",raw}};
var field=new FieldValue("battery","/data/selectivestatus/charging/batteryStatus/value/currentSOC_pct","energy","電量","70 %",70,null,"ok");
var report=ApiDiagnostics.Build(source,[new("selectivestatus",200,"returned",quota)],["charging","lvBattery","access"],["lvBattery:partial_error","access:not_returned"],[field],[field.Path,"/data/selectivestatus/lvBattery/state"]);
Check(report.Fields.Any(f=>f.Path==field.Path&&f.Coverage=="mapped"),"actual output path");Check(report.Fields.Any(f=>f.Path.EndsWith("/newMeasurement")&&f.Coverage=="unknown"),"unknown path");Check(report.Fields.Any(f=>f.Path.EndsWith("/lvBattery/state")&&f.Coverage=="declared"),"declared not projected");Check(report.Jobs.Select(j=>j.Result).SequenceEqual(new[]{"returned","partial_error","not_returned"}),"job outcomes");
var json=JsonSerializer.Serialize(report);foreach(var forbidden in new[]{"secret-token","private-free-text","WAUZZZ12345678901","latitude","longitude","24.1","120.9","accessToken","not-numeric-secret"})Check(!json.Contains(forbidden),"redaction: "+forbidden);
var cache=new ApiDiagnostics();cache.Publish(report);Check(cache.Latest()!=null,"publish");cache.Clear();Check(cache.Latest()==null,"clear");
var huge=new JsonArray();for(int i=0;i<200;i++)huge.Add(i);var bounded=ApiDiagnostics.Build(new(){{"selectivestatus",huge}},[],[],[],[],[]);Check(bounded.Truncated,"bounded array");
var deep=JsonNode.Parse("""{"userCapabilities":{"capabilitiesStatus":{"value":[{"id":"ignition","status":[2],"userDisablingAllowed":false},{"id":"parkingBrake","status":[]},{"id":"opaque-private-id","status":["private-info"]}]}},"ignition":{"ignitionStatus":{"value":{"ignitionOn":true,"carCapturedTimestamp":"2026-12-09T08:34:11Z","token":"private-token"}}},"parkingBrake":{"parkingBrakeStatus":{"value":{"parkingBrakeState":"applied"}}},"access":{"accessStatus":{"requests":[{"requestId":"private-request-id","status":"failed","operation":"unlock","group":4,"info":"ignitionOn"},{"requestId":"other-private-id","status":"failed","info":"private-info","spin":"1234"}]}}}""")!;
var deepReport=ApiDiagnostics.Build(new(){{"selectivestatus",deep}},[],["ignition","parkingBrake","access","userCapabilities"],[],[],[]);
Check(deepReport.Capabilities?.Length==3&&deepReport.Capabilities[0].Service=="ignition"&&deepReport.Capabilities[0].Status.SequenceEqual(new[]{2})&&deepReport.Capabilities[2].Service==null,"allowlisted capability IDs, numeric status, unknown ID masked");
Check(deepReport.DriveEvidence?["ignition/ignitionStatus/value/ignitionOn"].GetValue<bool>()==true&&deepReport.DriveEvidence.ContainsKey("parkingBrake/parkingBrakeStatus/value/parkingBrakeState"),"ON and parking brake candidate values");
Check(deepReport.AccessRequests?[0].InfoCode=="ignitionOn"&&deepReport.AccessRequests[1].InfoCode==null&&DeepDiagnosticProjection.AccessRequests(deep,"private-request-id").Length==1,"correlated access request projection");
Check(DeepDiagnosticProjection.InfoCode(JsonValue.Create("1234"))==null,"unstructured numeric info masked");
var deepJson=JsonSerializer.Serialize(deepReport);foreach(var forbidden in new[]{"opaque-private-id","private-info","private-token","private-request-id","other-private-id","1234"})Check(!deepJson.Contains(forbidden),"deep diagnostic redaction: "+forbidden);
var probeCache=new ApiDiagnostics();Check(probeCache.BeginProbe()&&!probeCache.BeginProbe(),"probe cooldown");probeCache.SaveProbe(new("on",DateTimeOffset.UtcNow,[],deepReport));Check(probeCache.Probes().Count==1,"capture retained in memory");probeCache.Clear();Check(probeCache.Probes().Count==0,"account clear removes snapshots");

var rawCache=new ApiDiagnostics();Check(rawCache.RawCapture("GET","test")==null,"raw opt-in only");rawCache.StartRaw();var rawCallback=rawCache.RawCapture("GET","drive-probe/on/ignition")!;
const string privateBody="{\"id\":\"unknown-service\",\"value\":true,\"group\":2,\"info\":\"Not Found\"}";
rawCallback(207,privateBody);Check(rawCache.ExportRaw().Responses.Single().BodyText==privateBody,"exact raw response body retained");Check(rawCache.Latest()==null,"separate from redacted report");rawCache.StopRaw();rawCallback(200,"[]");Check(rawCache.ExportRaw().Responses.Length==1,"stop ignores in-flight callbacks");rawCache.StartRaw();rawCallback(200,"old account");Check(rawCache.ExportRaw().Responses.Length==0,"new capture ignores old callbacks");rawCache.RawCapture("GET","test")!(200,"[1,2,3]");rawCache.Clear();Check(!rawCache.RawStatus().Active&&rawCache.ExportRaw().Responses.Length==0,"account clear removes raw data");

Check(ApiExplorerService.Validate(new(["ignition","state","ignition"],"on",true,true)).SequenceEqual(new[]{"ignition","state"}),"explorer job validation and deduplication");
foreach(var invalid in new ExplorerRequest[]{new(["access&jobs=ignition"],"on",false,true),new(["https://evil.invalid"],"general",false,true),new(["../access"],"off",false,true),new(["all","access"],"general",true,true),new(["state"],"unknown",false,true),new(["state"],"on",false,false),new(Enumerable.Range(0,9).Select(i=>"job"+i).ToArray(),"on",false,true),new(null,"on",false,true)}){
    bool rejected=false;try{ApiExplorerService.Validate(invalid);}catch(AudiException e){rejected=e.Code=="invalid_explorer_jobs";}Check(rejected,"explorer rejects unsafe or invalid input");
}

Check(ApiExplorerService.Validate(new(["parkingposition","ignition"],"on",false,true)).Length==2,"fixed parking endpoint allowed in independent mode");
try{ApiExplorerService.Validate(new(["parkingposition","ignition"],"off",true,true));throw new Exception("parking endpoint cannot be mixed into combined job");}catch(AudiException e){Check(e.Code=="invalid_explorer_jobs","parking combined job rejected");}
var brakeEvidence=DriveStatusMapping.Evidence(JsonNode.Parse("""{"parkingBrake":{"parkingBrakeStatus":{"value":{"value":true,"carCapturedTimestamp":"2026-12-09T10:07:52Z"}}}}"""));
Check(brakeEvidence["parkingBrake/parkingBrakeStatus/value/value"].GetValue<bool>(),"real brake boolean retained as diagnostic evidence only");
