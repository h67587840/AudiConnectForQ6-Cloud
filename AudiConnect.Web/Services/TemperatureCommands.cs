using System.Globalization;
using System.Text.Json.Nodes;
namespace AudiConnect;

public interface ITemperatureBackend
{
    Task<FieldValue> SetTemperature(double celsius, CancellationToken ct, Action<TemperatureCommandView> progress);
}
public interface IClimateSettingsBackend
{
    Task<FieldValue> SetClimateSettings(double celsius, ClimateSettingsPatch settings, CancellationToken ct, Action<TemperatureCommandView> progress);
}
public sealed record ClimateSettingsPatch(string? Mode=null, bool? Unlock=null, bool? FrontLeft=null, bool? FrontRight=null, bool? RearLeft=null, bool? RearRight=null)
{
    public IEnumerable<KeyValuePair<string,JsonNode>> Changes(){
        if(Mode!=null){if(Mode is not ("comfort" or "economy"))throw new AudiException("invalid_climate_settings");yield return new("climatisationMode",JsonValue.Create(Mode)!);}
        foreach(var (key,value) in new (string,bool?)[]{("climatizationAtUnlock",Unlock),("zoneFrontLeftEnabled",FrontLeft),("zoneFrontRightEnabled",FrontRight),("zoneRearLeftEnabled",RearLeft),("zoneRearRightEnabled",RearRight)})
            if(value is bool b)yield return new(key,JsonValue.Create(b)!);
    }
    public bool Matches(JsonNode? payload){
        var source=TemperatureCommands.ReadSettings(payload);
        return source!=null&&Changes().All(p=>source.ContainsKey(p.Key)&&JsonNode.DeepEquals(source[p.Key],p.Value));
    }
    public void Apply(JsonObject original,JsonObject body){
        foreach(var p in Changes()){
            // Never invent unsupported capabilities; mode PUT is experimental on Q6.
            if(!original.ContainsKey(p.Key)||!body.ContainsKey(p.Key))throw new AudiException("climate_setting_not_reported");
            body[p.Key]=p.Value.DeepClone();
        }
    }
}
public sealed record TemperatureCommandView(double TargetC, string Result, int? HttpStatus=null, string? AudiCode=null, int Polls=0, string? CloudState=null, FieldValue? Reported=null, string? Error=null, string? OperationId=null, string? RefreshState=null, string? RefreshError=null);
public static class TemperatureCommands
{
    public static bool Valid(double? c)=>c is double v && double.IsFinite(v) && v>=16 && v<=30 && v*2==Math.Truncate(v*2);
    public static JsonObject? ReadSettings(JsonNode? payload)=>Rules.At(payload,"climatisation/climatisationSettings/value") as JsonObject;
    public static FieldValue? Report(JsonNode? payload){
        var value=ReadSettings(payload);
        if(Rules.Num(value?["targetTemperature_C"],16,30) is not double c)return null;
        return new("climate_target","/data/selectivestatus/climatisation/climatisationSettings/value/targetTemperature_C","climate","空調設定溫度",c.ToString("0.##",CultureInfo.InvariantCulture)+"°C",c,Rules.Stamp(value?["carCapturedTimestamp"]),"ok");
    }
    public static JsonObject Build(JsonNode? payload,double c,string mode="Canonical",ClimateSettingsPatch? patch=null){
        if(!Valid(c))throw new AudiException("invalid_temperature");
        var settings=ReadSettings(payload);
        if(settings==null||Report(payload)==null)throw new AudiException("temperature_settings_missing");
        // Read-modify-write: never invent a seat/window setting or copy a status timestamp.
        // Unknown fields are rejected instead of risking dropping an unrecognized setting.
        var body=new JsonObject();
        foreach(var pair in settings){
            if(pair.Key is "carCapturedTimestamp" or "targetTemperature_C" or "targetTemperature_F" or "targetTemperature" or "targetTemperatureUnit" or "unitInCar")continue;
            if(pair.Key is "climatisationWithoutExternalPower" or "climatizationAtUnlock" or "windowHeatingEnabled" or "zoneFrontLeftEnabled" or "zoneFrontRightEnabled" or "zoneRearLeftEnabled" or "zoneRearRightEnabled"){
                if(pair.Value is not JsonValue v||!v.TryGetValue<bool>(out _))throw new AudiException("temperature_settings_invalid");
                body[pair.Key]=pair.Value.DeepClone();
            }else if(pair.Key is "climatisationMode" or "heaterSource"){
                var text=Rules.Str(pair.Value);
                if(string.IsNullOrEmpty(text)||text.Length>32||text.Any(ch=>!char.IsAsciiLetterOrDigit(ch)&&ch!='_'&&ch!='-'))throw new AudiException("temperature_settings_invalid");
                body[pair.Key]=pair.Value!.DeepClone();
            }else throw new AudiException("temperature_settings_unknown");
        }
        // Explicitly configurable alternative for firmware that expects reported fields.
        // No automatic fallback/replay after a rejected or uncertain write.
        if(mode=="Canonical") {body["targetTemperature"]=c;body["targetTemperatureUnit"]="celsius";}
        else if(mode=="ReportedFields"){
            body["targetTemperature_C"]=c;
            if(settings.ContainsKey("targetTemperature_F"))body["targetTemperature_F"]=Math.Round(c*1.8+32,0,MidpointRounding.AwayFromZero);
            if(settings.ContainsKey("unitInCar"))body["unitInCar"]=settings["unitInCar"]?.DeepClone();
            if(settings.ContainsKey("targetTemperature")){body["targetTemperature"]=c;body["targetTemperatureUnit"]="celsius";}
        } else throw new AudiException("temperature_body_mode_invalid");
        patch?.Apply(settings,body);
        return body;
    }
    public static bool Matches(FieldValue? field,double target)=>field is {Quality:"ok",Number:double n} && Math.Abs(n-target)<0.001;
    public static bool Confirmed(FieldValue? field,double target,DateTimeOffset sent,DateTimeOffset? before,DateTimeOffset now)=>Matches(field,target)&&field?.CapturedAt is {} stamp&&stamp>sent&&(!before.HasValue||stamp>before.Value)&&Rules.Fresh(stamp,now,180);
}
