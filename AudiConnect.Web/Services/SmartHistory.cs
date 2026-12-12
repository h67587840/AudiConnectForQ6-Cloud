using Microsoft.Data.Sqlite;
using System.Text.Json;
namespace AudiConnect;
public sealed record SmartSample(DateTimeOffset SavedAt, double? Battery, DateTimeOffset? BatteryAt, double? Range, string? Lock, string Climate);
public sealed partial class Ledger
{
    void InitializeSmart() => Exec("CREATE TABLE IF NOT EXISTS SmartHistory(id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL);");
    void SaveSmart(Snapshot snap, SqliteTransaction tx)
    {
        FieldValue? Field(string id) {
            var fields=snap.Fields.Where(f=>f.Id==id && f.CapturedAt.HasValue && f.CapturedAt.Value<=snap.SavedAt && snap.SavedAt-f.CapturedAt.Value<=TimeSpan.FromMinutes(30)).OrderByDescending(f=>f.CapturedAt).ToList();
            if(fields.Count==0)return null;
            var first=fields[0];return first.Quality=="ok" && fields.Where(f=>f.CapturedAt==first.CapturedAt).All(f=>f.Quality=="ok" && f.Display==first.Display)?first:null;
        }
        var o=snap.Observation;var sample=new SmartSample(snap.SavedAt,o.Battery,o.BatteryAt,Field("range")?.Number,Field("door_lock")?.Display,o.CapturedAt.HasValue && o.CapturedAt.Value<=snap.SavedAt && snap.SavedAt-o.CapturedAt.Value<=TimeSpan.FromMinutes(30)?o.State:"unknown");
        using var c=db.CreateCommand();c.Transaction=tx;c.CommandText="INSERT INTO SmartHistory(payload) VALUES($p); DELETE FROM SmartHistory WHERE id NOT IN (SELECT id FROM SmartHistory ORDER BY id DESC LIMIT 5000);";c.Parameters.AddWithValue("$p",JsonSerializer.Serialize(sample,json));c.ExecuteNonQuery();
    }
    public List<SmartSample> SmartHistory(){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT payload FROM SmartHistory ORDER BY id DESC LIMIT 5000";using var r=c.ExecuteReader();var rows=new List<SmartSample>();while(r.Read())if(JsonSerializer.Deserialize<SmartSample>(r.GetString(0),json) is {} row)rows.Add(row);return rows;}}
}
