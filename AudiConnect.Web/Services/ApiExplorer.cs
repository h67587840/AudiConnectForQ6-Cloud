using System.Text.RegularExpressions;
namespace AudiConnect;

public sealed record ExplorerRequest(string[]? Jobs,string? Label,bool Combined,bool Confirmed);
public sealed record ExplorerQueryResult(string Query,int? HttpStatus,string Result);
// No arbitrary host/path/method: only the configured vehicle's existing read-only selective-status route.
public sealed class ApiExplorerService(AudiProtocol protocol,TokenVault vault,VehicleIdentity identity,ApiDiagnostics diagnostics)
{
    public static string[] Validate(ExplorerRequest request){
        if(!request.Confirmed||request.Label is not ("on" or "off" or "general")||request.Jobs is not {Length:>=1 and <=8})throw new AudiException("invalid_explorer_jobs");
        if(request.Jobs.Any(j=>j==null||!Regex.IsMatch(j,@"\A[A-Za-z][A-Za-z0-9]{0,63}\z")))throw new AudiException("invalid_explorer_jobs");
        var jobs=request.Jobs.Distinct(StringComparer.Ordinal).ToArray();
        if((jobs.Contains("all",StringComparer.OrdinalIgnoreCase)&&jobs.Length!=1)||(request.Combined&&jobs.Contains("parkingposition")&&jobs.Length!=1))throw new AudiException("invalid_explorer_jobs");
        return jobs;
    }
    public async Task<ExplorerQueryResult[]> Query(ExplorerRequest request,CancellationToken ct){
        var jobs=Validate(request);
        if(!diagnostics.RawStatus().Active)throw new AudiException("raw_capture_required");
        if(!diagnostics.BeginProbe())throw new AudiException("probe_cooldown");
        using var deadline=CancellationTokenSource.CreateLinkedTokenSource(ct);deadline.CancelAfter(TimeSpan.FromSeconds(45));
        var vin=identity.Get()??throw new AudiException("configure_vehicle_first");
        var (market,access)=await vault.Get(deadline.Token);
        var url=AudiProtocol.ValidateBase(market.BaseUrl)+"/vehicles/"+Uri.EscapeDataString(vin)+"/selectivestatus?jobs=";
        var queries=request.Combined?new[]{string.Join(",",jobs)}:jobs;
        var results=new List<ExplorerQueryResult>(); bool stop=false;
        foreach(var query in queries){
            if(stop||deadline.IsCancellationRequested||!diagnostics.RawStatus().Active){results.Add(new(query,null,"not_attempted"));continue;}
            int? http=null;string result="not_returned";
            try{
                if(results.Count>0)await Task.Delay(1000,deadline.Token);
                var parking=query=="parkingposition";
                var source="explorer/"+request.Label+"/"+(parking?"parkingposition":"selectivestatus?jobs="+query);
                var (status,body)=await protocol.Send("GET",parking?url[..url.IndexOf("/selectivestatus?jobs=",StringComparison.Ordinal)]+"/parkingposition":url+string.Join(",",query.Split(',').Select(Uri.EscapeDataString)),token:access,ct:deadline.Token,diagnostics:(s,_)=>http=s,rawResponse:diagnostics.RawCapture("GET",source));http=status;
                result=status switch{204=>"no_content",401=>"authorization_required",403=>"access_denied",404=>"not_available",429=>"rate_limited",>=500=>"service_unavailable",>=200 and <300=>body is System.Text.Json.Nodes.JsonObject {Count:0}?"not_returned":DeepDiagnosticProjection.HasError(body)?"partial_error":"returned",_=>"request_rejected"};
                if(status is 401 or 429 or >=500)stop=true;
            }catch(OperationCanceledException) when(!ct.IsCancellationRequested){result="read_deadline";stop=true;}
            catch(AudiException e){result=e.Code;stop=true;}
            results.Add(new(query,http,result));
        }
        ct.ThrowIfCancellationRequested();return results.ToArray();
    }
}
