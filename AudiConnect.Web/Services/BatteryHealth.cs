using System.Text.Json.Nodes;
using System.Globalization;
namespace AudiConnect;

// No inferred SOH from range, SOC alone, or wall-meter energy. Reported and estimated data stay separate.
public sealed record BatteryHealthSample(string Source,DateTimeOffset ObservedAt,DateTimeOffset? CapturedAt,double? SohPct,double? CapacityKwh,double? StartSoc=null,double? EndSoc=null,double? NetEnergyKwh=null);
public sealed record BatteryHealthProbe(DateTimeOffset At,int? HttpStatus,int? AudiCode,string Result,BatteryHealthSample? Sample);
public sealed record BatteryHealthEstimateRequest(double StartSoc,double EndSoc,double NetEnergyKwh,bool Confirmed);
public static class BatteryHealthEstimator
{
    public const double ReferenceKwh=94.9;
    public static BatteryHealthSample Estimate(BatteryHealthEstimateRequest r,DateTimeOffset now){
        if(!r.Confirmed||!double.IsFinite(r.StartSoc)||!double.IsFinite(r.EndSoc)||!double.IsFinite(r.NetEnergyKwh)||r.StartSoc>100||r.EndSoc<0||r.StartSoc-r.EndSoc<30||r.NetEnergyKwh<=0)throw new AudiException("battery_sample_invalid");
        double cap=r.NetEnergyKwh/((r.StartSoc-r.EndSoc)/100d);
        if(!double.IsFinite(cap)||cap>ReferenceKwh*1.15||cap<ReferenceKwh*.2)throw new AudiException("battery_sample_outlier");
        return new("estimate",now,null,cap/ReferenceKwh*100,cap,r.StartSoc,r.EndSoc,r.NetEnergyKwh);
    }
    public static BatteryHealthSample? Parse(JsonNode body,DateTimeOffset now){
        var node=Rules.At(body,"batteryHealthState/stateOfHealth") as JsonObject;
        if(node==null||node["error"]!=null)return null;
        var value=node["value"] as JsonObject??node;
        if(value["error"]!=null)return null;
        var soh=Rules.Num(value["ubeIndicator_pct"],.01,100);var cap=Rules.Num(value["usableBatteryCapacity"],.1,200);
        if(soh==null&&cap==null)return null;
        var stamp=Rules.Stamp(value["carCapturedTimestamp"]??node["carCapturedTimestamp"]);
        if(stamp>now.AddMinutes(2))stamp=null;
        return new("oem",now,stamp,soh,cap);
    }
    public static double? Median(IEnumerable<double?> values){var sorted=values.Where(v=>v.HasValue).Select(v=>v!.Value).OrderBy(v=>v).ToArray();return sorted.Length==0?null:(sorted[(sorted.Length-1)/2]+sorted[sorted.Length/2])/2;}
}
public sealed class BatteryHealthService(AudiProtocol protocol,TokenVault vault,VehicleIdentity identity,Ledger ledger,ApiDiagnostics? diagnostics=null)
{
    public async Task<BatteryHealthProbe> Probe(CancellationToken ct){
        var now=DateTimeOffset.UtcNow;
        if(ledger.LatestBatteryProbe() is {} previous&&now-previous.At<TimeSpan.FromMinutes(10))return previous;
        var vin=identity.Get()??throw new AudiException("configure_vehicle_first");
        var (market,access)=await vault.Get(ct);
        var url=AudiProtocol.ValidateBase(market.BaseUrl)+"/vehicles/"+Uri.EscapeDataString(vin)+"/selectivestatus?jobs=batteryHealthState";
        int? http=null;int? code=null;BatteryHealthSample? sample=null;string result;
        try{
            var (status,body)=await protocol.Send("GET",url,token:access,ct:ct,diagnostics:(s,_)=>http=s,rawResponse:diagnostics?.RawCapture("GET","vehicles/selectivestatus?jobs=batteryHealthState"));
            http=status;var raw=Rules.Num(Rules.At(body,"batteryHealthState/stateOfHealth/error/code"),0,999999);if(raw is double n&&n==Math.Truncate(n))code=(int)n;
            if(status>=200&&status<300)sample=BatteryHealthEstimator.Parse(body,now);
            result=sample!=null?"returned":status is 401 or 403?"access_denied":status==429?"rate_limited":status==404||code==4112?"not_available":status>=500?"service_error":"no_data";
        }catch(AudiException){result="request_failed";}
        var probe=new BatteryHealthProbe(now,http,code,result,sample);ledger.SaveBatteryProbe(probe);return probe;
    }
}
public sealed partial class Ledger
{
    void InitializeBatteryHealth(){lock(sync)Exec("""
        CREATE TABLE IF NOT EXISTS BatteryHealthSamples (id INTEGER PRIMARY KEY AUTOINCREMENT,source TEXT NOT NULL,observed_at TEXT NOT NULL,captured_at TEXT,soh REAL,capacity REAL,start_soc REAL,end_soc REAL,energy REAL);
        CREATE INDEX IF NOT EXISTS ix_battery_health_at ON BatteryHealthSamples(observed_at DESC);
        CREATE TABLE IF NOT EXISTS BatteryHealthProbes (id INTEGER PRIMARY KEY AUTOINCREMENT,observed_at TEXT NOT NULL,payload TEXT NOT NULL);
        """);}
    public BatteryHealthProbe? LatestBatteryProbe(){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT payload FROM BatteryHealthProbes ORDER BY id DESC LIMIT 1";return c.ExecuteScalar() is string s?System.Text.Json.JsonSerializer.Deserialize<BatteryHealthProbe>(s,json):null;}}
    public void SaveBatteryProbe(BatteryHealthProbe p){lock(sync){using var tx=db.BeginTransaction();using(var c=db.CreateCommand()){c.Transaction=tx;c.CommandText="INSERT INTO BatteryHealthProbes(observed_at,payload) VALUES($at,$p); DELETE FROM BatteryHealthProbes WHERE id NOT IN (SELECT id FROM BatteryHealthProbes ORDER BY id DESC LIMIT 100)";c.Parameters.AddWithValue("$at",p.At.ToString("O"));c.Parameters.AddWithValue("$p",System.Text.Json.JsonSerializer.Serialize(p,json));c.ExecuteNonQuery();}if(p.Sample is {} s)InsertBatterySample(s,tx);tx.Commit();}}
    public void SaveBatteryEstimate(BatteryHealthSample s){lock(sync){using var tx=db.BeginTransaction();InsertBatterySample(s,tx);tx.Commit();}}
    void InsertBatterySample(BatteryHealthSample s,Microsoft.Data.Sqlite.SqliteTransaction tx){
        using var c=db.CreateCommand();c.Transaction=tx;
        // Deduplicate identical reports from the same timestamp; undated OEM data at most once per UTC day.
        c.CommandText="""
          INSERT INTO BatteryHealthSamples(source,observed_at,captured_at,soh,capacity,start_soc,end_soc,energy)
          SELECT $src,$at,$capAt,$soh,$cap,$start,$end,$energy
          WHERE NOT EXISTS(SELECT 1 FROM BatteryHealthSamples WHERE source=$src AND soh IS $soh AND capacity IS $cap AND
            (($src='oem' AND (($capAt IS NOT NULL AND captured_at=$capAt) OR ($capAt IS NULL AND captured_at IS NULL AND substr(observed_at,1,10)=substr($at,1,10)))) OR
             ($src='estimate' AND start_soc=$start AND end_soc=$end AND energy=$energy AND substr(observed_at,1,10)=substr($at,1,10))));
          """;
        foreach(var (k,v) in new (string,object?)[]{("$src",s.Source),("$at",s.ObservedAt.ToUniversalTime().ToString("O")),("$capAt",s.CapturedAt?.ToUniversalTime().ToString("O")),("$soh",s.SohPct),("$cap",s.CapacityKwh),("$start",s.StartSoc),("$end",s.EndSoc),("$energy",s.NetEnergyKwh)})c.Parameters.AddWithValue(k,v??DBNull.Value);
        c.ExecuteNonQuery();
    }
    public List<BatteryHealthSample> BatteryHistory(){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT source,observed_at,captured_at,soh,capacity,start_soc,end_soc,energy FROM BatteryHealthSamples ORDER BY observed_at DESC,id DESC LIMIT 2000";using var r=c.ExecuteReader();var list=new List<BatteryHealthSample>();while(r.Read()){double? N(int i)=>r.IsDBNull(i)?null:r.GetDouble(i);list.Add(new(r.GetString(0),DateTimeOffset.Parse(r.GetString(1),CultureInfo.InvariantCulture),r.IsDBNull(2)?null:DateTimeOffset.Parse(r.GetString(2),CultureInfo.InvariantCulture),N(3),N(4),N(5),N(6),N(7)));}return list;}}
    public object BatteryHealthView(){var history=BatteryHistory();var recent=history.Where(x=>x.Source=="estimate").Take(10).ToArray();return new{referenceKwh=BatteryHealthEstimator.ReferenceKwh,latestProbe=LatestBatteryProbe(),latestOem=history.FirstOrDefault(x=>x.Source=="oem"),estimatedSoh=BatteryHealthEstimator.Median(recent.Select(x=>x.SohPct)),estimatedCapacity=BatteryHealthEstimator.Median(recent.Select(x=>x.CapacityKwh)),sampleCount=recent.Length,history};}
}
