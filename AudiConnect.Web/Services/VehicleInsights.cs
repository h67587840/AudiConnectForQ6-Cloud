using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using System.Globalization;
namespace AudiConnect;

// Local projection only. Do not add raw service identifiers or values to diagnostic exports.
public static class VehicleInsights
{
    static string? Code(JsonNode? node){var s=Rules.Str(node);return s!=null && Regex.IsMatch(s,@"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")&&!Rules.ValidVin(s)&&!Regex.IsMatch(s,@"[0-9]{5,}|[A-Fa-f0-9]{20,}")?s:null;}
    public static List<FieldValue> Project(JsonNode? root, DateTimeOffset now){
        var result=new List<FieldValue>();
        void Add(string id,string path,string group,string label,string display,DateTimeOffset? stamp=null,string quality="ok",double? number=null)=>result.Add(new(id,"/data/selectivestatus/"+path,group,label,display,number,stamp,quality));
        void EnumField(string id,string parent,string key,string group,string label,Dictionary<string,string>? translations=null){
            var obj=Rules.At(root,parent);var n=Rules.At(obj,key);if(n==null)return;var raw=Code(n);var display=raw==null?"未能解讀":translations!=null&&translations.TryGetValue(raw,out var mapped)?mapped:raw;
            Add(id,parent+"/"+key,group,label,display,Rules.Stamp(Rules.At(obj,"carCapturedTimestamp")),raw==null?"unrecognized":"ok");
        }
        const string charging="charging/chargingStatus/value",plug="charging/plugStatus/value",climate="climatisation/climatisationSettings/value";
        EnumField("charge_led",plug,"ledColor","energy","充電孔 LED",new(StringComparer.OrdinalIgnoreCase){{"green","綠色"},{"red","紅色"},{"white","白色"},{"yellow","黃色"},{"blue","藍色"},{"off","熄滅"}});
        EnumField("charge_scenario",charging,"chargingScenario","energy","充電情境");EnumField("charge_settings_state",charging,"chargingSettings","energy","充電設定狀態");
        EnumField("climate_mode",climate,"climatisationMode","climate","空調模式",new(StringComparer.OrdinalIgnoreCase){{"comfort","舒適模式"},{"eco","節能模式"},{"economy","節能模式"},{"heating","暖氣"},{"cooling","冷氣"},{"ventilation","通風"}});
        EnumField("target_reachable","chargingProfiles/chargingProfilesStatus/value/nextChargingTimer","targetSOCreachable","energy","充電目標可達性");
        var modes=Rules.At(root,"charging/chargeMode/value/availableChargeModes");if(modes is JsonArray ma){var values=ma.Take(32).Select(Code).Where(x=>x!=null).Distinct().ToArray();if(values.Length>0)Add("available_charge_modes","charging/chargeMode/value/availableChargeModes","energy","可用充電模式",string.Join("、",values),Rules.Stamp(Rules.At(root,"charging/chargeMode/value/carCapturedTimestamp")),values.Length==ma.Count?"ok":"unrecognized");}
        const string warningPath="vehicleHealthWarnings/warningLights/value";var warnings=Rules.At(root,warningPath);
        if(warnings!=null){var count=warnings is JsonObject o?o.Count(p=>p.Key!="carCapturedTimestamp"):warnings is JsonArray a?a.Count:-1;Add("health_warnings",warningPath,"health","車輛健康警示",count==0?"空回報（無法確認健康狀態）":count>0?"有警示資料，需核對車端":"無法判讀",Rules.Stamp(Rules.At(warnings,"carCapturedTimestamp")),"unrecognized");}
        const string capabilityPath="userCapabilities/capabilitiesStatus/value";
        if(Rules.At(root,capabilityPath) is JsonArray caps){
            Add("capability_count",capabilityPath,"health","服務能力紀錄",caps.Count.ToString(CultureInfo.InvariantCulture),null,"ok",caps.Count);
            for(int i=0;i<Math.Min(caps.Count,250);i++){
                if(caps[i] is not JsonObject c)continue;var path=capabilityPath+"/"+i;
                // Only explicit schema keys; opaque identifiers stay hidden.
                var code=Code(c["id"])??Code(c["capabilityId"]);var label=code??"未辨識服務 #"+(i+1);
                var expires=Rules.Stamp(c["expirationDate"]);var expiryText=expires?.ToUniversalTime().ToString("O",CultureInfo.InvariantCulture);
                if(expiryText==null&&DateOnly.TryParseExact(Rules.Str(c["expirationDate"]),"yyyy-MM-dd",CultureInfo.InvariantCulture,DateTimeStyles.None,out var day))expiryText=day.ToString("yyyy-MM-dd",CultureInfo.InvariantCulture);
                var disabling=c["userDisablingAllowed"] is JsonValue b&&b.TryGetValue<bool>(out var allowed)?(allowed?"允許停用":"不允許停用"):"未回報停用權限";
                var codes=c["status"] is JsonArray sa?string.Join(", ",sa.Take(16).Select(n=>Rules.Num(n,0,100000) is double v&&v==Math.Truncate(v)?v.ToString(CultureInfo.InvariantCulture):Code(n)??"未知")):"未回報狀態碼";
                if(string.IsNullOrEmpty(codes))codes="空狀態清單";
                Add("capability_"+i,path,"capabilities",label,disabling+" · 狀態："+codes,null,"ok");
                if(expiryText!=null)Add("capability_expiry_"+i,path+"/expirationDate","capability_expiry",label,expiryText,null,"ok");
            }
        }
        return result;
    }
}
