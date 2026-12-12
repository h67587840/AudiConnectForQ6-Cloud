using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
namespace AudiConnect;

// Fixed diagnostic vocabulary only. Unknown service IDs and free text are never exported.
public sealed record CapabilityDiagnostic(int Index,string? Service,int[] Status,bool? UserDisablingAllowed);
public sealed record AccessRequestDiagnostic(string? Status,string? Operation,int? Group,string? InfoCode,string? ErrorCode);
public sealed record AccessPollDiagnostic(int Poll,DateTimeOffset At,int? PendingHttp,int? Count,bool? Matched,string CloudState,string? ErrorCode,int? VehicleHttp,string? LockState,DateTimeOffset? CapturedAt,string ReadResult,bool Confirmed,AccessRequestDiagnostic[] Requests);
public sealed record DriveProbeJob(string Job,int? HttpStatus,string Result,string? ErrorCode);
public sealed record DriveProbeSnapshot(string Label,DateTimeOffset At,DriveProbeJob[] Jobs,DiagnosticReport Report);
public sealed record DriveProbeRequest(string Label,bool Confirmed);
public static class DeepDiagnosticProjection
{
    static readonly HashSet<string> Services=new((LiveBackend.Jobs+",ignition,parkingBrake,batteryHealthState,vehicleWakeup,vehicleStatus,vehiclePosition,parkingposition,tripStatistics,remoteLock,remoteUnlock,remoteClimatisation,remoteCharging,honkAndFlash,vehicleHealth,vehicleHealthReport,vehicleHealthState,vehicleInformation,vehicleDetails,onlineRemoteUpdate,onlineTrafficInformation,onlineNavigation,onlineDestinationImport,onlineRadio,onlineMedia,onlineVoiceControl,personalization,chargingSettings,chargingStatus,climatisationSettings,climatisationStatus,accessStatus,doorLockStatus,driveReady,remoteAccess,remoteVehicleStatus,remoteVehiclePosition").Split(','),StringComparer.Ordinal);
    public static int? Integer(JsonNode? node){var n=Rules.Num(node,0,999999);return n.HasValue&&n.Value==Math.Truncate(n.Value)?(int)n.Value:null;}
    public static string? SafeCode(JsonNode? node){var s=Rules.Str(node)??node?.ToJsonString();return s!=null&&(Regex.IsMatch(s,@"\A(?:[0-9]{1,10}|E:[A-Z]{1,6}(?:\.[A-Z0-9]{1,8}){1,4})\z")||s is "ignitionOn" or "ignitionOff" or "ignition_on" or "ignition_off" or "vehicle_running" or "vehicleRunning" or "driveReady" or "access_denied" or "invalid_token" or "insufficient_scope")?s:null;}
    // Free-form info can echo credentials. Keep only fixed enums or structured E: codes.
    public static string? InfoCode(JsonNode? node){var s=SafeCode(node);return s!=null&&!char.IsDigit(s[0])?s:null;}
    public static string? Enum(JsonNode? node,params string[] values){var s=Rules.Str(node);return s!=null&&values.Contains(s,StringComparer.OrdinalIgnoreCase)?s:null;}
    public static CapabilityDiagnostic[] Capabilities(JsonNode? root){
        if(Rules.At(root,"userCapabilities/capabilitiesStatus/value") is not JsonArray a)return [];
        return a.Take(250).Select((c,i)=>{var id=Rules.Str(Rules.At(c,"id"))??Rules.Str(Rules.At(c,"capabilityId"));var status=Rules.At(c,"status") as JsonArray;return new CapabilityDiagnostic(i,id!=null&&Services.Contains(id)?id:null,status?.Take(16).Select(Integer).Where(n=>n.HasValue).Select(n=>n!.Value).ToArray()??[],Rules.At(c,"userDisablingAllowed") is JsonValue b&&b.TryGetValue<bool>(out var allowed)?allowed:null);}).ToArray();
    }
    public static AccessRequestDiagnostic[] AccessRequests(JsonNode? root,string? id=null){
        if(Rules.At(root,"access/accessStatus/requests") is not JsonArray a)return [];
        return a.Where(r=>id==null||Rules.Str(Rules.At(r,"requestId"))==id||Rules.Str(Rules.At(r,"vcfRequestId"))==id).Take(20).Select(r=>new AccessRequestDiagnostic(Enum(Rules.At(r,"status"),"successful","in_progress","pending","queued","failed","failure","rejected","error","cancelled","canceled","timeout","timed_out"),Enum(Rules.At(r,"operation"),"lock","unlock","access_lock","access_unlock"),Integer(Rules.At(r,"group")),InfoCode(Rules.At(r,"info")),SafeCode(Rules.At(r,"error/code"))??SafeCode(Rules.At(r,"code")))).ToArray();
    }
    public static string? JobError(JsonNode? node){if(node is not JsonObject obj)return null;foreach(var p in obj){if(p.Key=="error"&&p.Value is JsonObject err){var c=SafeCode(err["code"]);if(c!=null)return c;}if(p.Value is JsonObject){var c=JobError(p.Value);if(c!=null)return c;}}return null;}
    public static bool HasError(JsonNode? node)=>node is JsonObject obj?obj.Any(p=>((p.Key is "error" or "errors")&&p.Value!=null&&p.Value.ToJsonString() is not ("{}" or "[]" or "false" or "0" or "\"\""))||HasError(p.Value)):node is JsonArray a&&a.Any(HasError);
}
// Explicit, bounded, read-only probes. An unsupported optional job must not revoke normal read permission.
public sealed class DriveProbeService(AudiProtocol protocol,TokenVault vault,VehicleIdentity identity,ApiDiagnostics diagnostics)
{
    public static readonly string[] Jobs=["userCapabilities","access","readiness","ignition","parkingBrake"];
    public async Task<DriveProbeSnapshot> Capture(string label,CancellationToken ct){
        if(label is not ("on" or "off"))throw new AudiException("invalid_request");
        if(!diagnostics.BeginProbe())throw new AudiException("probe_cooldown");
        var vin=identity.Get()??throw new AudiException("configure_vehicle_first");var (market,access)=await vault.Get(ct);
        var baseUrl=AudiProtocol.ValidateBase(market.BaseUrl)+"/vehicles/"+Uri.EscapeDataString(vin)+"/selectivestatus?jobs=";
        var combined=new JsonObject();var results=new List<DriveProbeJob>();var requests=new List<DiagnosticRequest>();var errors=new List<string>();
        using var deadline=CancellationTokenSource.CreateLinkedTokenSource(ct);deadline.CancelAfter(TimeSpan.FromSeconds(45));bool stop=false;
        foreach(var job in Jobs){
            int? http=null;string result="not_returned";string? code=null;var quota=new Dictionary<string,string>();
            if(stop||deadline.IsCancellationRequested)result="not_attempted";
            else try{
                var (status,body)=await protocol.Send("GET",baseUrl+job,token:access,ct:deadline.Token,diagnostics:(s,q)=>{http=s;quota=q;},rawResponse:diagnostics.RawCapture("GET","drive-probe/"+label+"/selectivestatus?jobs="+job));http=status;
                var item=Rules.At(body,job);code=DeepDiagnosticProjection.JobError(item)??DeepDiagnosticProjection.SafeCode(Rules.At(body,"error/code"));
                if(status is >=200 and <300 && item!=null){combined[job]=item.DeepClone();result=DeepDiagnosticProjection.HasError(item)?"partial_error":"returned";}
                else if(status==401){result="authorization_required";stop=true;}
                else if(status==403)result="access_denied";
                else if(status==429){result="rate_limited";stop=true;}
                else if(status==404)result="not_available";
                else if(status is <200 or >=300)result="request_rejected";
            }catch(OperationCanceledException) when(!ct.IsCancellationRequested){result="read_deadline";stop=true;}
            catch(AudiException e){result=e.Code;if(http is 401 or 429)stop=true;}
            if(result!="returned")errors.Add(job+":"+result);
            results.Add(new(job,http,result,code));requests.Add(new(job,http,result,quota));
        }
        int? parkingHttp=null;string parkingResult="not_attempted";var parkingQuota=new Dictionary<string,string>();
        if(!stop&&!deadline.IsCancellationRequested)try{
            var parkingUrl=AudiProtocol.ValidateBase(market.BaseUrl)+"/vehicles/"+Uri.EscapeDataString(vin)+"/parkingposition";
            var (status,body)=await protocol.Send("GET",parkingUrl,token:access,ct:deadline.Token,diagnostics:(h,q)=>{parkingHttp=h;parkingQuota=q;},rawResponse:diagnostics.RawCapture("GET","drive-probe/"+label+"/parkingposition"));
            parkingHttp=status;parkingResult=status==204?"no_content":status==200?"returned":"request_rejected";
        }catch(OperationCanceledException) when(!ct.IsCancellationRequested){parkingResult="read_deadline";}catch(AudiException e){parkingResult=e.Code;}
        results.Add(new("parkingposition",parkingHttp,parkingResult,null));requests.Add(new("parkingposition",parkingHttp,parkingResult,parkingQuota));
        ct.ThrowIfCancellationRequested();
        var report=ApiDiagnostics.Build(new(){{"selectivestatus",combined}},requests,Jobs,errors,[],[]);
        var snapshot=new DriveProbeSnapshot(label,DateTimeOffset.UtcNow,results.ToArray(),report);diagnostics.SaveProbe(snapshot);return snapshot;
    }
}
