using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;
using Microsoft.AspNetCore.DataProtection;
namespace AudiConnect;
public sealed class PrivateData : IDisposable
{
    public string Path {get;}
    readonly FileStream owner;
    public PrivateData(string path) {
        Path=System.IO.Path.GetFullPath(path);Directory.CreateDirectory(Path);
        if(new DirectoryInfo(Path).Attributes.HasFlag(FileAttributes.ReparsePoint))throw new InvalidOperationException("unsafe_data_directory");
        if(!OperatingSystem.IsWindows())File.SetUnixFileMode(Path,UnixFileMode.UserRead|UnixFileMode.UserWrite|UnixFileMode.UserExecute);
        owner=new FileStream(System.IO.Path.Combine(Path,"runtime.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);
    }
    public static void AtomicWrite(string path,string text) {
        var temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try {using(var f=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {if(!OperatingSystem.IsWindows())File.SetUnixFileMode(temp,UnixFileMode.UserRead|UnixFileMode.UserWrite);f.Write(Encoding.UTF8.GetBytes(text));f.Flush(true);}File.Move(temp,path,true);}finally{File.Delete(temp);}
    }
    public void Dispose()=>owner.Dispose();
}
public sealed class VehicleIdentity(PrivateData data,IDataProtectionProvider dp)
{
    string FilePath=>System.IO.Path.Combine(data.Path,"vin.enc");
    IDataProtector Protector=>dp.CreateProtector("AudiConnect.VIN.v1");
    public string? Get()=>File.Exists(FilePath)?Protector.Unprotect(File.ReadAllText(FilePath)):null;
    public bool Configured=>Get()!=null;
    public void Set(string vin) {vin=vin.Trim().ToUpperInvariant();if(!Rules.ValidVin(vin))throw new AudiException("invalid_vehicle_id");var old=Get();if(old!=null&&old!=vin)throw new AudiException("configured_vin_differs");if(old==null)PrivateData.AtomicWrite(FilePath,Protector.Protect(vin));}
    internal void ReplaceAfterReset(string vin) {if(!Rules.ValidVin(vin))throw new AudiException("invalid_vehicle_id");PrivateData.AtomicWrite(FilePath,Protector.Protect(vin));}
    public void Clear()=>File.Delete(FilePath);
}
public sealed partial class Ledger : IDisposable
{
    readonly SqliteConnection db; readonly object sync=new();
    readonly JsonSerializerOptions json=new(JsonSerializerDefaults.Web);
    public Ledger(PrivateData data) {
        db=new SqliteConnection(new SqliteConnectionStringBuilder{DataSource=System.IO.Path.Combine(data.Path,"audi.sqlite3"),Pooling=false}.ToString());db.Open();
        Exec("PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL; PRAGMA secure_delete=ON; CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY,command TEXT NOT NULL,parameters TEXT NOT NULL,state TEXT NOT NULL,error TEXT,created TEXT NOT NULL); CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY AUTOINCREMENT,created TEXT NOT NULL,payload TEXT NOT NULL); CREATE TABLE IF NOT EXISTS flags(key TEXT PRIMARY KEY,value TEXT NOT NULL);");
        bool hasResult=false;
        using(var columns=db.CreateCommand()){columns.CommandText="PRAGMA table_info(operations)";using var rows=columns.ExecuteReader();while(rows.Read())if(rows.GetString(1)=="result")hasResult=true;}
        if(!hasResult)Exec("ALTER TABLE operations ADD COLUMN result TEXT");
        Exec("INSERT OR REPLACE INTO flags SELECT 'recovery','1' WHERE EXISTS(SELECT 1 FROM operations WHERE state='running' AND command IN ('start','camper')); UPDATE operations SET state='outcome_unknown' WHERE state='running';");
        InitializeTrips();InitializeCharges();InitializeSmart();InitializeCamper();InitializeBatteryHealth();
    }
    void Exec(string sql,params (string,object?)[] args){using var cmd=db.CreateCommand();cmd.CommandText=sql;foreach(var (k,v) in args)cmd.Parameters.AddWithValue(k,v??DBNull.Value);cmd.ExecuteNonQuery();}
    public bool Recovery { get {lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT value FROM flags WHERE key='recovery'";return c.ExecuteScalar() as string=="1";}} }
    public DateTimeOffset? Watermark { get {lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT value FROM flags WHERE key='watermark'";return DateTimeOffset.TryParse(c.ExecuteScalar() as string,out var t)?t:null;}} }
    public void SaveWatermark(DateTimeOffset stamp){lock(sync){if(Watermark is {} old && stamp<=old)return;Exec("INSERT OR REPLACE INTO flags VALUES('watermark',$v)",("$v",stamp.ToString("O")));}}
    public void SetRecovery(bool value){lock(sync)Exec("INSERT OR REPLACE INTO flags VALUES('recovery',$v)",("$v",value?"1":"0"));}
    public (Operation Op,bool New) Begin(string id,string command,object args){lock(sync){var p=JsonSerializer.Serialize(args,json);using(var c=db.CreateCommand()){c.CommandText="SELECT command,parameters,state,error,created,result FROM operations WHERE id=$id";c.Parameters.AddWithValue("$id",id);using var r=c.ExecuteReader();if(r.Read()){if(r.GetString(0)!=command||r.GetString(1)!=p)throw new AudiException("request_conflict");return(new(id,command,r.GetString(2),r.IsDBNull(3)?null:r.GetString(3),DateTimeOffset.Parse(r.GetString(4)),r.IsDBNull(5)?null:r.GetString(5)),false);}}var now=DateTimeOffset.UtcNow;Exec("INSERT INTO operations(id,command,parameters,state,error,created) VALUES($id,$cmd,$p,'running',NULL,$at)",("$id",id),("$cmd",command),("$p",p),("$at",now.ToString("O")));return(new(id,command,"running",null,now),true);}}
    public Operation? Find(string id){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT command,state,error,created,result FROM operations WHERE id=$id";c.Parameters.AddWithValue("$id",id);using var r=c.ExecuteReader();return r.Read()?new(id,r.GetString(0),r.GetString(1),r.IsDBNull(2)?null:r.GetString(2),DateTimeOffset.Parse(r.GetString(3)),r.IsDBNull(4)?null:r.GetString(4)):null;}}
    public Operation? LastClimateOperation(){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT id,command,state,error,created,result FROM operations WHERE command IN ('start','stop','restart','camper','camper_stop') AND (error IS NULL OR error NOT IN ('confirm_stop_before_retry','vehicle_busy')) ORDER BY rowid DESC LIMIT 1";using var r=c.ExecuteReader();return r.Read()?new(r.GetString(0),r.GetString(1),r.GetString(2),r.IsDBNull(3)?null:r.GetString(3),DateTimeOffset.Parse(r.GetString(4)),r.IsDBNull(5)?null:r.GetString(5)):null;}}
    public DateTimeOffset? LastUnknownAccessAt(){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT created FROM operations WHERE command IN ('lock','unlock') AND state='outcome_unknown' ORDER BY created DESC LIMIT 1";return DateTimeOffset.TryParse(c.ExecuteScalar() as string,out var t)?t:null;}}
    public void Finish(string id,string state,string? error=null,string? result=null){lock(sync)Exec("UPDATE operations SET state=$s,error=$e,result=$r WHERE id=$id",("$s",state),("$e",error),("$r",result),("$id",id));}
    public void Save(Snapshot snap){lock(sync){var p=JsonSerializer.Serialize(snap,json);if(Encoding.UTF8.GetByteCount(p)>3*1024*1024)throw new AudiException("snapshot_too_large");using var tx=db.BeginTransaction();using(var c=db.CreateCommand()){c.Transaction=tx;c.CommandText="INSERT INTO snapshots(created,payload) VALUES($at,$p); DELETE FROM snapshots WHERE id NOT IN (SELECT id FROM snapshots ORDER BY id DESC LIMIT 16);";c.Parameters.AddWithValue("$at",snap.SavedAt.ToString("O"));c.Parameters.AddWithValue("$p",p);c.ExecuteNonQuery();}SaveTrips(snap,tx);SaveCharge(snap,tx);SaveSmart(snap,tx);tx.Commit();}}
    public List<Snapshot> History(){lock(sync){using var c=db.CreateCommand();c.CommandText="SELECT payload FROM snapshots ORDER BY id DESC LIMIT 16";using var r=c.ExecuteReader();var list=new List<Snapshot>();while(r.Read())if(JsonSerializer.Deserialize<Snapshot>(r.GetString(0),json) is {} s)list.Add(s);return list;}}
    public void Reset(){lock(sync)Exec("DELETE FROM snapshots; DELETE FROM TripHistory; DELETE FROM ChargeHistory; DELETE FROM SmartHistory; DELETE FROM CamperHistory; DELETE FROM BatteryHealthSamples; DELETE FROM BatteryHealthProbes; UPDATE operations SET state='failed',error='account_reset',parameters='{}',result=NULL; DELETE FROM flags;");}
    public void Dispose()=>db.Dispose();
}
