using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Net.Http;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
namespace AudiConnect;
public sealed record DiagnosticRequest(string Source, int? HttpStatus, string Result, Dictionary<string,string> QuotaHeaders);
public sealed record DiagnosticJob(string Name,string Result);
public sealed record DiagnosticField(string Path,string Type,string Coverage);
public sealed record DiagnosticReport(DateTimeOffset CapturedAt, DiagnosticRequest[] Requests, DiagnosticJob[] Jobs, DiagnosticField[] Fields, Dictionary<string,JsonNode> Structure, bool Truncated, Dictionary<string,JsonNode>? DriveEvidence = null, DoorAccessEvidence? AccessEvidence = null, CapabilityDiagnostic[]? Capabilities = null, AccessRequestDiagnostic[]? AccessRequests = null);
// These facts describe a read response, not authorization to write. Only allowlisted capability service IDs and typed diagnostic values are exported.
public sealed record DoorAccessEvidence(bool AccessStatusReturned,bool DoorLockStateRecognized,bool UserCapabilitiesReturned,bool AccessCapabilityListed,string WriteSupport="unverified");
// The normal report remains redacted; raw capture is a separate explicit local session.
public sealed record RawCaptureRequest(string Action,bool Confirmed);
public sealed record RawCaptureStatus(bool Active,DateTimeOffset? StartedAt,int Count,long Bytes,string? StopReason);
public sealed record RawVehicleResponse(DateTimeOffset At,string Method,string Source,int HttpStatus,string BodyText);
public sealed record RawCaptureExport(RawCaptureStatus Capture,RawVehicleResponse[] Responses);
public sealed class ApiDiagnostics
{
    readonly object sync=new(); DiagnosticReport? latest; readonly Queue<CommandDiagnostic> commands=new(); readonly Dictionary<string,DriveProbeSnapshot> probes=new(); DateTimeOffset lastProbe=DateTimeOffset.MinValue;
    const long RawLimit=32_000_000; const int RawCountLimit=1000;
    readonly List<RawVehicleResponse> rawResponses=new(); bool rawActive; long rawBytes; long rawGeneration; DateTimeOffset? rawStarted; string? rawStop;
    RawCaptureStatus RawStatusLocked()=>new(rawActive,rawStarted,rawResponses.Count,rawBytes,rawStop);
    public RawCaptureStatus RawStatus(){lock(sync)return RawStatusLocked();}
    void ClearRawLocked(){rawGeneration++;rawResponses.Clear();rawBytes=0;rawActive=false;rawStarted=null;rawStop=null;}
    public RawCaptureStatus StartRaw(){lock(sync){ClearRawLocked();rawStarted=DateTimeOffset.UtcNow;rawActive=true;return RawStatusLocked();}}
    public RawCaptureStatus StopRaw(){lock(sync){if(rawActive){rawActive=false;rawGeneration++;rawStop="user_stopped";}return RawStatusLocked();}}
    public RawCaptureStatus ClearRaw(){lock(sync){ClearRawLocked();return RawStatusLocked();}}
    public RawCaptureExport ExportRaw(){lock(sync)return new(RawStatusLocked(),rawResponses.ToArray());}
    // Only vehicle API call sites may attach this callback. Never capture request bodies or OAuth responses.
    public Action<int,string>? RawCapture(string method,string source){lock(sync){if(!rawActive)return null;var generation=rawGeneration;return (http,body)=>{
        lock(sync){if(!rawActive||generation!=rawGeneration)return;long size=Encoding.UTF8.GetByteCount(body);
            if(rawResponses.Count>=RawCountLimit||rawBytes+size>RawLimit){rawActive=false;rawGeneration++;rawStop="capacity_limit";return;}
            rawResponses.Add(new(DateTimeOffset.UtcNow,method,source,http,body));rawBytes+=size;
        }
    };}}
    public DiagnosticReport? Latest(){lock(sync)return latest;}
    public void Clear(){lock(sync){latest=null;commands.Clear();probes.Clear();lastProbe=DateTimeOffset.MinValue;ClearRawLocked();}}
    public bool BeginProbe(){lock(sync){var now=DateTimeOffset.UtcNow;if(now-lastProbe<TimeSpan.FromSeconds(15))return false;lastProbe=now;return true;}}
    public void SaveProbe(DriveProbeSnapshot p){lock(sync)probes[p.Label]=p;}
    public Dictionary<string,DriveProbeSnapshot> Probes(){lock(sync)return new(probes);}
    public void ClearRead(){lock(sync)latest=null;}
    public void RecordCommand(CommandDiagnostic row){lock(sync){commands.Enqueue(row);while(commands.Count>20)commands.Dequeue();}}
    public CommandDiagnostic[] Commands(){lock(sync)return commands.Reverse().ToArray();}
    public void Publish(DiagnosticReport report){lock(sync)latest=report;}
    static readonly string[] QuotaNames=["RateLimit-Limit","RateLimit-Remaining","RateLimit-Reset","X-RateLimit-Limit","X-RateLimit-Remaining","X-RateLimit-Reset","Retry-After"];
    public static Dictionary<string,string> Quota(HttpResponseMessage response){
        var result=new Dictionary<string,string>();
        foreach(var key in QuotaNames)if(response.Headers.TryGetValues(key,out var values)){
            var v=values.FirstOrDefault();
            if(long.TryParse(v,NumberStyles.None,CultureInfo.InvariantCulture,out var n)&&n>=0)result[key]=n.ToString(CultureInfo.InvariantCulture);
            else if(key=="Retry-After"&&DateTimeOffset.TryParseExact(v,"r",CultureInfo.InvariantCulture,DateTimeStyles.AssumeUniversal,out var dt))result[key]=dt.ToUniversalTime().ToString("O");
        }
        return result;
    }
    // Schema-like keys only; redact common private subtrees and dynamic identifiers.
    static bool SafeKey(string key)=>Regex.IsMatch(key,@"^[A-Za-z][A-Za-z0-9_]{0,63}$")&&!Rules.ValidVin(key)&&!Regex.IsMatch(key,@"token|secret|password|authorization|cookie|vin|vehicleid|userid|account|email|address|latitude|longitude|location|coordinate|position|serial|licenseplate|registration|phone|name$|profileid|^id$",RegexOptions.IgnoreCase)&&!Regex.IsMatch(key,@"[0-9]{5,}|[A-Fa-f0-9]{20,}");
    static bool Matches(string pattern,string path){var a=pattern.Split('/');var b=path.Split('/');return a.Length<=b.Length&&a.Select((p,i)=>p==b[i]||p=="*"&&int.TryParse(b[i],out _)).All(x=>x)&&(a.Length==b.Length||b.Skip(a.Length).All(p=>int.TryParse(p,out _)));}
    public static DiagnosticReport Build(Dictionary<string,JsonNode> sources,List<DiagnosticRequest> requests,IEnumerable<string> jobs,List<string> errors,IEnumerable<FieldValue> projected,string[] patterns){
        var fields=new List<DiagnosticField>();var structure=new Dictionary<string,JsonNode>();var actual=projected.Select(f=>f.Path).ToArray();int budget=3500;bool truncated=false;
        void Record(string path,string type,string coverage){if(fields.Count<1500)fields.Add(new(path,type,coverage));else truncated=true;}
        JsonNode Walk(JsonNode? node,string path,int depth){
            if(--budget<0||depth>24){truncated=true;return JsonValue.Create("[截斷]")!;}
            if(node is JsonObject obj){var output=new JsonObject();int hidden=0;foreach(var pair in obj){if(budget<=0){truncated=true;break;}if(!SafeKey(pair.Key)){hidden++;continue;}output[pair.Key]=Walk(pair.Value,path+"/"+pair.Key,depth+1);}if(hidden>0){output["[敏感或動態欄位]"]=JsonValue.Create("[已遮蔽 "+hidden+" 項]");Record(path+"/[敏感或動態欄位]","redacted","redacted");}if(obj.Count==0)Record(path,"object","metadata");return output;}
            if(node is JsonArray arr){var output=new JsonArray();for(int i=0;i<Math.Min(arr.Count,100)&&budget>0;i++)output.Add(Walk(arr[i],path+"/"+i,depth+1));if(output.Count<arr.Count){truncated=true;output.Add("[截斷]");}if(arr.Count==0)Record(path,"array",actual.Any(p=>Matches(p,path))?"mapped":patterns.Any(p=>Matches(p,path))?"declared":"unknown");return output;}
            var type=node==null?"null":node is JsonValue v&&v.TryGetValue<bool>(out _)?"boolean":Rules.Str(node)!=null?"string": "number";
            var coverage=actual.Any(p=>Matches(p,path))?"mapped":patterns.Any(p=>Matches(p,path))?"declared":path.EndsWith("Timestamp",StringComparison.OrdinalIgnoreCase)?"metadata":"unknown";
            Record(path,type,coverage);return JsonValue.Create("["+type+" 已遮蔽]")!;
        }
        foreach(var pair in sources)structure[pair.Key]=Walk(pair.Value,"/data/"+pair.Key,0);
        var jobList=jobs.Select(job=>new DiagnosticJob(job,errors.Contains(job+":partial_error")?"partial_error":errors.Contains(job+":not_returned")?"not_returned":sources.TryGetValue("selectivestatus",out var root)&&Rules.At(root,job)!=null?"returned":"not_returned")).ToArray();
        sources.TryGetValue("selectivestatus",out var selective);
        var accessStatus=Rules.At(selective,"access/accessStatus/value");
        var capabilities=Rules.At(selective,"userCapabilities/capabilitiesStatus/value") as JsonArray;
        var accessEvidence=new DoorAccessEvidence(accessStatus is JsonObject,Rules.Str(Rules.At(accessStatus,"doorLockStatus")) is "locked" or "unlocked",capabilities!=null,capabilities?.Any(c=>Rules.Str(Rules.At(c,"id"))=="access")==true);
        return new(DateTimeOffset.UtcNow,requests.ToArray(),jobList,fields.ToArray(),structure,truncated,DriveStatusMapping.Evidence(selective),accessEvidence,DeepDiagnosticProjection.Capabilities(selective),DeepDiagnosticProjection.AccessRequests(selective));
    }
}
