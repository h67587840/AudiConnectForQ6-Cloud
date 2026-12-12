using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
namespace AudiConnect;
// No connection/lock/parking heuristic is treated as ignition. Configure only a verified field.
public sealed class DriveStatusMapping(IConfiguration config)
{
    readonly string path=config["Audi:DriveStatus:Path"]?.Trim()??"";
    readonly string stampPath=config["Audi:DriveStatus:TimestampPath"]?.Trim()??"";
    readonly string on=config["Audi:DriveStatus:RunningValue"]?.Trim()??"true";
    readonly string off=config["Audi:DriveStatus:OffValue"]?.Trim()??"false";
    static bool ValidPath(string p)=>Regex.IsMatch(p,@"^(readiness|ignition)(/[A-Za-z][A-Za-z0-9_]{0,63}){1,8}$");
    public bool Configured=>ValidPath(path)&&ValidPath(stampPath)&&path.Split('/')[0]==stampPath.Split('/')[0]&&on.Length>0&&off.Length>0&&on.Length<=40&&off.Length<=40&&!string.Equals(on,off,StringComparison.OrdinalIgnoreCase);
    public string? Job=>Configured?path.Split('/')[0]:null;
    public Observation Apply(Observation observation,JsonNode? payload){
        if(!Configured)return observation;
        var job=Rules.At(payload,Job!);if(job is not JsonObject || HasError(job))return observation;
        var value=Scalar(Rules.At(payload,path));var stamp=Rules.Stamp(Rules.At(payload,stampPath));
        if(value==null||stamp==null)return observation;
        var state=string.Equals(value,on,StringComparison.OrdinalIgnoreCase)?"on":string.Equals(value,off,StringComparison.OrdinalIgnoreCase)?"off":"unknown";
        return observation with {DriveState=state,DriveAt=stamp};
    }
    static bool HasError(JsonNode? node)=>node is JsonObject obj?obj.Any(p=>((p.Key is "error" or "errors")&&p.Value!=null&&p.Value.ToJsonString() is not ("{}" or "[]" or "false" or "0" or "\"\""))||HasError(p.Value)):node is JsonArray arr&&arr.Any(HasError);
    static string? Scalar(JsonNode? node)=>node is JsonValue v&&v.TryGetValue<bool>(out var b)?(b?"true":"false"):Rules.Str(node);
    // Diagnostics intentionally retain ONLY these fixed non-identifying fields and timestamps.
    public static Dictionary<string,JsonNode> Evidence(JsonNode? payload){
        var result=new Dictionary<string,JsonNode>();
        // Inspect only candidate jobs and schema-like keys; preserve known state enums and timestamps.
        var stateKeys=new HashSet<string>(new[]{"isActive","isOnline","driveReady","isDriveReady","ignition","ignitionOn","isIgnitionOn","ignitionState","ignitionStatus","parkingBrake","parkingBrakeState","parkingBrakeStatus","isParkingBrakeApplied","isApplied","engineRunning","vehicleRunning"},StringComparer.OrdinalIgnoreCase);
        var safeStates=new[]{"on","off","ready","notReady","active","inactive","true","false","unknown","invalid","unsupported","applied","released","engaged","disengaged","running","stopped","ignitionOn","ignitionOff"};
        var parents=new HashSet<string>(new[]{"value","readinessStatus","ignitionStatus","parkingBrakeStatus","connectionState","driveStatus","vehicleStatus","ignition","parkingBrake","readiness","state"},StringComparer.OrdinalIgnoreCase);
        void Walk(JsonNode? node,string prefix,int depth){
            if(depth>8||node is not JsonObject obj||result.Count>=80)return;
            foreach(var (key,n) in obj){var p=prefix+"/"+key;
                if(n is JsonObject && parents.Contains(key)){Walk(n,p,depth+1);continue;}
                if(key=="carCapturedTimestamp"){if(Rules.Stamp(n) is {} t)result[p]=JsonValue.Create(t.ToUniversalTime().ToString("O"))!;}
                else if(stateKeys.Contains(key)||(key=="value"&&prefix=="parkingBrake/parkingBrakeStatus/value")){
                    if(n is JsonValue v&&v.TryGetValue<bool>(out var b))result[p]=JsonValue.Create(b)!;
                    else if(Scalar(n) is {} s&&safeStates.Contains(s,StringComparer.OrdinalIgnoreCase))result[p]=JsonValue.Create(s)!;
                }
            }
        }
        foreach(var job in new[]{"readiness","ignition","parkingBrake"})Walk(Rules.At(payload,job),job,0);
        return result;
    }
}
