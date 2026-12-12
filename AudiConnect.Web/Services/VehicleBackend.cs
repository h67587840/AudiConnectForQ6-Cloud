using System.Text.Json.Nodes;
using System.Globalization;
namespace AudiConnect;
public interface IVehicleBackend
{
    Task<Observation> Read(CancellationToken ct);
    Task<Snapshot> ReadFull(CancellationToken ct);
    Task Command(string command,Action guard,CancellationToken ct);
}
public interface IObservedCommandBackend
{
    Task<Observation> CommandObserved(string command,Action guard,Func<Observation,ConfirmationEvidence> confirm,CancellationToken ct,Action<ClimateCommandView>? progress=null);
}
public interface IClimateWakeBackend
{
    Task<(Observation Sample,bool CloudOnly)> WakeForClimate(DateTimeOffset? baseline,DateTimeOffset? watermark,CancellationToken ct,Action<ClimateCommandView>? progress=null);
}
public sealed class FieldRegistry
{
    readonly JsonNode registry;
    public FieldRegistry(string file){registry=JsonNode.Parse(File.ReadAllText(file))!;}
    public string[] DiagnosticPatterns()=>registry["fields"]!.AsArray().Where(f=>f!=null).SelectMany(f=>f!["paths"]!.AsArray()).Select(n=>{
        var p=(string)n!;if(!p.StartsWith('@'))return "/data/selectivestatus/"+p;
        var split=p.IndexOf('/');var source=p[1..split];return "/data/"+(source=="parking"?"parkingposition":source)+p[split..];
    }).ToArray();
    public List<FieldValue> Project(Dictionary<string,JsonNode> sources,string? privateVin=null){
        var result=new List<FieldValue>();
        foreach(var f in registry["fields"]!.AsArray()){
            if(f==null)continue;
            string id=(string)f["key"]!,kind=(string)f["kind"]!,group=(string)f["group"]!,label=(string)f["label"]!;
            // Avoid exposing arbitrary free text (e.g. saved charging location names).
            if(kind=="text")continue;
            foreach(var patternNode in f["paths"]!.AsArray()){
                var pattern=(string)patternNode!;var source="selectivestatus";
                if(pattern.StartsWith('@')){var split=pattern.IndexOf('/');source=pattern[1..split];pattern=pattern[(split+1)..];if(source=="parking")source="parkingposition";}
                if(!sources.TryGetValue(source,out var root))continue;
                var timestampKey=source.StartsWith("trip_")?"tripEndTimestamp":"carCapturedTimestamp";
                void Walk(JsonNode? node,string[] parts,int i,string path,DateTimeOffset? stamp,string? location){
                    if(node is JsonObject obj){stamp=Rules.Stamp(obj[timestampKey])??stamp;var name=Rules.Str(obj["name"]);if(name!=null)location=Rules.Str(Rules.At(registry,"locations/"+name))??location;}
                    if(i<parts.Length){if(parts[i]=="*"&&node is JsonArray arr){for(var k=0;k<arr.Count;k++)Walk(arr[k],parts,i+1,path+"/"+k,stamp,location);}else if(node is JsonObject o&&o.ContainsKey(parts[i]))Walk(o[parts[i]],parts,i+1,path+"/"+parts[i],stamp,location);return;}
                    if((id is "doors" or "windows" or "window_open" or "lights") && location==null)return;
                    if(id=="battery"&&path.Contains("/rangeStatus/")){var engine=path.Contains("/primaryEngine/")?"primaryEngine":"secondaryEngine";if(Rules.Str(Rules.At(root,"fuelStatus/rangeStatus/value/"+engine+"/type"))!="electric")return;}
                    if(Rules.Str(node)=="unsupported"||node is JsonArray a&&a.Any(x=>Rules.Str(x)=="unsupported"))return;
                    string quality="ok",display="未提供";double? number=null;
                    if(node==null)quality="missing";
                    else if(kind is "number" or "duration" or "energy_total" or "energy_efficiency"){
                        var bounds=f["bounds"]!.AsArray();number=Rules.Num(node,Rules.Num(bounds[0]),Rules.Num(bounds[1]));
                        if(kind=="energy_efficiency")number=number>0?100/number:null;
                        if(kind=="duration"&&number!=null&&number!=Math.Truncate(number.Value))number=null;
                        if(number==null){quality="invalid";display="數值無法判讀";}else display=number.Value.ToString("0.##",CultureInfo.InvariantCulture)+" "+Rules.Str(f["unit"]);
                    }else if(kind=="bool"){
                        if(node is JsonValue v&&v.TryGetValue<bool>(out var b))display=b?"已啟用":"未啟用";else{quality="invalid";display="狀態無法判讀";}
                    }else if(kind=="opening_list"){
                        if(node is JsonArray values&&values.Count is >0 and <=8){var mapped=values.Select(v=>Rules.Str(Rules.At(registry,"states/opening/"+Rules.Str(v)))).ToArray();quality=mapped.Any(x=>x==null)?"unrecognized":"ok";display=string.Join("、",mapped.Select(x=>x??"未能解讀"));}else{quality="invalid";display="狀態無法判讀";}
                    }else{var raw=Rules.Str(node);var mapped=raw==null?null:Rules.Str(Rules.At(registry,"states/"+kind+"/"+raw));display=mapped??"未能解讀的狀態";if(mapped==null)quality="unrecognized";}
                    if(quality=="ok"&&Rules.Str(f["evidence"])=="inference")quality="inferred";
                    if(privateVin!=null&&display.Contains(privateVin,StringComparison.OrdinalIgnoreCase))return;
                    result.Add(new(id,"/data/"+source+path,group,(location==null?"":location+" ")+label,display,number,stamp,quality));
                }
                Walk(root,pattern.Split('/'),0,"",null,null);
            }
        }
        return result.GroupBy(f=>f.Id is "doors" or "windows" or "window_open" or "lights" || f.Path.Contains("/profiles/")||f.Path.Contains("/timers/")?f.Path:f.Id).Select(g=>{
            var best=g.OrderByDescending(x=>x.CapturedAt).ThenByDescending(x=>x.Quality=="ok").First();
            var conflict=g.Where(x=>x.CapturedAt==best.CapturedAt&&x.Quality=="ok").Select(x=>x.Display).Distinct().Count()>1;
            return conflict?best with{Number=null,Display="來源回報不一致",Quality="conflict"}:best;
        }).ToList();
    }
}
public sealed class LiveBackend(AudiProtocol protocol,TokenVault vault,VehicleIdentity identity,FieldRegistry registry,IConfiguration config,ApiDiagnostics? diagnostics=null,AccessPinSettings? accessPins=null):IVehicleBackend,IObservedCommandBackend,ITemperatureBackend,IClimateSettingsBackend,IClimateWakeBackend
{
    readonly bool controlsConfigured=config.GetValue<bool>("Audi:EnableLiveControls");
    public const string Jobs="access,activeventilation,automation,auxiliaryheating,userCapabilities,charging,chargingProfiles,batteryChargingCare,climatisation,climatisationTimers,departureTimers,fuelStatus,vehicleLights,lvBattery,readiness,vehicleHealthInspection,vehicleHealthWarnings,oilLevel,measurements,batterySupport,chargingTimers,departureProfiles";
    readonly DriveStatusMapping drive=new(config);
    string WithDriveJob(string jobs){
        var job=drive.Job??(config.GetValue<bool>("Audi:DriveStatus:ProbeIgnitionJob")?"ignition":null);
        return job!=null&&!jobs.Split(',').Contains(job)?jobs+","+job:jobs;
    }
    // Shared per-backend wake receipt time: automatic wake respects recent manual/camper wakes too.
    readonly object wakeSync=new();
    DateTimeOffset? lastWakeSentAt;
    JsonObject? reportedClimate;
    DateTimeOffset settingsReadAt;
    Observation Parse(JsonNode? payload){
        double? target=double.TryParse(config["Audi:Climate:TargetTemperatureC"],NumberStyles.Float,CultureInfo.InvariantCulture,out var parsed)?parsed:null;
        reportedClimate=ClimateCommands.Settings(payload,target);settingsReadAt=DateTimeOffset.UtcNow;
        return drive.Apply(Rules.Parse(payload),payload);
    }
    async Task<JsonNode> Call(string method,string suffix,CancellationToken ct,Action? guard=null,string collection="vehicles",Action<int,Dictionary<string,string>>? capture=null,JsonObject? json=null,bool pending=false){
        var vin=identity.Get()??throw new AudiException("configure_vehicle_first");var (p,access)=await vault.Get(ct);
        var url=AudiProtocol.ValidateBase(p.BaseUrl)+"/"+collection+"/"+Uri.EscapeDataString(vin)+"/"+suffix;
        var (status,body)=await protocol.Send(method,url,token:access,guard:guard,ct:ct,diagnostics:capture,json:json,rawResponse:diagnostics?.RawCapture(method,collection+"/"+suffix));
        // Command rejection (notably 403) does not by itself invalidate readable OAuth credentials.
        // Only expose numeric Audi error codes or known safe OAuth identifiers, never raw response bodies.
        bool command=method is "POST" or "PUT";
        string? apiCode=command||pending?ClimateCommands.ErrorCode(body):null;
        if(status==401 || (!command&&!pending&&status==403) || (Rules.Str(Rules.At(body,"error")) is "unauthorized_client" or "invalid_token") || (Rules.Str(Rules.At(body,"error_description"))??"").Contains("invalid assertion headers",StringComparison.OrdinalIgnoreCase)){
            await vault.Reject();throw new AudiException("authorization_blocked",authorization:true,httpStatus:command||pending?status:null,apiCode:apiCode);
        }
        if(status<200||status>=300)throw new AudiException(status>=500||status==429?"service_unavailable":"request_rejected",status>=500||status==429,httpStatus:command||pending||status==429?status:null,apiCode:apiCode);
        return body;
    }
    public Task<FieldValue> SetTemperature(double celsius,CancellationToken ct,Action<TemperatureCommandView> progress)=>WriteClimateSettings(celsius,null,ct,progress);
    public Task<FieldValue> SetClimateSettings(double celsius,ClimateSettingsPatch settings,CancellationToken ct,Action<TemperatureCommandView> progress)=>WriteClimateSettings(celsius,settings,ct,progress);
    async Task<FieldValue> WriteClimateSettings(double celsius,ClimateSettingsPatch? patch,CancellationToken ct,Action<TemperatureCommandView> progress){
        if(!controlsConfigured)throw new AudiException("live_controls_disabled");
        if(!TemperatureCommands.Valid(celsius))throw new AudiException("invalid_temperature");
        if(!string.IsNullOrWhiteSpace(config["Audi:Climate:TargetTemperatureC"]))throw new AudiException("temperature_fixed_override");
        var at=DateTimeOffset.UtcNow;DateTimeOffset? sent=null;int? http=null,pendingHttp=null;int polls=0;
        string result="reading",cloud="not_checked";string? apiCode=null,correlation=null,lastError=null;FieldValue? field=null;JsonObject? json=null;
        var mode=config["Audi:Climate:TemperatureBodyMode"]??"Canonical";
        void Publish(string state,string? error=null){result=state;lastError=error;progress(new(celsius,state,http,apiCode,polls,cloud,field,error));}
        async Task<JsonNode> ReadSettings(CancellationToken token)=>await Call("GET","selectivestatus?jobs="+WithDriveJob("climatisation,readiness"),token);
        try{
            Publish("reading");var before=await ReadSettings(ct);field=TemperatureCommands.Report(before);
            if(Rules.DriveIssue(drive.Apply(Rules.Parse(before),before),DateTimeOffset.UtcNow)=="vehicle_running")throw new AudiException("vehicle_running");
            var previous=field?.CapturedAt;
            if(TemperatureCommands.Matches(field,celsius)&&(patch==null||patch.Matches(before))&&Rules.Fresh(previous,DateTimeOffset.UtcNow,180)){Publish("already_set");return field!;}
            json=TemperatureCommands.Build(before,celsius,mode,patch);
            Publish("submitting");var response=await Call("PUT","climatisation/settings",ct,guard:()=>{ct.ThrowIfCancellationRequested();sent=DateTimeOffset.UtcNow;},capture:(code,_)=>http=code,json:json);
            var requestId=ClimateCommands.RequestId(response);correlation=requestId==null?null:ClimateCommands.Correlation(requestId);
            cloud=requestId==null?"no_request_id":"accepted";Publish("confirming");
            using var limit=CancellationTokenSource.CreateLinkedTokenSource(ct);limit.CancelAfter(TimeSpan.FromSeconds(120));
            try{
                bool slow=false;
                for(int i=0;i<CommandPolling.MaxPolls;i++){
                    await Task.Delay(TimeSpan.FromSeconds(CommandPolling.DelaySeconds(i,slow)),limit.Token);polls++;slow=false;
                    if(requestId!=null&&cloud!="successful"){
                        try{var reply=await Call("GET","pendingrequests",limit.Token,capture:(code,_)=>pendingHttp=code,pending:true);var detail=ClimateCommands.Inspect(reply,requestId);cloud=detail.State;apiCode=detail.Code??apiCode;}
                        catch(AudiException e) when(!e.Authorization){cloud="pending_unavailable";apiCode=e.ApiCode??apiCode;slow=e.Retryable;if(pendingHttp==429||e.HttpStatus==429){Publish("confirming");continue;}}
                        if(cloud=="failed")throw new AudiException("audi_command_failed",httpStatus:pendingHttp,apiCode:apiCode);
                    }
                    if(!CommandPolling.ReadVehicle(cloud,polls)){Publish("confirming");continue;}
                    try{
                        var observed=await ReadSettings(limit.Token);var candidate=TemperatureCommands.Report(observed);
                        if(candidate!=null&&(field?.CapturedAt==null||candidate.CapturedAt>=field.CapturedAt))field=candidate;
                        if(TemperatureCommands.Confirmed(candidate,celsius,sent!.Value,previous,DateTimeOffset.UtcNow)&&(patch==null||patch.Matches(observed))){
                            field=candidate;Publish("vehicle_confirmed");return candidate!;
                        }
                    }catch(AudiException e) when(!e.Authorization){apiCode=e.ApiCode??apiCode;slow|=e.Retryable;}
                    Publish("confirming");
                }
            }catch(OperationCanceledException) when(!ct.IsCancellationRequested){}
            throw new AudiException("temperature_unconfirmed");
        }catch(AudiException e){
            apiCode=e.ApiCode??apiCode;
            bool uncertain=sent.HasValue&&(e.Code=="temperature_unconfirmed"||e.Retryable||e.HttpStatus is (408 or 409)||e.Authorization&&http is >=200 and <300);
            Publish(uncertain?"unconfirmed":"failed",e.DisplayCode);
            if(uncertain)throw new AudiException("temperature_unconfirmed",httpStatus:e.HttpStatus,apiCode:e.ApiCode);
            throw;
        }catch(OperationCanceledException){Publish(sent.HasValue?"unconfirmed":"cancelled",sent.HasValue?"temperature_unconfirmed":"switch_cancelled");throw;}
        catch(Exception){Publish(sent.HasValue?"unconfirmed":"failed",sent.HasValue?"temperature_unconfirmed":"operation_failed");throw new AudiException(sent.HasValue?"temperature_unconfirmed":"operation_failed");}
        finally{
            diagnostics?.RecordCommand(new(at,patch==null?"temperature_put":"climate_settings_put",mode,json?.Select(x=>x.Key).ToArray()??[],http,correlation,result,polls,pendingHttp,apiCode,cloud,CommandSentAt:sent,TargetTemperatureC:celsius,ReportedTemperatureC:field?.Number,TemperatureCapturedAt:field?.CapturedAt,TemperatureError:lastError));
            Console.WriteLine($"[AudiConnect] temperature PUT target={celsius:0.0} HTTP={http?.ToString()??"none"} result={result} polls={polls} cloud={cloud} Audi={apiCode??"none"}");
        }
    }
    public async Task<Observation> ReadForTemperatureStart(double target,CancellationToken ct,ClimateSettingsPatch? patch=null){
        var payload=await Call("GET","selectivestatus?jobs="+WithDriveJob("climatisation,fuelStatus,measurements,charging,readiness"),ct);
        var field=TemperatureCommands.Report(payload);
        if(!TemperatureCommands.Matches(field,target)||!Rules.Fresh(field?.CapturedAt,DateTimeOffset.UtcNow,180)||(patch!=null&&!patch.Matches(payload)))throw new AudiException("temperature_unconfirmed");
        return Parse(payload);
    }
    // Manual climate only: a correlated cloud success can allow the explicit action
    // after a returned, recognizable sample. Never label that stale sample vehicle-confirmed.
    public async Task<(Observation Sample,bool CloudOnly)> WakeForClimate(DateTimeOffset? baseline,DateTimeOffset? watermark,CancellationToken ct,Action<ClimateCommandView>? progress=null){
        var sent=DateTimeOffset.UtcNow;bool cloudOnly=false;
        try{
            var sample=await CommandCore("refresh",()=>sent=DateTimeOffset.UtcNow,
                o=>new ConfirmationEvidence(WakeEvidence.Climate(o,sent,baseline,watermark,DateTimeOffset.UtcNow),"climate_wake_check",sent,watermark,null,baseline,null),ct,
                v=>{if(v.Result=="cloud_success_read_returned")cloudOnly=true;progress?.Invoke(v);},automaticWake:true,
                cloudWakeRead:o=>WakeEvidence.ClimateReadAfterCloudSuccess(o,watermark,DateTimeOffset.UtcNow),confirmationSeconds:30);
            return (sample??throw new AudiException("wake_unconfirmed"),cloudOnly);
        }catch(AudiException e) when(e.Code=="wake_cooldown"){
            Console.WriteLine("[AudiConnect] climate wake cooldown: skip duplicate POST; recheck current climate via GET only");
            var sample=await WakeEvidence.RecheckAfterCooldown(Read,o=>WakeEvidence.ClimateReadyAfterCooldown(o,watermark,DateTimeOffset.UtcNow),ct,
                (poll,o)=>progress?.Invoke(new("refresh","wake_cooldown_rechecking","not_checked",poll,null,null,null,null,LatestObservedCapturedAt:o?.CapturedAt)));
            Console.WriteLine($"[AudiConnect] climate wake cooldown recheck: state={sample.State} captured={sample.CapturedAt:O}; fresh read, no wake POST");
            return (sample,false);
        }catch(AudiException e) when(e.Code=="vehicle_confirmation_timeout"){throw new AudiException("climate_wake_unconfirmed",httpStatus:e.HttpStatus,apiCode:e.ApiCode);}
        catch(AudiException e) when(!e.Authorization&&e.Code is ("audi_command_failed" or "request_rejected")){throw new AudiException("wake_rejected",httpStatus:e.HttpStatus,apiCode:e.ApiCode);}
    }
    async Task<Observation> WakeForControl(Action guard,Func<Observation,ConfirmationEvidence> confirm,CancellationToken ct,Action<ClimateCommandView>? progress=null,Func<CancellationToken,Task<Observation>>? reader=null,Func<Observation,bool>? cooldownReady=null){
        try{return await CommandCore("refresh",guard,confirm,ct,progress,reader,automaticWake:true)??throw new AudiException("wake_unconfirmed");}
        catch(AudiException e) when(e.Code=="wake_cooldown"&&reader!=null&&cooldownReady!=null){
            Console.WriteLine("[AudiConnect] access wake cooldown: skip duplicate POST; recheck current access via GET only");
            return await WakeEvidence.RecheckAfterCooldown(reader,cooldownReady,ct,(poll,o)=>progress?.Invoke(new("refresh","wake_cooldown_rechecking","not_checked",poll,null,null,null,null,LatestObservedCapturedAt:o?.CapturedAt)));
        }
        catch(AudiException e) when(e.Code=="vehicle_confirmation_timeout"){throw new AudiException("wake_unconfirmed",httpStatus:e.HttpStatus,apiCode:e.ApiCode);}
        catch(AudiException e) when(!e.Authorization&&e.Code is ("audi_command_failed" or "request_rejected")){throw new AudiException("wake_rejected",httpStatus:e.HttpStatus,apiCode:e.ApiCode);}
    }
    public bool AccessEnabled=>controlsConfigured&&config.GetValue<bool>("Audi:EnableLiveAccess")&&accessPins?.CanStoreLive==true;
    public async Task<string> SetAccess(string action,CancellationToken ct,Action<string>? progress=null){
        if(!AccessEnabled||action is not ("lock" or "unlock"))throw new AudiException("lock_live_unverified");
        using var overall=CancellationTokenSource.CreateLinkedTokenSource(ct);overall.CancelAfter(TimeSpan.FromSeconds(60));ct=overall.Token;
        var at=DateTimeOffset.UtcNow;DateTimeOffset? sent=null;int? http=null,pendingHttp=null;int polls=0;string cloud="not_checked",result="not_sent";string? correlation=null,code=null;
        string? pin=null;var accessTrace=new List<AccessPollDiagnostic>();string? safeAudiCode=null;
        try{
            progress?.Invoke("preflight");
            Task<JsonNode> ReadAccess(CancellationToken token)=>Call("GET","selectivestatus?jobs="+WithDriveJob("access,userCapabilities,readiness"),token);
            var before=await ReadAccess(ct);
            void CheckAccess(JsonNode payload,bool requireCapability=true){
                var capabilities=Rules.At(payload,"userCapabilities/capabilitiesStatus/value") as JsonArray;
                if((requireCapability||capabilities!=null)&&capabilities?.Any(c=>Rules.Str(Rules.At(c,"id"))=="access")!=true)throw new AudiException("lock_capability_missing");
                if(drive.Apply(Rules.Parse(payload),payload).DriveState=="on")throw new AudiException("vehicle_running");
            }
            CheckAccess(before,false);
            var access=Rules.At(before,"access/accessStatus/value");
            var previous=Rules.Stamp(Rules.At(access,"carCapturedTimestamp"));
            var target=action=="lock"?"locked":"unlocked";
            var current=Rules.Str(Rules.At(access,"doorLockStatus"));
            if(!WakeEvidence.AccessReady(current,previous,DateTimeOffset.UtcNow)){
                progress?.Invoke("waking");
                var wakeSent=DateTimeOffset.UtcNow;var baseline=previous;
                JsonNode? candidate=null;
                async Task<Observation> ReadWakeAccess(CancellationToken token){
                    candidate=await ReadAccess(token);
                    var value=Rules.At(candidate,"access/accessStatus/value");
                    // Carry the access timestamp only; never present a door state as a climate state.
                    return new Observation("unknown",Rules.Stamp(Rules.At(value,"carCapturedTimestamp")),null,null,null);
                }
                using var wakeLimit=CancellationTokenSource.CreateLinkedTokenSource(ct);wakeLimit.CancelAfter(TimeSpan.FromSeconds(30));
                try{await WakeForControl(()=>wakeSent=DateTimeOffset.UtcNow,o=>{
                    if(candidate!=null)CheckAccess(candidate,false);
                    var value=Rules.At(candidate,"access/accessStatus/value");
                    var matched=WakeEvidence.AccessReady(Rules.Str(Rules.At(value,"doorLockStatus")),o.CapturedAt,DateTimeOffset.UtcNow)&&WakeEvidence.NewStamp(o.CapturedAt,wakeSent,baseline,DateTimeOffset.UtcNow);
                    return new ConfirmationEvidence(matched,"access_wake_check",wakeSent,null,null,baseline,null);
                },wakeLimit.Token,v=>progress?.Invoke(v.Result=="wake_cooldown_rechecking"?v.Result:v.Result=="submitting"?"waking":"wake_confirming"),ReadWakeAccess,o=>{
                    if(candidate==null)return false;
                    CheckAccess(candidate,false);
                    var value=Rules.At(candidate,"access/accessStatus/value");
                    return WakeEvidence.AccessReady(Rules.Str(Rules.At(value,"doorLockStatus")),o.CapturedAt,DateTimeOffset.UtcNow)&&!(o.CapturedAt<baseline);
                });}catch(OperationCanceledException) when(!ct.IsCancellationRequested){throw new AudiException("lock_wake_timeout");}
                progress?.Invoke("wake_rechecking");
                // The successful poll is already a fresh, targeted read. Reuse it, not the old snapshot.
                before=candidate??throw new AudiException("wake_unconfirmed");CheckAccess(before);
                access=Rules.At(before,"access/accessStatus/value");previous=Rules.Stamp(Rules.At(access,"carCapturedTimestamp"));current=Rules.Str(Rules.At(access,"doorLockStatus"));
            }
            CheckAccess(before);
            if(!WakeEvidence.AccessReady(current,previous,DateTimeOffset.UtcNow))throw new AudiException("lock_state_stale");
            // Never turn a stale UI action into the opposite action. A matching report is a read-only no-op.
            if(current==target){result=action=="lock"?"already_locked":"already_unlocked";return result;}
            using var deadline=CancellationTokenSource.CreateLinkedTokenSource(ct);deadline.CancelAfter(TimeSpan.FromSeconds(30));
            progress?.Invoke("authorizing");
            pin=accessPins!.ReadLive(await vault.AccessPinBinding(false,deadline.Token));
            var body=new JsonObject{["spin"]=pin};JsonNode response;
            try{response=await Call("POST","access/"+action,deadline.Token,guard:()=>{deadline.Token.ThrowIfCancellationRequested();progress?.Invoke("submitting");sent=DateTimeOffset.UtcNow;},capture:(status,_)=>http=status,json:body);}finally{body.Clear();pin=null;}
            var id=ClimateCommands.RequestId(response);correlation=id==null?null:ClimateCommands.Correlation(id);cloud=id==null?"no_request_id":"accepted";result="accepted";progress?.Invoke("confirming");
            bool slow=false;
            try{for(int i=0;i<CommandPolling.MaxPolls;i++){
                await Task.Delay(TimeSpan.FromSeconds(CommandPolling.DelaySeconds(i,slow)),deadline.Token);polls++;slow=false;
                int? roundPending=null,vehicleHttp=null,count=null;bool? matched=null;string? lockState=null;DateTimeOffset? stamp=null;string readResult="skipped";bool confirmed=false;var requestEvidence=Array.Empty<AccessRequestDiagnostic>();
                try{
                    if(id!=null&&cloud!="successful"){
                        try{var pending=await Call("GET","pendingrequests",deadline.Token,capture:(status,_)=>{pendingHttp=status;roundPending=status;},pending:true);var detail=ClimateCommands.Inspect(pending,id);cloud=detail.State;safeAudiCode=detail.Code??safeAudiCode;count=detail.Count;matched=detail.Matched;}
                        catch(AudiException e) when(!e.Authorization){cloud="pending_unavailable";slow=e.Retryable;safeAudiCode=e.ApiCode??safeAudiCode;if(roundPending==429||e.HttpStatus==429){readResult="rate_limited";continue;}}
                        if(cloud=="failed")throw new AudiException("audi_command_failed",httpStatus:roundPending,apiCode:safeAudiCode);
                    }
                    if(!CommandPolling.ReadVehicle(cloud,polls))continue;
                    try{var sample=await Call("GET","selectivestatus?jobs=access",deadline.Token,capture:(status,_)=>vehicleHttp=status);var value=Rules.At(sample,"access/accessStatus/value");stamp=Rules.Stamp(Rules.At(value,"carCapturedTimestamp"));
                        lockState=DeepDiagnosticProjection.Enum(Rules.At(value,"doorLockStatus"),"locked","unlocked");readResult="returned";if(id!=null)requestEvidence=DeepDiagnosticProjection.AccessRequests(sample,id);
                        var rejection=requestEvidence.FirstOrDefault(r=>r.Status?.ToLowerInvariant() is "failed" or "failure" or "rejected" or "error" or "cancelled" or "canceled" or "timeout" or "timed_out");
                        if(rejection!=null){cloud="failed";safeAudiCode=rejection.InfoCode??rejection.ErrorCode??safeAudiCode;throw new AudiException("audi_command_failed",apiCode:safeAudiCode);}
                        confirmed=lockState==target&&stamp>sent&&(!previous.HasValue||stamp>previous)&&Rules.Fresh(stamp,DateTimeOffset.UtcNow,180);
                        if(confirmed){result="vehicle_confirmed";return result;}
                    }catch(AudiException e) when(!e.Authorization&&e.Code!="audi_command_failed"){slow|=e.Retryable;readResult=e.Code;}
                }finally{accessTrace.Add(new(polls,DateTimeOffset.UtcNow,roundPending,count,matched,cloud,safeAudiCode,vehicleHttp,lockState,stamp,readResult,confirmed,requestEvidence));Console.WriteLine($"[AudiConnect] access poll={polls} pendingHTTP={roundPending} matched={matched} cloud={cloud} Audi={safeAudiCode??"none"} lock={lockState??"unknown"} captured={stamp:O} confirmed={confirmed}");}
            }}catch(OperationCanceledException) when(!ct.IsCancellationRequested){}
            throw new AudiException("lock_unconfirmed");
        }catch(AudiException e){
            // Never log arbitrary Audi error detail for a credential-bearing request.
            bool uncertain=sent.HasValue&&(e.Code=="lock_unconfirmed"||e.Retryable||e.HttpStatus is (408 or 409)||e.Authorization&&http is >=200 and <300);
            result=uncertain?"unconfirmed":"failed";code=e.Code;safeAudiCode??=e.ApiCode;
            if(uncertain)throw new AudiException("lock_unconfirmed");
            throw new AudiException(e.Code,httpStatus:e.HttpStatus,apiCode:DeepDiagnosticProjection.SafeCode(JsonValue.Create(e.ApiCode)));
        }catch(OperationCanceledException){result=sent.HasValue?"unconfirmed":"cancelled";code=sent.HasValue?"lock_unconfirmed":"lock_timeout";throw new AudiException(code);}
        catch(Exception){result=sent.HasValue?"unconfirmed":"failed";throw new AudiException(sent.HasValue?"lock_unconfirmed":"operation_failed");}
        finally{pin=null;diagnostics?.RecordCommand(new(at,"access_"+action,"CariadSpin",[],http,correlation,result,polls,pendingHttp,safeAudiCode,cloud,CommandSentAt:sent,AccessPollTrace:accessTrace.ToArray(),AccessError:code));Console.WriteLine($"[AudiConnect] access {action} HTTP={http?.ToString()??"none"} result={result} polls={polls} cloud={cloud} error={code??"none"} elapsedSeconds={(DateTimeOffset.UtcNow-at).TotalSeconds:0.0}");}
    }
    // CARIAD write endpoints: audiconnect/audi_connect_ha audi_services.py.
    // Explicit flash or horn+flash only; fixed durations and vehicle-reported parking coordinates. Shared cooldown.
    DateTimeOffset? lastFlashSentAt;
    public async Task<string> EnergyOrFlash(string command,int? target,CancellationToken ct,Action<string>? progress=null){
        if(!controlsConfigured)throw new AudiException("live_controls_disabled");
        using var limit=CancellationTokenSource.CreateLinkedTokenSource(ct);limit.CancelAfter(TimeSpan.FromSeconds(95));var token=limit.Token;
        var before=await Call("GET","selectivestatus?jobs="+WithDriveJob("charging,readiness"),token);
        if(drive.Apply(Rules.Parse(before),before).DriveState=="on")throw new AudiException("vehicle_running");
        const string targetPath="charging/chargingSettings/value/targetSOC_pct",stampPath="charging/chargingSettings/value/carCapturedTimestamp";
        var at=DateTimeOffset.UtcNow;int? http=null;int polls=0;string result="not_sent",cloud="not_checked";string? correlation=null;DateTimeOffset? sent=null;
        bool signal=command is "flash" or "horn";
        string[] keys=signal?["duration_s","mode","userPosition"]:["targetSOC_pct"];
        string uncertain=command=="horn"?"horn_unconfirmed":signal?"flash_unconfirmed":"charge_target_unconfirmed";
        try{
            JsonObject body;string endpoint;string method;
            if(command=="charge_target"){
                if(target is not (>=20 and <=100))throw new AudiException("invalid_charge_target");
                if(Rules.Num(Rules.At(before,targetPath),20,100)==null)throw new AudiException("charge_target_not_reported");
                if(Rules.Num(Rules.At(before,targetPath),20,100)==target&&Rules.Fresh(Rules.Stamp(Rules.At(before,stampPath)),DateTimeOffset.UtcNow,180)){result="already_set";return "charge_target_already_set";}
                endpoint="charging/settings";method="PUT";body=new JsonObject{["targetSOC_pct"]=target.Value};
            }else if(signal){
                if(lastFlashSentAt is {} last&&DateTimeOffset.UtcNow-last<TimeSpan.FromSeconds(30))throw new AudiException("flash_cooldown");
                progress?.Invoke("parking");
                var parking=await Call("GET","parkingposition",token);
                var pos=Rules.At(parking,"data")??parking;
                var lat=Rules.Num(Rules.At(pos,"lat"),-90,90);var lon=Rules.Num(Rules.At(pos,"lon"),-180,180);
                if(lat==null||lon==null||(lat==0&&lon==0))throw new AudiException("parking_position_missing");
                endpoint="honkandflash";method="POST";body=new JsonObject{["duration_s"]=command=="horn"?3:10,["mode"]=command=="horn"?"honkandflash":"flash",["userPosition"]=new JsonObject{["latitude"]=lat.Value,["longitude"]=lon.Value}};
            }else throw new AudiException("unsupported_command");
            token.ThrowIfCancellationRequested();if(signal)progress?.Invoke("submitting");sent=DateTimeOffset.UtcNow;if(signal)lastFlashSentAt=sent;
            var response=await Call(method,endpoint,token,()=>token.ThrowIfCancellationRequested(),capture:(code,_)=>http=code,json:body);
            if(ClimateCommands.ErrorCode(response) is {} code)throw new AudiException("audi_command_failed",apiCode:code);
            var id=ClimateCommands.RequestId(response);correlation=id==null?null:ClimateCommands.Correlation(id);cloud=id==null?"no_request_id":"accepted";
            if(signal)progress?.Invoke("confirming");
            bool slow=false;
            for(int i=0;i<CommandPolling.MaxPolls;i++){
                if(signal&&id==null){result="accepted_unconfirmed";throw new AudiException(uncertain);}
                await Task.Delay(TimeSpan.FromSeconds(CommandPolling.DelaySeconds(i,slow)),token);polls++;slow=false;
                if(id!=null&&cloud!="successful"){
                    try{var pending=await Call("GET","pendingrequests",token,pending:true);cloud=ClimateCommands.Inspect(pending,id).State;}catch(AudiException e) when(!e.Authorization){cloud="pending_unavailable";if(e.HttpStatus==429){slow=true;continue;}if(e.Retryable)throw;}
                    if(cloud=="failed")throw new AudiException("audi_command_failed");
                }
                if(signal&&cloud=="successful"){result="cloud_confirmed";return command=="horn"?"horn_cloud_confirmed":"flash_cloud_confirmed";}
                if(command=="charge_target"){
                    var after=await Call("GET","selectivestatus?jobs=charging",token);
                    var stamp=Rules.Stamp(Rules.At(after,stampPath));var old=Rules.Stamp(Rules.At(before,stampPath));
                    if(Rules.Num(Rules.At(after,targetPath),20,100)==target&&stamp.HasValue&&sent.HasValue&&stamp.Value>=sent.Value&&(!old.HasValue||stamp.Value>old.Value)&&Rules.Fresh(stamp,DateTimeOffset.UtcNow,180)){result="vehicle_confirmed";return "charge_target_confirmed";}
                }
            }
            throw new AudiException(uncertain);
        }catch(AudiException e){
            if(sent.HasValue&&e.Code!="audi_command_failed"&&e.HttpStatus is not (400 or 401 or 403 or 404 or 405 or 422)){result="unconfirmed";throw new AudiException(uncertain);}
            result="failed";throw;
        }catch(Exception){result=sent.HasValue?"unconfirmed":"failed";throw new AudiException(sent.HasValue?uncertain:"operation_failed");}
        finally{diagnostics?.RecordCommand(new(at,command,"Cariad",keys,http,correlation,result,polls,null,null,cloud,CommandSentAt:sent));}
    }
    public async Task<Observation> Read(CancellationToken ct)=>Parse(await Call("GET","selectivestatus?jobs="+WithDriveJob("climatisation,fuelStatus,measurements,charging,readiness"),ct));
    public async Task<Snapshot> ReadFull(CancellationToken ct){
        var jobs=WithDriveJob(Jobs+",parkingBrake");diagnostics?.ClearRead();var requests=new List<DiagnosticRequest>();var sources=new Dictionary<string,JsonNode>();var errors=new List<string>();DateTimeOffset? parkingQueriedAt=null;using var deadline=CancellationTokenSource.CreateLinkedTokenSource(ct);deadline.CancelAfter(TimeSpan.FromSeconds(50));
        foreach(var (name,path,collection) in new[]{("selectivestatus","selectivestatus?jobs="+jobs,"vehicles"),("parkingposition","parkingposition","vehicles"),("trip_short","shortterm/last","trips"),("trip_long","longterm/last","trips")}){
            int? httpStatus=null;var quota=new Dictionary<string,string>();string result="returned";
            if(deadline.IsCancellationRequested){errors.Add(name+":read_deadline");requests.Add(new(name,null,"read_deadline",quota));continue;}
            try{sources[name]=await Call("GET",path,deadline.Token,collection:collection,capture:(code,headers)=>{httpStatus=code;quota=headers;if(name=="parkingposition")parkingQueriedAt=DateTimeOffset.UtcNow;});}
            catch(AudiException e) when(!e.Authorization){result=e.Code;errors.Add(name+":"+e.Code);}
            catch(OperationCanceledException) when(!ct.IsCancellationRequested){result="read_deadline";errors.Add(name+":read_deadline");}
            finally{requests.Add(new(name,httpStatus,result,quota));}
        }
        ct.ThrowIfCancellationRequested();sources.TryGetValue("selectivestatus",out var selective);
        bool HasError(JsonNode? n)=>n is JsonObject obj?obj.Any(p=>((p.Key is "error" or "errors")&&p.Value!=null&&p.Value.ToJsonString() is not ("{}" or "[]" or "false" or "0" or "\"\""))||HasError(p.Value)):n is JsonArray arr&&arr.Any(HasError);
        foreach(var job in jobs.Split(',')){var item=Rules.At(selective,job);if(item==null)errors.Add(job+":not_returned");else if(HasError(item))errors.Add(job+":partial_error");}
        var fields=registry.Project(sources,identity.Get());
        var brake=Rules.At(selective,"parkingBrake/parkingBrakeStatus/value");
        if(Rules.At(brake,"value") is JsonValue brakeValue&&brakeValue.TryGetValue<bool>(out var applied))
            fields.Add(new("parking_brake","/data/selectivestatus/parkingBrake/parkingBrakeStatus/value/value","vehicle","電子駐車煞車",applied?"已啟用":"未啟用",null,Rules.Stamp(Rules.At(brake,"carCapturedTimestamp")),"ok"));
        var parkingRequest=requests.LastOrDefault(r=>r.Source=="parkingposition");
        if(parkingRequest is {Result:"returned",HttpStatus:200 or 204})
            fields.Add(new("parking_http","/diagnostics/parkingposition/httpStatus","vehicle","停車位置 API",parkingRequest.HttpStatus==204?"HTTP 204 · 無停車位置":"HTTP 200 · 已回應",parkingRequest.HttpStatus,parkingQueriedAt,"inferred"));
        fields.AddRange(VehicleInsights.Project(selective,DateTimeOffset.UtcNow));
        if(diagnostics!=null){try{diagnostics.Publish(ApiDiagnostics.Build(sources,requests,jobs.Split(','),errors,fields,registry.DiagnosticPatterns()));}catch{diagnostics.Clear();}}
        if(sources.Count==0)throw new AudiException("status_unavailable");
        return new(DateTimeOffset.UtcNow,Parse(selective),fields,errors.Count==0,errors.ToArray());
    }
    public async Task Command(string command,Action guard,CancellationToken ct){await CommandCore(command,guard,null,ct);}
    public async Task<Observation> CommandObserved(string command,Action guard,Func<Observation,ConfirmationEvidence> confirm,CancellationToken ct,Action<ClimateCommandView>? progress=null)
        =>await CommandCore(command,guard,confirm,ct,progress)??throw new AudiException("vehicle_confirmation_timeout");
    async Task<Observation?> CommandCore(string command,Action guard,Func<Observation,ConfirmationEvidence>? confirm,CancellationToken ct,Action<ClimateCommandView>? progress=null,Func<CancellationToken,Task<Observation>>? reader=null,bool automaticWake=false,Func<Observation,bool>? cloudWakeRead=null,int confirmationSeconds=120){
        if(!controlsConfigured)throw new AudiException("live_controls_disabled");
        var path=command switch{"start" or "restart"=>"climatisation/start","stop"=>"climatisation/stop","refresh"=>"vehiclewakeup",_=>throw new AudiException("unsupported_command")};
        var json=command=="start"&&!string.Equals(config["Audi:Climate:StartBodyMode"],"Empty",StringComparison.OrdinalIgnoreCase)&&DateTimeOffset.UtcNow-settingsReadAt<TimeSpan.FromMinutes(3)?reportedClimate:null;
        var at=DateTimeOffset.UtcNow;int? http=null,pendingHttp=null;int polls=0;string? correlation=null,apiCode=null;string result="not_sent",cloud="not_checked";
        var trace=new List<CommandPoll>();bool slow=false;DateTimeOffset? sentAt=null;
        void Publish(string state)=>progress?.Invoke(new(command,state,cloud,polls,http,apiCode,sentAt,trace.LastOrDefault(),LatestObservedCapturedAt:trace.Select(x=>x.CapturedAt).DefaultIfEmpty().Max()));
        Publish("submitting");
        try{
            var reply=await Call("POST",path,ct,()=>{
                guard();
                if(command=="refresh")lock(wakeSync){
                    var now=DateTimeOffset.UtcNow;
                    if(automaticWake&&lastWakeSentAt is {} last&&now-last<TimeSpan.FromMinutes(3))throw new AudiException("wake_cooldown");
                    lastWakeSentAt=now;
                }
                sentAt=DateTimeOffset.UtcNow;
            },capture:(code,_)=>{http=code;Console.WriteLine($"[AudiConnect] command {command} HTTP {code}");},json:json);
            result="accepted";var id=ClimateCommands.RequestId(reply);
            correlation=id==null?null:ClimateCommands.Correlation(id);
            cloud=id==null?"no_request_id":"accepted";Publish("confirming");
            if(id==null&&confirm==null){result=cloud;return null;}
            // STOP and bodyless START are separately confirmed for manual and camper ReStart.
            using var limit=CancellationTokenSource.CreateLinkedTokenSource(ct);
            bool restart=command=="restart"&&confirm!=null;
            limit.CancelAfter(TimeSpan.FromSeconds(confirm==null?45:restart?ClimateCommands.RestartConfirmationSeconds:confirmationSeconds));
            try{
                for(int i=0;i<CommandPolling.MaxPolls;i++){
                    await Task.Delay(TimeSpan.FromSeconds(CommandPolling.DelaySeconds(i,slow)),limit.Token);polls++;slow=false;
                    int? count=null,codeThis=null,vehicleHttp=null;bool? matched=null;string? pollCode=null,readResult=null;Observation? observed=null;
                    bool checkPending=id!=null&&cloud!="successful";bool throttled=false;
                    if(checkPending){
                        try{
                            var pending=await Call("GET","pendingrequests",limit.Token,capture:(code,_)=>{pendingHttp=code;codeThis=code;},pending:true);
                            var detail=ClimateCommands.Inspect(pending,id!);cloud=detail.State;count=detail.Count;matched=detail.Matched;pollCode=detail.Code;apiCode=pollCode??apiCode;
                        }catch(AudiException e) when(!e.Authorization){cloud="pending_unavailable";throttled=codeThis==429||e.HttpStatus==429;if(throttled||e.Retryable)slow=true;pollCode=e.ApiCode;apiCode=pollCode??apiCode;}
                    }
                    void Record(bool confirmed,ConfirmationEvidence? evidence=null){
                        trace.Add(new(DateTimeOffset.UtcNow,polls,checkPending,codeThis,count,matched,cloud,pollCode,vehicleHttp,observed?.State,observed?.CapturedAt,readResult,confirmed,evidence,observed?.RemainingMinutes));
                        Console.WriteLine($"[AudiConnect] pending poll={polls} HTTP={codeThis?.ToString()??"none"} count={count?.ToString()??"unknown"} matched={matched?.ToString()??"unknown"} status={cloud} Audi={pollCode??"none"} climate={observed?.State??"unknown"} captured={observed?.CapturedAt:O} read={readResult??"not_checked"} confirmed={confirmed} reason={evidence?.Reason??"not_evaluated"} commandSentAt={evidence?.CommandSentAt??sentAt:O} watermark={evidence?.Watermark:O} stateBefore={evidence?.StateBefore??"unknown"} beforeCapturedAt={evidence?.BeforeCapturedAt:O} stateChanged={evidence?.StateChanged?.ToString()??"unknown"}");
                        if(restart)Console.WriteLine($"[AudiConnect] restart START leg remaining={observed?.RemainingMinutes?.ToString("0.##",System.Globalization.CultureInfo.InvariantCulture)??"unknown"} min confirmed={confirmed}");
                        Publish(result=="failed"?"failed":"confirming");
                    }
                    if(cloud=="failed"){result="failed";Record(false);throw new AudiException("audi_command_failed",httpStatus:pendingHttp,apiCode:pollCode);}
                    if(throttled){readResult="rate_limited";Record(false);continue;}
                    if(confirm==null){Record(false);if(cloud is "successful" or "unrecognized" or "pending_unavailable"){result=cloud;return null;}continue;}
                    try{
                        observed=reader!=null?await reader(limit.Token):Parse(await Call("GET","selectivestatus?jobs="+WithDriveJob("climatisation,fuelStatus,measurements,charging,readiness"),limit.Token,capture:(code,_)=>vehicleHttp=code));readResult="returned";
                    }catch(AudiException e) when(!e.Authorization){readResult=e.Code;if(vehicleHttp==429||e.Retryable)slow=true;}
                    bool confirmed=false;ConfirmationEvidence? evidence=null;
                    try{if(observed!=null){evidence=confirm(observed);confirmed=evidence.Confirmed;}}finally{Record(confirmed,evidence);}
                    if(confirmed){result="vehicle_confirmed";return observed;}
                    // Only the explicit manual-climate wake call supplies this predicate.
                    // A matched cloud success plus a readable sample is not physical confirmation.
                    if(cloudWakeRead!=null&&cloud=="successful"&&observed!=null&&cloudWakeRead(observed)){
                        result="cloud_success_read_returned";return observed;
                    }
                    // Cloud success alone is not proof of a fresh car-side state.
                }
            }catch(OperationCanceledException) when(!ct.IsCancellationRequested){/* shared confirmation deadline */}
            ct.ThrowIfCancellationRequested();result=confirm==null?"pending_timeout":"vehicle_unconfirmed";
            if(confirm!=null)throw new AudiException("vehicle_confirmation_timeout");
            return null;
        }catch(AudiException e){if(result is not ("failed" or "vehicle_unconfirmed"))result=e.Code;apiCode=e.ApiCode??apiCode;throw;}
        catch(OperationCanceledException){result="cancelled";throw;}
        finally{
            diagnostics?.RecordCommand(new(at,command,json==null?"empty":"reported_settings",json?.Select(p=>p.Key).ToArray()??[],http,correlation,result,polls,pendingHttp,apiCode,cloud,trace.ToArray(),sentAt));
            Publish(result);
            Console.WriteLine($"[AudiConnect] command {command} result={result} cloud={cloud} correlation={correlation??"none"} polls={polls} Audi={apiCode??"none"}");
        }
    }
}
public sealed class SimulatedBackend(IConfiguration configuration,FieldRegistry registry):IVehicleBackend,ITemperatureBackend,IClimateSettingsBackend
{
    readonly DateTimeOffset demoTripEnd=DateTimeOffset.UtcNow.AddMinutes(-10);readonly object sync=new();string state="off";DateTimeOffset stamp=DateTimeOffset.UtcNow;DateTimeOffset? end;string driveState="off";double battery=80;DateTimeOffset batteryAt=DateTimeOffset.UtcNow;
    bool locked=true;int chargeTarget=80;DateTimeOffset chargeTargetAt=DateTimeOffset.UtcNow;
    public async Task EnergyOrFlash(string command,int? target,CancellationToken ct){
        await Task.Delay(350,ct);lock(sync){ct.ThrowIfCancellationRequested();if(driveState=="on")throw new AudiException("vehicle_running");if(command=="charge_target"&&target is >=20 and <=100){chargeTarget=target.Value;chargeTargetAt=DateTimeOffset.UtcNow;}else if(command is not ("flash" or "horn"))throw new AudiException("invalid_charge_target");}
    }
    public async Task SetLock(string action,CancellationToken ct){
        if(action is not ("lock" or "unlock"))throw new AudiException("unsupported_command");
        await Task.Delay(350,ct);
        lock(sync){ct.ThrowIfCancellationRequested();if(driveState!="off")throw new AudiException(driveState=="on"?"vehicle_running":"drive_unknown");locked=action=="lock";}
    }
    readonly Dictionary<string,JsonNode> simClimateSettings=new(){["climatisationMode"]=JsonValue.Create("comfort")!,["climatizationAtUnlock"]=JsonValue.Create(false)!,["zoneFrontLeftEnabled"]=JsonValue.Create(true)!,["zoneFrontRightEnabled"]=JsonValue.Create(true)!,["zoneRearLeftEnabled"]=JsonValue.Create(true)!,["zoneRearRightEnabled"]=JsonValue.Create(true)!};
    public async Task<FieldValue> SetClimateSettings(double celsius,ClimateSettingsPatch settings,CancellationToken ct,Action<TemperatureCommandView> progress){
        var changes=settings.Changes().ToArray();var field=await SetTemperature(celsius,ct,progress);
        lock(sync){foreach(var pair in changes)simClimateSettings[pair.Key]=pair.Value.DeepClone();}return field;
    }
    double temperature=23;DateTimeOffset temperatureAt=DateTimeOffset.UtcNow;
    public async Task<FieldValue> SetTemperature(double celsius,CancellationToken ct,Action<TemperatureCommandView> progress){
        if(!TemperatureCommands.Valid(celsius))throw new AudiException("invalid_temperature");
        progress(new(celsius,"submitting"));await Task.Delay(350,ct);
        lock(sync){ct.ThrowIfCancellationRequested();if(driveState=="on")throw new AudiException("vehicle_running");temperature=celsius;temperatureAt=DateTimeOffset.UtcNow;var field=new FieldValue("climate_target","/simulation/climate_target","climate","空調設定溫度",temperature.ToString("0.##",CultureInfo.InvariantCulture)+"°C",temperature,temperatureAt,"ok");progress(new(celsius,"vehicle_confirmed",Reported:field));return field;}
    }
    double Cycle=>Math.Clamp(configuration.GetValue<double>("Audi:SimulationCycleMinutes",1),0.5,30);
    void Expire(){if(end is {} e&&DateTimeOffset.UtcNow>=e){state="off";stamp=e;end=null;}}
    Observation Observe(){Expire();return new(state,stamp,battery,batteryAt,end is {} e?Math.Max(0,(e-stamp).TotalMinutes):0,driveState,DateTimeOffset.UtcNow);}
    public Task<Observation> Read(CancellationToken ct){ct.ThrowIfCancellationRequested();lock(sync)return Task.FromResult(Observe());}
    public Task<Snapshot> ReadFull(CancellationToken ct){ct.ThrowIfCancellationRequested();lock(sync){var o=Observe();var fields=new List<FieldValue>();void Add(string id,string group,string label,string display,double? n=null,DateTimeOffset? at=null)=>fields.Add(new(id,"/simulation/"+id,group,label,display,n,at??o.BatteryAt,"ok"));Add("battery","energy","電池電量",$"{battery:0.#} %",battery);Add("range","energy","預估電動續航","357 km",357);Add("charging","energy","充電狀態","充電中");Add("charge_power","energy","充電功率","7 kW",7);Add("target_soc","energy","充電目標",$"{chargeTarget} %",chargeTarget,chargeTargetAt);Add("door_lock","access","車門鎖",locked?"已上鎖":"未上鎖",null,DateTimeOffset.UtcNow);Add("climate","climate","遠端空調",state=="on"?"運作中":"已關閉",null,o.CapturedAt);Add("climate_target","climate","空調設定溫度",temperature.ToString("0.##",CultureInfo.InvariantCulture)+"°C",temperature,temperatureAt);foreach(var pair in simClimateSettings){var display=pair.Key=="climatisationMode"?(Rules.Str(pair.Value)=="economy"?"節能模式":"舒適模式"):((bool)pair.Value?"已啟用":"未啟用");Add(pair.Key=="climatisationMode"?"climate_mode":pair.Key,"climate",pair.Key,display,null,temperatureAt);}Add("mileage","maintenance","累計里程","1234 km",1234);Add("trip_short_distance","trip_short","行車路程","25 km",25,demoTripEnd);Add("trip_short_average_energy","trip_short","平均電耗","5.8 km/kWh",5.8,demoTripEnd);Add("trip_short_total_energy","trip_short","總能耗","4.31 kWh",4.31,demoTripEnd);Add("trip_short_duration","trip_short","行駛時間","30 分鐘",30,demoTripEnd);Add("trip_short_start_odometer","trip_short","起始累計里程","1209 km",1209,demoTripEnd);Add("trip_short_end_odometer","trip_short","結束累計里程","1234 km",1234,demoTripEnd);return Task.FromResult(new Snapshot(DateTimeOffset.UtcNow,o,fields,true,[]));}}
    public async Task Command(string command,Action guard,CancellationToken ct){guard();ct.ThrowIfCancellationRequested();await Task.Delay(100,ct);lock(sync){Expire();stamp=DateTimeOffset.UtcNow;batteryAt=stamp;switch(command){case "restart":if(driveState!="off")throw new AudiException(driveState=="on"?"vehicle_running":"drive_unknown");if(state!="off")throw new AudiException("climate_already_on");state="on";end=stamp.AddMinutes(Cycle);break;case "start":if(driveState!="off")throw new AudiException(driveState=="on"?"vehicle_running":"drive_unknown");state="on";end=stamp.AddMinutes(Cycle);battery=Math.Max(0,battery-0.1);break;case "stop":state="off";end=null;break;case "refresh":break;default:throw new AudiException("unsupported_command");}}}
    public void SetDrive(string value){if(value is not ("on" or "off" or "unknown"))throw new AudiException("invalid_drive_state");lock(sync){driveState=value;if(value=="on"){state="off";end=null;stamp=DateTimeOffset.UtcNow;}}}
    public void SetBattery(double value){if(!double.IsFinite(value)||value<0||value>100)throw new AudiException("invalid_battery_threshold");lock(sync){battery=value;batteryAt=DateTimeOffset.UtcNow;}}
}
