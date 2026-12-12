using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
namespace AudiConnect;

// Only documented action fields are sent. No status timestamps or unrelated vehicle data.
public static class ClimateCommands
{
    public static JsonObject? Settings(JsonNode? payload, double? overrideC=null)
    {
        if(Rules.At(payload,"climatisation/climatisationSettings/value") is not JsonObject settings)return null;
        var body=new JsonObject();
        if(Rules.Num(settings["targetTemperature_C"],16,30) is double temperature){
            body["targetTemperature"]=overrideC is double chosen&&double.IsFinite(chosen)&&chosen>=16&&chosen<=30?chosen:temperature;
            body["targetTemperatureUnit"]="celsius";
        }
        foreach(var key in new[]{"climatisationWithoutExternalPower","climatizationAtUnlock","windowHeatingEnabled","zoneFrontLeftEnabled","zoneFrontRightEnabled","zoneRearLeftEnabled","zoneRearRightEnabled"})
            if(settings[key] is JsonValue value&&value.TryGetValue<bool>(out var flag))body[key]=flag;
        var mode=Rules.Str(settings["climatisationMode"]);
        if(mode is "comfort" or "economy")body["climatisationMode"]=mode;
        return body.Count==0?null:body;
    }
    // Only a new read with a recognizable, sufficiently recent vehicle timestamp may decide a manual command.
    public static string Preflight(Observation o,string command,DateTimeOffset now,DateTimeOffset? watermark=null){
        if(command is not ("start" or "stop"))throw new AudiException("unsupported_command");
        if(o.State is not ("on" or "off"))throw new AudiException("climate_unknown");
        if(!Rules.Fresh(o.CapturedAt,now,180)||o.CapturedAt<watermark)throw new AudiException("climate_preflight_stale");
        return o.State==(command=="start"?"on":"off")?(command=="start"?"already_on":"already_off"):"proceed";
    }
    // A correlated successful wake plus a usable read permits one explicit manual
    // START/STOP even when the climate timestamp is old. Never report a stale no-op.
    public static string ManualPreflight(Observation o,string command,DateTimeOffset now,DateTimeOffset? watermark,bool cloudWakeConfirmed){
        try{return Preflight(o,command,now,watermark);}
        catch(AudiException e) when(e.Code=="climate_preflight_stale"&&cloudWakeConfirmed&&WakeEvidence.ClimateReadAfterCloudSuccess(o,watermark,now)){
            return "proceed_stale";
        }
    }
    // Assess a sample without changing the persisted watermark. Only the caller may commit a confirmed sample.
    public static ConfirmationEvidence Confirm(Observation o,string target,DateTimeOffset sent,DateTimeOffset? watermark,Observation? before,DateTimeOffset now,bool needsRemaining=false){
        var stamp=o.CapturedAt;
        string reason=stamp==null?"timestamp_missing":stamp>now?"timestamp_future":!Rules.Fresh(stamp,now,180)?"timestamp_stale":stamp<=sent?"timestamp_not_after_command":stamp<=watermark?"timestamp_not_newer_than_watermark":o.State is not ("on" or "off")?"state_unknown":o.State!=target?"target_not_reached":needsRemaining&&o.RemainingMinutes==null?"remaining_time_unknown":"confirmed";
        bool? changed=before?.State is ("on" or "off")&&o.State is ("on" or "off")?before.State!=o.State:null;
        return new(reason=="confirmed",reason,sent,watermark,before?.State,before?.CapturedAt,changed);
    }
    // V7.4.7: confirm each physical transition using its own send time and baseline.
    public static ConfirmationEvidence ConfirmRestartLeg(Observation o,string target,Observation baseline,DateTimeOffset sent,DateTimeOffset? watermark,DateTimeOffset now){
        var evidence=Confirm(o,target,sent,watermark,baseline,now,target=="on");
        if(evidence.Confirmed&&o.CapturedAt<=baseline.CapturedAt)return evidence with{Confirmed=false,Reason="timestamp_not_newer_than_baseline"};
        if(evidence.Confirmed&&target=="on"&&!Rules.FreshActiveClimate(o,now))return evidence with{Confirmed=false,Reason="remaining_time_unknown"};
        return evidence with{BeforeRemainingMinutes=baseline.RemainingMinutes,AfterRemainingMinutes=o.RemainingMinutes};
    }
    // ReStart: compare expiry estimates, not raw remaining minutes or ON alone.
    public static ConfirmationEvidence ConfirmRestart(Observation o,Observation before,DateTimeOffset sent,DateTimeOffset? watermark,DateTimeOffset now,bool simulation=false){
        bool newer=Rules.Fresh(o.CapturedAt,now,180)&&o.CapturedAt>sent&&o.CapturedAt>before.CapturedAt&&o.CapturedAt>watermark;
        bool usable=newer&&Rules.FreshActiveClimate(o,now);
        bool extended=usable&&before.CapturedAt is {} beforeAt&&before.RemainingMinutes is {} beforeMinutes&&o.CapturedAt!.Value.AddMinutes(o.RemainingMinutes!.Value)>beforeAt.AddMinutes(beforeMinutes).AddSeconds(simulation?1:60);
        return new(extended,extended?"timer_extended":!newer?"restart_sample_not_new":!usable?"restart_sample_not_usable":"timer_extension_not_confirmed",sent,watermark,before.State,before.CapturedAt,o.State!=before.State,before.RemainingMinutes,o.RemainingMinutes);
    }
    // End early only for a correlated cloud success AND a fresh usable ON timer.
    public static bool RestartReadComplete(string cloud,ConfirmationEvidence? evidence)=>cloud=="successful"&&evidence?.Reason=="timer_extension_not_confirmed";
    // Sparse GET schedule: 5, 15, 30, 45, 60, 75, 90, 105 seconds (plus network latency).
    public const int RestartConfirmationSeconds=110;
    public const int RestartMaxPolls=8;
    public static int RestartNextDelay(int polls)=>polls==1?10:15;
    // A later read may resolve the physical OFF state without changing the original command outcome.
    public static bool CanReconcileStop(Observation o,DateTimeOffset sent,DateTimeOffset? watermark,DateTimeOffset? lastPollAt,DateTimeOffset now)
        => o.State=="off"&&Rules.Fresh(o.CapturedAt,now,180)&&o.CapturedAt>sent&&!(o.CapturedAt<watermark)&&!(o.CapturedAt<=lastPollAt);
    public static string? RequestId(JsonNode? body){
        var id=Rules.Str(Rules.At(body,"data/requestID"))??Rules.Str(Rules.At(body,"data/requestId"))??Rules.Str(Rules.At(body,"requestID"));
        return id!=null&&id.Length<=128&&id.Length>0&&!id.Any(char.IsControl)?id:null;
    }
    public static string Correlation(string id)=>Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(id)))[..12];
    public static string? ErrorCode(JsonNode? body){
        foreach(var node in new[]{Rules.At(body,"error/code"),Rules.At(body,"errorCode"),Rules.At(body,"code"),Rules.At(body,"error"),Rules.At(body,"errors/code")}){
            var value=Rules.Str(node)??node?.ToJsonString();
            if(value!=null&&(Regex.IsMatch(value,@"\A(?:[0-9]{1,10}|E:[A-Z]{1,6}(?:\.[A-Z0-9]{1,8}){1,4})\z")||value is "access_denied" or "unauthorized_client" or "invalid_token" or "insufficient_scope" or "invalid_request"))return value;
        }
        if(Rules.At(body,"errors") is JsonArray errors)foreach(var entry in errors.Take(10))if(ErrorCode(entry) is {} code)return code;
        return null;
    }
    public static (string State,string? Code) Pending(JsonNode? body,string id){var d=Inspect(body,id);return (d.State,d.Code);}
    public static PendingDetail Inspect(JsonNode? body,string id){
        if(Rules.At(body,"data") is not JsonArray rows)return new("unrecognized",null,null,null);
        foreach(var row in rows){if(Rules.Str(Rules.At(row,"id"))!=id)continue;
            var state=Rules.Str(Rules.At(row,"status"));var code=ErrorCode(row);
            return new(state switch {"successful"=>"successful","in_progress" or "pending" or "queued"=>"in_progress","failed" or "failure" or "rejected" or "error" or "cancelled" or "canceled" or "timeout" or "timed_out"=>"failed",_=>"unrecognized"},code,rows.Count,true);
        }return new("not_listed",null,rows.Count,false);
    }
}
public sealed record PendingDetail(string State,string? Code,int? Count,bool? Matched);
// Allowlisted per-poll projection, not raw response data or actual request IDs.
public sealed record ConfirmationEvidence(bool Confirmed,string Reason,DateTimeOffset? CommandSentAt,DateTimeOffset? Watermark,string? StateBefore,DateTimeOffset? BeforeCapturedAt,bool? StateChanged,double? BeforeRemainingMinutes=null,double? AfterRemainingMinutes=null);
public sealed record ClimateCommandView(string Command,string Result,string CloudState,int Polls,int? HttpStatus,string? AudiCode,DateTimeOffset? SentAt,CommandPoll? LastPoll,DateTimeOffset? ReconciledCapturedAt=null,DateTimeOffset? LatestObservedCapturedAt=null,string? RefreshState=null,string? RefreshError=null,bool WakeCloudOnly=false);
public sealed record CommandPoll(DateTimeOffset At,int Poll,bool PendingQueried,int? PendingHttpStatus,int? Count,bool? Matched,string CloudState,string? AudiCode,int? VehicleHttpStatus,string? ClimateState,DateTimeOffset? CapturedAt,string? ReadResult,bool VehicleConfirmed,ConfirmationEvidence? Confirmation=null,double? RemainingMinutes=null);
public sealed record CommandDiagnostic(DateTimeOffset At,string Command,string BodyMode,string[] BodyKeys,int? HttpStatus,string? Correlation,string Result,int Polls,int? PendingHttpStatus,string? AudiCode,string? CloudState=null,CommandPoll[]? PollTrace=null,DateTimeOffset? CommandSentAt=null, [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] double? TargetTemperatureC=null, [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] double? ReportedTemperatureC=null, [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] DateTimeOffset? TemperatureCapturedAt=null, [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] string? TemperatureError=null, [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] AccessPollDiagnostic[]? AccessPollTrace=null, [property:System.Text.Json.Serialization.JsonIgnore(Condition=System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull)] string? AccessError=null);
