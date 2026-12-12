using Microsoft.Data.Sqlite;
namespace AudiConnect;
public sealed record ChargeSample(DateTimeOffset At,DateTimeOffset SeenAt,string State,double? PowerKw,double? Soc,string? Type,bool Conflict=false);
public static class ChargeProjection
{
    public static ChargeSample? FromSnapshot(Snapshot s){
        FieldValue? Find(string id)=>s.Fields.FirstOrDefault(f=>f.Id==id&&f.Quality=="ok");
        var charging=s.Fields.FirstOrDefault(f=>f.Id=="charging");if(charging?.CapturedAt is not {} at||at>s.SavedAt)return null;
        var state=charging.Quality!="ok"?"unknown":charging.Display switch{"充電中"=>"charging","未充電" or "等待充電" or "未就緒" or "已達充電目標" or "已達目標並維持電量" or "維持電量" or "放電中" or "充電異常"=>"inactive",_=>"unknown"};
        // Power must belong to the same reported charging sample. SOC may have a separate, nearby capture.
        var p=Find("charge_power");var b=Find("battery");var type=Find("charge_type");var plug=Find("plug");
        if(state=="charging"&&plug?.Display=="未連接"&&plug.CapturedAt is {} pt&&Math.Abs((pt-at).TotalSeconds)<=120)state="unknown";
        double? power=p?.CapturedAt==at&&p.Number is double n&&double.IsFinite(n)&&n>=0&&n<=1000?n:null;
        double? soc=b?.CapturedAt is {} bt&&bt<=s.SavedAt&&Math.Abs((bt-at).TotalSeconds)<=120&&b.Number is double v&&double.IsFinite(v)&&v>=0&&v<=100?v:null;
        string? kind=type?.CapturedAt==at?type.Display switch{"交流 AC"=>"AC","直流 DC"=>"DC",_=>null}:null;
        return new(at.ToUniversalTime(),s.SavedAt.ToUniversalTime(),state,power,soc,kind);
    }
}
public sealed partial class Ledger
{
    const string ChargeSchema="""
    CREATE TABLE IF NOT EXISTS ChargeHistory(at TEXT PRIMARY KEY,seen_at TEXT NOT NULL,state TEXT NOT NULL,power_kw REAL,soc REAL,charge_type TEXT,conflict INTEGER NOT NULL DEFAULT 0);
    """;
    void InitializeCharges(){lock(sync){Exec(ChargeSchema);var previous=History();using var tx=db.BeginTransaction();foreach(var s in previous.AsEnumerable().Reverse())SaveCharge(s,tx);tx.Commit();}}
    void SaveCharge(Snapshot snapshot,SqliteTransaction tx){
        var t=ChargeProjection.FromSnapshot(snapshot);if(t==null)return;using var c=db.CreateCommand();c.Transaction=tx;
        c.CommandText="""
        INSERT INTO ChargeHistory(at,seen_at,state,power_kw,soc,charge_type,conflict) VALUES($at,$seen,$state,$power,$soc,$type,0)
        ON CONFLICT(at) DO UPDATE SET seen_at=MAX(ChargeHistory.seen_at,excluded.seen_at),
        conflict=CASE WHEN ChargeHistory.conflict=1 OR ChargeHistory.state<>excluded.state OR ABS(ChargeHistory.power_kw-excluded.power_kw)>0.01 OR ABS(ChargeHistory.soc-excluded.soc)>0.01 OR ChargeHistory.charge_type<>excluded.charge_type THEN 1 ELSE 0 END,
        power_kw=COALESCE(ChargeHistory.power_kw,excluded.power_kw),soc=COALESCE(ChargeHistory.soc,excluded.soc),charge_type=COALESCE(ChargeHistory.charge_type,excluded.charge_type);
        """;
        foreach(var (k,v) in new (string,object?)[]{("$at",t.At.ToString("O")),("$seen",t.SeenAt.ToString("O")),("$state",t.State),("$power",t.PowerKw),("$soc",t.Soc),("$type",t.Type)})c.Parameters.AddWithValue(k,v??DBNull.Value);c.ExecuteNonQuery();
    }
    public (List<ChargeSample> Records,bool Truncated) Charges(DateTimeOffset from,DateTimeOffset to){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT at,seen_at,state,power_kw,soc,charge_type,conflict FROM ChargeHistory WHERE at >= $from AND at < $to ORDER BY at LIMIT 20001";c.Parameters.AddWithValue("$from",from.ToUniversalTime().ToString("O"));c.Parameters.AddWithValue("$to",to.ToUniversalTime().ToString("O"));using var r=c.ExecuteReader();var list=new List<ChargeSample>();while(r.Read())list.Add(new(DateTimeOffset.Parse(r.GetString(0)),DateTimeOffset.Parse(r.GetString(1)),r.GetString(2),r.IsDBNull(3)?null:r.GetDouble(3),r.IsDBNull(4)?null:r.GetDouble(4),r.IsDBNull(5)?null:r.GetString(5),r.GetInt64(6)!=0));return(list.Take(20000).ToList(),list.Count>20000);}}
}
