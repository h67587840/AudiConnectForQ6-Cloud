using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
namespace AudiConnect;
public sealed class AudiException(string code, bool retryable = false, bool authorization = false, int? httpStatus = null, string? apiCode = null) : Exception(code)
{
    public string Code { get; } = code;
    public bool Retryable { get; } = retryable;
    public bool Authorization { get; } = authorization;
    public int? HttpStatus { get; } = httpStatus;
    public string? ApiCode => apiCode;
    public string DisplayCode => Code + (HttpStatus is int h ? $"|HTTP {h}" : "") + (apiCode is null ? "" : $"|Audi {apiCode}");
}
public sealed record MarketProfile(string BaseUrl, string ClientId);
public sealed record Observation(string State, DateTimeOffset? CapturedAt, double? Battery, DateTimeOffset? BatteryAt, double? RemainingMinutes, string DriveState = "unknown", DateTimeOffset? DriveAt = null);
public sealed record FieldValue(string Id, string Path, string Group, string Label, string Display, double? Number, DateTimeOffset? CapturedAt, string Quality);
public sealed record Snapshot(DateTimeOffset SavedAt, Observation Observation, List<FieldValue> Fields, bool Complete, string[] Errors);
public sealed record Operation(string Id, string Command, string State, string? Error, DateTimeOffset CreatedAt, string? Result = null);
public sealed record CamperSettings(double TotalMinutes = 120, double? MinBatteryPercent = 30, string? SessionId = null);
public sealed record CommandRequest(string RequestId, double? TotalMinutes = null, double? MinBatteryPercent = 30, string? SessionId = null, [property: System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] double? CapacityKwh = null, [property: System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] double? PowerKw = null, [property: System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingDefault)] bool ConfirmedParked = false, [property: System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] double? TargetTemperatureC = null, [property: System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] ClimateSettingsPatch? ClimateSettings = null, [property: System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] int? TargetSoc = null, [property: System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingDefault)] bool StartClimateIfOff = false);
public static class Rules
{
    public static bool Fresh(DateTimeOffset? stamp, DateTimeOffset now, int seconds) => stamp is {} t && t <= now && (now-t).TotalSeconds <= seconds;
    public const int DriveFreshSeconds = 180;
    public static string? DriveIssue(Observation? o, DateTimeOffset now) => o == null || o.DriveState is not ("on" or "off") ? "drive_unknown" : !Fresh(o.DriveAt,now,DriveFreshSeconds) ? "drive_stale" : o.DriveState=="on" ? "vehicle_running" : null;
    // Existing confirmed remote climate can support a supervised camper session without a mapped ignition field.
    // Never use isActive to infer a safe driving state. Explicit ON drive evidence is not bypassed.
    public static bool FreshActiveClimate(Observation? o, DateTimeOffset now) => o is {State:"on", RemainingMinutes:double minutes, CapturedAt: {} stamp} && double.IsFinite(minutes) && Fresh(stamp,now,180) && minutes*60>(now-stamp).TotalSeconds;
    public static string? CamperDriveIssue(Observation? o, DateTimeOffset now, bool allowActiveClimate){
        var issue=DriveIssue(o,now);
        if(o?.DriveState=="on")return "vehicle_running";
        return issue!=null && allowActiveClimate && FreshActiveClimate(o,now) ? null : issue;
    }
    // Only a confirmed OFF from this exact renewal may bridge an adopted ON with unavailable ignition.
    // The caller proves STOP was sent and confirms the new OFF timestamp before using this rule.
    public static string? CamperRestartOffIssue(Observation before,Observation off,DateTimeOffset now,bool allowAdopted){
        if(before.DriveState=="on"||off.DriveState=="on")return "vehicle_running";
        if(before.State!="on"||before.CapturedAt==null||off.State!="off"||!Fresh(off.CapturedAt,now,180)||off.CapturedAt<=before.CapturedAt)return "climate_preflight_stale";
        var issue=DriveIssue(off,now);
        return allowAdopted&&issue is ("drive_unknown" or "drive_stale")?null:issue;
    }
    public static string? ManualStartIssue(Observation? o, DateTimeOffset now, bool simulation=false) {
        var issue=DriveIssue(o,now);
        if(issue=="vehicle_running" || (simulation && issue!=null)) return issue;
        return o?.State switch { "off"=>null, "on"=>"climate_already_on", _=>"climate_unknown" };
    }
    public static bool ValidVin(string? s) => s != null && Regex.IsMatch(s,"^[A-HJ-NPR-Z0-9]{17}$");
    public static bool ValidId(string? s) => s != null && Regex.IsMatch(s,"^[A-Za-z0-9_-]{8,96}$");
    public static void Validate(CamperSettings s) { if (!double.IsFinite(s.TotalMinutes) || s.TotalMinutes < 1 || s.TotalMinutes > 1440 || (s.MinBatteryPercent is double b && (!double.IsFinite(b)||b<0||b>100))) throw new AudiException("invalid_settings"); }
    public static string? BatteryIssue(Observation o, double? threshold, DateTimeOffset now) => threshold is null ? null : o.Battery is null ? "battery_unknown" : !Fresh(o.BatteryAt, now, 300) ? "battery_stale" : o.Battery <= threshold ? "battery" : null;
    public static JsonNode? At(JsonNode? node, string path) { foreach(var p in path.Split('/')) node = node is JsonObject obj ? obj[p] : null; return node; }
    public static string? Str(JsonNode? n) => n is JsonValue v && v.TryGetValue<string>(out var s) ? s : null;
    public static double? Num(JsonNode? n, double? min = null, double? max = null) { if(n is not JsonValue v || !v.TryGetValue<double>(out var d) || !double.IsFinite(d) || d<min || d>max) return null; return d; }
    public static DateTimeOffset? Stamp(JsonNode? n) { var s=Str(n); return s!=null && Regex.IsMatch(s,"(?:Z|[+-]\\d{2}:\\d{2})$") && DateTimeOffset.TryParse(s,out var t) ? t : null; }
    public static Observation Parse(JsonNode? payload) {
        var climate=At(payload,"climatisation/climatisationStatus/value") ?? At(payload,"climatisation/climatisationStatus");
        var state=Str(At(climate,"climatisationState")) switch {"on" or "heating" or "cooling" or "ventilation"=>"on","off"=>"off",_=>"unknown"};
        var candidates=new List<(double level,DateTimeOffset at)>();
        void Add(JsonNode? n,JsonNode? timestamp) { if(Num(n,0,100) is double b && Stamp(timestamp) is {} t) candidates.Add((b,t)); }
        foreach(var p in new[]{"measurements/fuelLevelStatus","charging/batteryStatus"}) { var n=At(payload,p+"/value")??At(payload,p); Add(At(n,"currentSOC_pct"),At(n,"carCapturedTimestamp")); }
        var range=At(payload,"fuelStatus/rangeStatus/value")??At(payload,"fuelStatus/rangeStatus");
        foreach(var e in new[]{"primaryEngine","secondaryEngine"}) if(Str(At(range,e+"/type"))=="electric") Add(At(range,e+"/currentSOC_pct"),At(range,"carCapturedTimestamp"));
        var latest=candidates.OrderByDescending(c=>c.at).FirstOrDefault();
        bool validBattery=candidates.Count>0&&candidates.Where(c=>c.at==latest.at).Select(c=>c.level).Distinct().Count()==1;
        return new(state,Stamp(At(climate,"carCapturedTimestamp")),validBattery?latest.level:null,validBattery?latest.at:null,Num(At(climate,"remainingClimatisationTime_min"),0,1440));
    }
}
