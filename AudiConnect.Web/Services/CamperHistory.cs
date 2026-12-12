using System.Text.Json;
namespace AudiConnect;

// Each admitted camper request has a single durable record. These are observations, not an AC energy meter.
public sealed record CamperRecord(string Id, DateTimeOffset RequestedAt, double CapacityKwh, double PowerKw,
    string State="pending", DateTimeOffset? StartedAt=null, DateTimeOffset? EndedAt=null,
    double? StartSoc=null, DateTimeOffset? StartSocAt=null, double? EndSoc=null, DateTimeOffset? EndSocAt=null,
    int Cycles=0, string? Reason=null, bool StopConfirmed=false, bool Adopted=false)
{
    public double? ObservedHours => StartedAt is {} start && EndedAt is {} end && StopConfirmed && end>=start ? (end-start).TotalHours : null;
    public double? NetSocUsed => StopConfirmed && StartedAt!=null && StartSoc is double a && EndSoc is double b && StartSocAt is {} at && EndSocAt is {} bt && bt>at ? a-b : null;
    public double? NetEnergyKwh => NetSocUsed*CapacityKwh/100;
    public double? ModelEnergyKwh => ObservedHours*PowerKw;
}
public sealed partial class Ledger
{
    void InitializeCamper(){
        Exec("CREATE TABLE IF NOT EXISTS CamperHistory(id TEXT PRIMARY KEY, requested TEXT NOT NULL, state TEXT NOT NULL, payload TEXT NOT NULL); UPDATE CamperHistory SET state='interrupted' WHERE state IN ('pending','running');");
    }
    public void SaveCamper(CamperRecord row){lock(sync){Exec("INSERT INTO CamperHistory(id,requested,state,payload) VALUES($id,$at,$state,$payload) ON CONFLICT(id) DO UPDATE SET state=excluded.state,payload=excluded.payload",("$id",row.Id),("$at",row.RequestedAt.ToString("O")),("$state",row.State),("$payload",JsonSerializer.Serialize(row,json)));}}
    public List<CamperRecord> CamperHistory(){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT state,payload FROM CamperHistory ORDER BY requested DESC LIMIT 500";using var r=c.ExecuteReader();var rows=new List<CamperRecord>();while(r.Read())if(JsonSerializer.Deserialize<CamperRecord>(r.GetString(1),json) is {} row)rows.Add(row with{State=r.GetString(0)});return rows;}}
}
