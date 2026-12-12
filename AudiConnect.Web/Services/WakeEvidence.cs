namespace AudiConnect;
public static class WakeEvidence
{
    public static bool NewStamp(DateTimeOffset? stamp,DateTimeOffset sent,DateTimeOffset? baseline,DateTimeOffset now)
        => Rules.Fresh(stamp,now,180)&&stamp>sent&&(!(baseline<=now)||stamp>baseline);
    public static bool Climate(Observation o,DateTimeOffset sent,DateTimeOffset? baseline,DateTimeOffset? watermark,DateTimeOffset now)
        => o.State is ("on" or "off")&&NewStamp(o.CapturedAt,sent,baseline,now)&&!(o.CapturedAt<watermark);
    // Cloud success is tied to the request ID by CommandCore. This is permission to
    // attempt the explicit manual climate action, NOT evidence that the car woke.
    public static bool ClimateReadAfterCloudSuccess(Observation o,DateTimeOffset? watermark,DateTimeOffset now)
        => o.State is ("on" or "off")&&o.CapturedAt is {} stamp&&stamp<=now&&!(stamp<watermark);
    // A cooldown is not an Audi acknowledgement. Only a fresh readable sample
    // can authorize the next explicit operation; never reuse cloud-only permission.
    public static bool ClimateReadyAfterCooldown(Observation o,DateTimeOffset? watermark,DateTimeOffset now)
        => o.State is ("on" or "off")&&Rules.Fresh(o.CapturedAt,now,180)&&!(o.CapturedAt<watermark);
    public static async Task<Observation> RecheckAfterCooldown(Func<CancellationToken,Task<Observation>> read,Func<Observation,bool> ready,CancellationToken ct,Action<int,Observation?>? progress=null,Func<TimeSpan,CancellationToken,Task>? delay=null){
        using var deadline=CancellationTokenSource.CreateLinkedTokenSource(ct);deadline.CancelAfter(TimeSpan.FromSeconds(30));
        try{
            for(int i=0;i<3;i++){
                if(i>0)await (delay!=null?delay(TimeSpan.FromSeconds(5),deadline.Token):Task.Delay(TimeSpan.FromSeconds(5),deadline.Token));
                deadline.Token.ThrowIfCancellationRequested();
                progress?.Invoke(i+1,null);
                var sample=await read(deadline.Token);
                deadline.Token.ThrowIfCancellationRequested();
                progress?.Invoke(i+1,sample);
                if(ready(sample))return sample;
            }
        }catch(OperationCanceledException) when(!ct.IsCancellationRequested){}
        ct.ThrowIfCancellationRequested();
        throw new AudiException("wake_cooldown_status_unavailable");
    }
    public static bool AccessReady(string? state,DateTimeOffset? stamp,DateTimeOffset now)
        => state is ("locked" or "unlocked")&&Rules.Fresh(stamp,now,180);
}
