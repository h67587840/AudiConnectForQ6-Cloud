using Microsoft.Data.Sqlite;
namespace AudiConnect;

// The provider exposes latest short-/long-term driving memories, not a complete trip feed.
public sealed record TripMemory(string Kind, DateTimeOffset EndAt, DateTimeOffset FirstSeenAt, DateTimeOffset LastSeenAt,
    double? DistanceKm, double? EnergyKwh, double? EfficiencyKmPerKwh, double? AverageSpeedKmh,
    double? DurationMinutes, double? StartOdometerKm, double? EndOdometerKm, bool Conflict=false);

public static class TripProjection
{
    public static IEnumerable<TripMemory> FromSnapshot(Snapshot snapshot)
    {
        foreach (var kind in new[]{"trip_short","trip_long"})
        {
            var fields=snapshot.Fields.Where(f=>f.Group==kind && f.Quality=="ok" && f.CapturedAt!=null && f.CapturedAt<=snapshot.SavedAt).ToArray();
            if(fields.Length==0 || fields.Select(f=>f.CapturedAt).Distinct().Count()!=1)continue;
            var end=fields[0].CapturedAt!.Value.ToUniversalTime();
            // Do not treat local capture time or an undated memory as a trip identity.
            double? Number(string key){var matches=fields.Where(f=>f.Id==kind+"_"+key).ToArray();if(matches.Length!=1)return null;var value=matches[0].Number;return value is double n && double.IsFinite(n)&&n>=0?n:null;}
            var km=Number("distance");var kwh=Number("total_energy");var efficiency=Number("average_energy");var speed=Number("average_speed");var duration=Number("duration");var start=Number("start_odometer");var finish=Number("end_odometer");
            if(km==null&&kwh==null&&duration==null)continue;
            if(start!=null&&finish!=null&&start>finish)continue;
            var conflict=snapshot.Fields.Any(f=>f.Group==kind&&f.CapturedAt==end&&f.Quality=="conflict");
            yield return new(kind,end,snapshot.SavedAt.ToUniversalTime(),snapshot.SavedAt.ToUniversalTime(),km,kwh,efficiency,speed,duration,start,finish,conflict);
        }
    }
}

public sealed partial class Ledger
{
    const string TripSchema="""
        CREATE TABLE IF NOT EXISTS TripHistory (
          kind TEXT NOT NULL CHECK(kind IN ('trip_short','trip_long')), end_at TEXT NOT NULL,
          first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
          distance_km REAL, energy_kwh REAL, efficiency REAL, avg_speed REAL, duration_min REAL,
          start_odometer REAL, end_odometer REAL, conflict INTEGER NOT NULL DEFAULT 0,
          PRIMARY KEY(kind,end_at));
        CREATE INDEX IF NOT EXISTS ix_trip_history_end ON TripHistory(end_at DESC);
        """;
    void InitializeTrips(){
        lock(sync){
            Exec(TripSchema);
            using(var c=db.CreateCommand()){c.CommandText="SELECT value FROM flags WHERE key='trip_backfill_v1'";if(c.ExecuteScalar() as string=="1")return;}
            var previous=History();using var tx=db.BeginTransaction();
            foreach(var s in previous.AsEnumerable().Reverse())SaveTrips(s,tx);
            using(var c=db.CreateCommand()){c.Transaction=tx;c.CommandText="INSERT OR REPLACE INTO flags VALUES('trip_backfill_v1','1')";c.ExecuteNonQuery();}tx.Commit();
        }
    }
    void SaveTrips(Snapshot snapshot,SqliteTransaction tx){
        foreach(var t in TripProjection.FromSnapshot(snapshot)){
            using var c=db.CreateCommand();c.Transaction=tx;
            // Same memory timestamp: enrich missing values, preserve first known values, flag conflicts.
            c.CommandText="""
                INSERT INTO TripHistory(kind,end_at,first_seen,last_seen,distance_km,energy_kwh,efficiency,avg_speed,duration_min,start_odometer,end_odometer,conflict)
                VALUES($kind,$end,$first,$last,$km,$kwh,$eff,$speed,$min,$start,$finish,$conflict)
                ON CONFLICT(kind,end_at) DO UPDATE SET
                  last_seen=MAX(TripHistory.last_seen,excluded.last_seen),first_seen=MIN(TripHistory.first_seen,excluded.first_seen),
                  conflict=CASE WHEN TripHistory.conflict=1 OR excluded.conflict=1 OR
                    ABS(TripHistory.distance_km-excluded.distance_km)>0.01 OR
                    ABS(TripHistory.energy_kwh-excluded.energy_kwh)>0.01 OR
                    ABS(TripHistory.duration_min-excluded.duration_min)>0.01 OR
                    ABS(TripHistory.start_odometer-excluded.start_odometer)>0.01 OR
                    ABS(TripHistory.end_odometer-excluded.end_odometer)>0.01 THEN 1 ELSE 0 END,
                  distance_km=COALESCE(TripHistory.distance_km,excluded.distance_km),energy_kwh=COALESCE(TripHistory.energy_kwh,excluded.energy_kwh),
                  efficiency=COALESCE(TripHistory.efficiency,excluded.efficiency),avg_speed=COALESCE(TripHistory.avg_speed,excluded.avg_speed),
                  duration_min=COALESCE(TripHistory.duration_min,excluded.duration_min),start_odometer=COALESCE(TripHistory.start_odometer,excluded.start_odometer),end_odometer=COALESCE(TripHistory.end_odometer,excluded.end_odometer)
                """;
            foreach(var (k,v) in new (string,object?)[]{("$kind",t.Kind),("$end",t.EndAt.ToString("O")),("$first",t.FirstSeenAt.ToString("O")),("$last",t.LastSeenAt.ToString("O")),("$km",t.DistanceKm),("$kwh",t.EnergyKwh),("$eff",t.EfficiencyKmPerKwh),("$speed",t.AverageSpeedKmh),("$min",t.DurationMinutes),("$start",t.StartOdometerKm),("$finish",t.EndOdometerKm),("$conflict",t.Conflict?1:0)})c.Parameters.AddWithValue(k,v??DBNull.Value);
            c.ExecuteNonQuery();
        }
    }
    public (List<TripMemory> Records,bool Truncated,TripMemory? Baseline) Trips(DateTimeOffset from,DateTimeOffset until){
        lock(sync){
            const string columns="kind,end_at,first_seen,last_seen,distance_km,energy_kwh,efficiency,avg_speed,duration_min,start_odometer,end_odometer,conflict";
            List<TripMemory> Read(string sql,bool includeUntil){
                using var c=db.CreateCommand();c.CommandText=sql;
                c.Parameters.AddWithValue("$from",from.ToUniversalTime().ToString("O"));
                if(includeUntil)c.Parameters.AddWithValue("$until",until.ToUniversalTime().ToString("O"));
                using var r=c.ExecuteReader();var rows=new List<TripMemory>();
                while(r.Read()){double? N(int i)=>r.IsDBNull(i)?null:r.GetDouble(i);rows.Add(new(r.GetString(0),DateTimeOffset.Parse(r.GetString(1)),DateTimeOffset.Parse(r.GetString(2)),DateTimeOffset.Parse(r.GetString(3)),N(4),N(5),N(6),N(7),N(8),N(9),N(10),r.GetInt64(11)!=0));}
                return rows;
            }
            var rows=Read("SELECT "+columns+" FROM TripHistory WHERE end_at >= $from AND end_at < $until ORDER BY end_at DESC,kind LIMIT 10001",true);
            bool truncated=rows.Count>10000;if(truncated)rows.RemoveAt(rows.Count-1);
            // Include even a conflicting preceding record: the client must not bridge across it.
            var baseline=Read("SELECT "+columns+" FROM TripHistory WHERE kind='trip_long' AND end_at < $from ORDER BY end_at DESC LIMIT 1",false).FirstOrDefault();
            return(rows,truncated,baseline);
        }
    }
}
