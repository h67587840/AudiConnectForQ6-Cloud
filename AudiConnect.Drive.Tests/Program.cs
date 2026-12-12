using AudiConnect;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.DataProtection;
using System.Text.Json.Nodes;
void Check(bool condition,string label){if(!condition)throw new Exception(label);Console.WriteLine("PASS: "+label);}
var now=DateTimeOffset.UtcNow;
var baseline=new Observation("off",now,80,now,0);
var cfg=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{
    ["Audi:Mode"]="Simulation",["Audi:SimulationCycleMinutes"]="0.5",
    ["Audi:DriveStatus:Path"]="readiness/readinessStatus/value/driveReady",
    ["Audi:DriveStatus:TimestampPath"]="readiness/readinessStatus/value/carCapturedTimestamp",
    ["Audi:DriveStatus:RunningValue"]="true",["Audi:DriveStatus:OffValue"]="false"
}).Build();
var mapping=new DriveStatusMapping(cfg);
JsonNode Payload(bool ready,DateTimeOffset? stamp)=>new JsonObject{["readiness"]=new JsonObject{["readinessStatus"]=new JsonObject{["value"]=new JsonObject{["driveReady"]=JsonValue.Create(ready),["carCapturedTimestamp"]=stamp is {} t?JsonValue.Create(t.ToString("O")):null}}}};
Check(mapping.Configured,"explicit mapping configured");
Check(Rules.DriveIssue(mapping.Apply(baseline,Payload(true,now)),now)=="vehicle_running","drive ready blocks start");
Check(Rules.DriveIssue(mapping.Apply(baseline,Payload(false,now)),now)==null,"fresh off allows start");
Check(Rules.DriveIssue(mapping.Apply(baseline,Payload(false,now.AddSeconds(-181))),now)=="drive_stale","stale off blocked");
Check(Rules.DriveIssue(mapping.Apply(baseline,Payload(false,now.AddSeconds(1))),now)=="drive_stale","future off blocked");
Check(Rules.DriveIssue(mapping.Apply(baseline,Payload(false,null)),now)=="drive_unknown","missing timestamp blocked");
var partial=Payload(false,now);partial["readiness"]!["error"]=new JsonObject{["code"]=4112};Check(Rules.DriveIssue(mapping.Apply(baseline,partial),now)=="drive_unknown","partial readiness error blocked");
var connection=JsonNode.Parse("""{"readiness":{"readinessStatus":{"value":{"connectionState":{"isActive":false,"isOnline":true}}}}}""")!;
Check(Rules.DriveIssue(mapping.Apply(baseline,connection),now)=="drive_unknown","connection activity not treated as ignition");
Check(!new DriveStatusMapping(new ConfigurationBuilder().Build()).Configured,"no default guessed mapping");
// V7.4.0 adoption gate (offline): an ON sample is not a proof of ignition OFF.
var existingClimate=baseline with{State="on",RemainingMinutes=25};
Check(Rules.CamperDriveIssue(existingClimate,now,true)==null,"fresh confirmed ON can be adopted with unknown drive and explicit parking confirmation");
Check(Rules.CamperDriveIssue(existingClimate,now,false)=="drive_unknown","adoption requires explicit confirmation when drive is unknown");
Check(Rules.CamperDriveIssue(baseline,now,true)=="drive_unknown","unknown drive cannot start from OFF");
Check(Rules.CamperDriveIssue(existingClimate with{CapturedAt=now.AddSeconds(-181)},now,true)=="drive_unknown","stale ON cannot be adopted");
Check(Rules.CamperDriveIssue(existingClimate with{RemainingMinutes=0},now,true)=="drive_unknown","expired ON cannot be adopted");
Check(Rules.CamperDriveIssue(existingClimate with{RemainingMinutes=null},now,true)=="drive_unknown","unknown remaining time cannot be adopted");
Check(Rules.CamperDriveIssue(existingClimate with{DriveState="on",DriveAt=now},now,true)=="vehicle_running","positive driving evidence always blocks adoption");

// V6.3 manual policy: read-only telemetry is informational, Audi decides unknown live drive state.
Check(Rules.ManualStartIssue(baseline with{Battery=null,BatteryAt=null},now)==null,"manual live start without verified drive or SOC");
Check(Rules.ManualStartIssue(baseline with{DriveState="off",DriveAt=now.AddSeconds(-181)},now)==null,"manual live stale drive delegated to Audi");
Check(Rules.ManualStartIssue(baseline with{DriveState="on",DriveAt=now},now)=="vehicle_running","fresh running still blocks manual start");
Check(Rules.ManualStartIssue(baseline with{State="on"},now)=="climate_already_on","no duplicate start when climate already on");
Check(Rules.ManualStartIssue(baseline with{State="unknown"},now)=="climate_unknown","unknown climate requires refresh");
Check(Rules.ManualStartIssue(baseline,now,true)=="drive_unknown","simulation retains strict drive validation");
Check(new AudiException("request_rejected",httpStatus:403,apiCode:"4112").DisplayCode=="request_rejected|HTTP 403|Audi 4112","safe command error detail");

var evidence=DriveStatusMapping.Evidence(connection);Check(evidence.Count==2&&evidence["readiness/readinessStatus/value/connectionState/isActive"].GetValue<bool>()==false,"diagnostic evidence exposes only fixed candidate values");
var registry=new FieldRegistry(Path.Combine(AppContext.BaseDirectory,"vehicle-fields.json"));
var sim=new SimulatedBackend(cfg,registry);
var path=Path.Combine(Path.GetTempPath(),"audi-drive-test-"+Guid.NewGuid().ToString("N"));
try{
    using var data=new PrivateData(path);using var ledger=new Ledger(data);var dp=DataProtectionProvider.Create(new DirectoryInfo(Path.Combine(path,"keys")));
    using var protocol=new AudiProtocol(new NoNetwork());var vault=new TokenVault(protocol,dp,data);var identity=new VehicleIdentity(data,dp);var coord=new VehicleCoordinator(sim,ledger,identity,vault,cfg);
    async Task<Operation> Run(string command,CommandRequest? req=null){var op=coord.Submit(command,req??new(Guid.NewGuid().ToString("N")));for(int i=0;i<250;i++){var current=ledger.Find(op.Id);if(current is {} c&&c.State!="running")return c;await Task.Delay(100);}throw new Exception("test timed out");}
    sim.SetDrive("on");Check((await Run("start")).Error=="vehicle_running"&&!ledger.Recovery,"direct backend start while running rejected without recovery");
    Check((await Run("camper")).Error=="vehicle_running"&&!ledger.Recovery,"camper while running rejected before any dispatch");
    sim.SetDrive("unknown");Check((await Run("start")).Error=="drive_unknown"&&!ledger.Recovery,"unknown state blocks direct start");
    Check((await Run("start",new(Guid.NewGuid().ToString("N"),ConfirmedParked:true))).Error=="drive_unknown"&&!ledger.Recovery,"manual confirmation cannot override simulation unknown state");
    sim.SetDrive("on");Check((await Run("start",new(Guid.NewGuid().ToString("N"),ConfirmedParked:true))).Error=="vehicle_running"&&!ledger.Recovery,"manual confirmation cannot override running state");
    sim.SetDrive("off");Check((await Run("start")).State=="succeeded"&&(await sim.Read(default)).State=="on","parked start confirmed");
    // V7.4.7: simulated manual restart runs OFF -> ON, and can repeat after completion.
    for(int i=0;i<2;i++){
        var r=await Run("restart",new(Guid.NewGuid().ToString("N"),ConfirmedParked:true));
        Check(r.State=="succeeded"&&(await sim.Read(default)).State=="on"&&!ledger.Recovery,"manual restart cycle confirmed and recovery released");
    }
    Check((await Run("stop")).State=="succeeded","stop confirmed");
    var camp=coord.Submit("camper",new(Guid.NewGuid().ToString("N"),3,20));for(int i=0;i<100&&(await sim.Read(default)).State!="on";i++)await Task.Delay(100);
    Check((await sim.Read(default)).State=="on","camper begins when parked");await Task.Delay(1500);sim.SetDrive("on");
    for(int i=0;i<150&&ledger.Find(camp.Id)?.State=="running";i++)await Task.Delay(100);
    Check(ledger.Find(camp.Id)?.Error=="vehicle_running"&&(await sim.Read(default)).State=="off","camper ends on vehicle running without restart");
    sim.SetDrive("off");Check((await Run("start")).State=="succeeded","prepare active climate for adoption");
    var originalClimate=await sim.Read(default);sim.SetDrive("unknown");
    var adoption=coord.Submit("camper",new(Guid.NewGuid().ToString("N"),2,20,ConfirmedParked:true));
    for(int i=0;i<100&&!ledger.CamperHistory().Any(x=>x.Adopted&&x.State=="running");i++)await Task.Delay(50);
    Check(ledger.CamperHistory().Any(x=>x.Adopted&&x.State=="running"),"camper adopts confirmed ON despite unknown drive");
    var adoptedClimate=await sim.Read(default);Check(adoptedClimate.CapturedAt==originalClimate.CapturedAt&&adoptedClimate.Battery==originalClimate.Battery,"adoption sends no duplicate START");
    Check((await Run("camper_stop")).State=="succeeded"&&(await sim.Read(default)).State=="off","adopted climate can be stopped");
    await coord.StopAsync(default);
}finally{Directory.Delete(path,true);}
Console.WriteLine("All drive-state offline tests passed.");

// V6.4: synthetic API payloads only, never send a live command.
var climatePayload=JsonNode.Parse("""{"climatisation":{"climatisationSettings":{"value":{"targetTemperature_C":22.5,"climatisationMode":"economy","windowHeatingEnabled":false,"zoneFrontLeftEnabled":true,"carCapturedTimestamp":"2026-12-03T00:00:00Z","heaterSource":"electric"}}}}""");
var startBody=ClimateCommands.Settings(climatePayload)!;
Check(Rules.Num(startBody["targetTemperature"])==22.5 && Rules.Str(startBody["targetTemperatureUnit"])=="celsius", "V64 reported temperature mapped");
Check(startBody["windowHeatingEnabled"]!.GetValue<bool>()==false && !startBody.ContainsKey("heaterSource") && !startBody.ContainsKey("carCapturedTimestamp"),"V64 false preserved and metadata excluded");
Check(ClimateCommands.Settings(climatePayload,24)!["targetTemperature"]!.GetValue<double>()==24,"V64 optional temperature override");
Check(ClimateCommands.Settings(JsonNode.Parse("{}"))==null,"V64 no settings means no body");
Check(ClimateCommands.Settings(JsonNode.Parse("""{"climatisation":{"climatisationSettings":{"value":{"carCapturedTimestamp":"2026-12-03T00:00:00Z"}}}}"""),24)==null,"V64 no invented temperature");
var requestId=ClimateCommands.RequestId(JsonNode.Parse("""{"data":{"requestID":"test-request-1"}}"""))!;
Check(requestId=="test-request-1"&&ClimateCommands.Correlation(requestId)!=requestId,"V64 request ID private correlation");
Check(ClimateCommands.Pending(JsonNode.Parse("""{"data":[{"id":"other","status":"successful"},{"id":"test-request-1","status":"in_progress"}]}"""),requestId).State=="in_progress","V64 match only own request");
Check(ClimateCommands.Pending(JsonNode.Parse("""{"data":[{"id":"test-request-1","status":"failed","errorCode":"E:CV.PA.31"}]}"""),requestId)==("failed","E:CV.PA.31"),"V64 async rejection");
Check(ClimateCommands.Pending(JsonNode.Parse("""{"data":[{"id":"test-request-1","status":"successful"}]}"""),requestId).State=="successful","V64 async success");
Check(ClimateCommands.Pending(JsonNode.Parse("""{"data":[]}"""),requestId).State=="not_listed","V64 missing is not success");
Check(ClimateCommands.ErrorCode(JsonNode.Parse("""{"errorCode":"private@example.com"}"""))==null,"V64 arbitrary error text redacted");

// V6.5: per-poll summaries are bounded and do not expose request identifiers or arbitrary states.
var absent=ClimateCommands.Inspect(JsonNode.Parse("""{"data":[{"id":"different-id","status":"successful"}]}"""),requestId);
Check(absent==new PendingDetail("not_listed",null,1,false),"V65 unrelated success cannot confirm request");
var present=ClimateCommands.Inspect(JsonNode.Parse("""{"data":[{"id":"test-request-1","status":"in_progress"}]}"""),requestId);
Check(present==new PendingDetail("in_progress",null,1,true),"V65 pending match and count");
Check(ClimateCommands.Inspect(JsonNode.Parse("""{"data":[{"id":"test-request-1","status":"private@example.com"}]}"""),requestId).State=="unrecognized","V65 arbitrary state not exposed");
Check(ClimateCommands.Inspect(JsonNode.Parse("{}"),requestId)==new PendingDetail("unrecognized",null,null,null),"V65 unrecognized shape distinguished from empty list");
Check(ClimateCommands.Inspect(JsonNode.Parse("""{"data":[]}"""),requestId)==new PendingDetail("not_listed",null,0,false),"V65 empty list is not confirmation");

// V6.6: exactly the repeated OFF sample from the reported log, with synthetic send/check times.
var sampleStamp=DateTimeOffset.Parse("2026-12-03T03:01:31Z");
var sendStamp=sampleStamp.AddSeconds(10);var checkStamp=sendStamp.AddSeconds(20);
var oldOff=new Observation("off",sampleStamp,null,null,null);
var oldOn=oldOff with{State="on"};
var oldEvidence=ClimateCommands.Confirm(oldOff,"off",sendStamp,null,oldOn,checkStamp);
Check(!oldEvidence.Confirmed&&oldEvidence.Reason=="timestamp_not_after_command"&&oldEvidence.StateChanged==true,"V66 changed value with old timestamp is not confirmed");
Check(ClimateCommands.Confirm(oldOff,"off",sendStamp,null,oldOff,checkStamp).StateChanged==false,"V66 repeated OFF does not mean a new transition");
var newOff=oldOff with{CapturedAt=sendStamp.AddSeconds(1)};
Check(ClimateCommands.Confirm(newOff,"off",sendStamp,null,oldOn,checkStamp).Confirmed,"V66 new target sample confirms");
Check(ClimateCommands.Confirm(newOff,"off",sendStamp,newOff.CapturedAt,oldOn,checkStamp).Reason=="timestamp_not_newer_than_watermark","V66 watermark equality not confirmation");
Check(ClimateCommands.Confirm(oldOff,"off",sendStamp,null,oldOn,checkStamp.AddMinutes(5)).Reason=="timestamp_stale","V66 stale sample classified");
Check(ClimateCommands.Confirm(oldOff with{CapturedAt=null},"off",sendStamp,null,null,checkStamp).Reason=="timestamp_missing","V66 missing timestamp classified");
Check(ClimateCommands.Confirm(oldOff with{CapturedAt=checkStamp.AddSeconds(1)},"off",sendStamp,null,null,checkStamp).Reason=="timestamp_future","V66 future timestamp rejected");
Check(ClimateCommands.Confirm(newOff,"on",sendStamp,null,oldOn,checkStamp).Reason=="target_not_reached","V66 wrong target not confirmation");
Check(ClimateCommands.Confirm(newOff with{State="on"},"on",sendStamp,null,oldOff,checkStamp,true).Reason=="remaining_time_unknown","V66 camper requires remaining minutes");

Check(!ClimateCommands.CanReconcileStop(oldOff,sendStamp,null,oldOff.CapturedAt,checkStamp),"V66 later read cached OFF does not release recovery");
Check(ClimateCommands.CanReconcileStop(newOff,sendStamp,newOff.CapturedAt,oldOff.CapturedAt,checkStamp),"V66 newer OFF can reconcile recovery after refresh consumed watermark");
Check(!ClimateCommands.CanReconcileStop(newOff,sendStamp,newOff.CapturedAt,newOff.CapturedAt,checkStamp),"V66 repeated last poll cannot reconcile");
Check(!ClimateCommands.CanReconcileStop(newOff with{State="on"},sendStamp,null,oldOff.CapturedAt,checkStamp),"V66 later ON cannot reconcile STOP");

// V7.4.8: scope the OFF exception to a verified renewal transition.
var renewalBefore=existingClimate with{CapturedAt=now.AddSeconds(-20)};
Check(Rules.CamperRestartOffIssue(renewalBefore,baseline,now,true)==null,"adopted session may bridge its own confirmed OFF");
Check(Rules.CamperRestartOffIssue(renewalBefore,baseline,now,false)=="drive_unknown","independent OFF with unknown drive remains blocked");
Check(Rules.CamperRestartOffIssue(renewalBefore,baseline with{CapturedAt=renewalBefore.CapturedAt},now,true)=="climate_preflight_stale","cached OFF blocked");
Check(Rules.CamperRestartOffIssue(renewalBefore,baseline with{DriveState="on",DriveAt=now},now,true)=="vehicle_running","positive drive blocks renewal");
// Exercise the real coordinator without network using a scripted observed backend.
foreach(var scenario in new[]{"success","stop_timeout","low_battery","drive_on"}){
    var testPath=Path.Combine(Path.GetTempPath(),"audi-renew-"+Guid.NewGuid().ToString("N"));
    try{
        using var data=new PrivateData(testPath);using var ledger=new Ledger(data);var dp=DataProtectionProvider.Create(new DirectoryInfo(Path.Combine(testPath,"keys")));
        using var protocol=new AudiProtocol(new NoNetwork());var vault=new TokenVault(protocol,dp,data);var identity=new VehicleIdentity(data,dp);
        var testCfg=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{["Audi:Mode"]="Live",["Audi:EnableLiveControls"]="true"}).Build();
        var scripted=new RenewalBackend(scenario);var coord=new VehicleCoordinator(scripted,ledger,identity,vault,testCfg);
        var op=coord.Submit("camper",new(Guid.NewGuid().ToString("N"),2,30,ConfirmedParked:true));
        for(int i=0;i<150&&ledger.Find(op.Id)?.State=="running"&&!scripted.StartConfirmed;i++)await Task.Delay(40);
        if(scenario=="success"){
            Check(scripted.StartConfirmed&&scripted.Commands.ToArray().SequenceEqual(new[]{"refresh","stop","restart"})&&ledger.Recovery,"camper confirmed STOP then bodyless START, retained recovery ownership");
            var stop=coord.Submit("camper_stop",new(Guid.NewGuid().ToString("N")));
            for(int i=0;i<150&&ledger.Find(stop.Id)?.State=="running";i++)await Task.Delay(40);
            Check(ledger.Find(stop.Id)?.State=="succeeded"&&!ledger.Recovery,"camper cancellation confirmed final OFF");
        }else{
            for(int i=0;i<150&&ledger.Find(op.Id)?.State=="running";i++)await Task.Delay(40);
            Check(ledger.Find(op.Id)?.State!="running"&&!scripted.Commands.Contains("restart"),"camper blocks START on "+scenario);
        }
        await coord.StopAsync(default);
    }finally{Directory.Delete(testPath,true);}
}

// V7.5.3: explicit first START shares the manual start and wake path.
foreach(var scenario in new[]{"initial_off","initial_low_battery","initial_driving","initial_legacy","initial_adopt","initial_stale_off","initial_unknown","initial_stale_battery","initial_wake_stale_battery","initial_wake_failed","initial_wake_on","initial_rejected"}){
    var testPath=Path.Combine(Path.GetTempPath(),"audi-camp-modal-"+Guid.NewGuid().ToString("N"));
    try{
        using var data=new PrivateData(testPath);using var ledger=new Ledger(data);var dp=DataProtectionProvider.Create(new DirectoryInfo(Path.Combine(testPath,"keys")));
        using var protocol=new AudiProtocol(new NoNetwork());var vault=new TokenVault(protocol,dp,data);var identity=new VehicleIdentity(data,dp);
        var testCfg=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{["Audi:Mode"]="Live",["Audi:EnableLiveControls"]="true"}).Build();
        var scripted=new RenewalBackend(scenario);var coord=new VehicleCoordinator(scripted,ledger,identity,vault,testCfg);
        var op=coord.Submit("camper",new(Guid.NewGuid().ToString("N"),2,30,ConfirmedParked:true,StartClimateIfOff:scenario!="initial_legacy"));
        if(scenario is "initial_off" or "initial_adopt" or "initial_stale_off" or "initial_unknown" or "initial_stale_battery" or "initial_wake_on"){
            for(int i=0;i<150&&!ledger.CamperHistory().Any(x=>x.State=="running");i++)await Task.Delay(40);
            Check(ledger.CamperHistory().Any(x=>x.State=="running"),"modal session confirmed running: "+scenario);
            var expected=scenario switch{"initial_off"=>new[]{"start"},"initial_stale_off" or "initial_unknown" or "initial_stale_battery"=>new[]{"refresh","start"},"initial_wake_on"=>new[]{"refresh"},_=>Array.Empty<string>()};
            Check(scripted.Commands.ToArray().SequenceEqual(expected),"modal uses configured START once, adopts ON without START: "+scenario);
            var stop=coord.Submit("stop",new(Guid.NewGuid().ToString("N")));
            for(int i=0;i<150&&ledger.Find(stop.Id)?.State=="running";i++)await Task.Delay(40);
            Check(ledger.Find(stop.Id)?.State=="succeeded"&&!ledger.Recovery&&(await scripted.Read(default)).State=="off","normal STOP ends camping and confirms physical OFF");
        }else{
            for(int i=0;i<150&&ledger.Find(op.Id)?.State=="running";i++)await Task.Delay(40);
            var expected=scenario switch{"initial_wake_stale_battery" or "initial_wake_failed"=>new[]{"refresh"},"initial_rejected"=>new[]{"start"},_=>Array.Empty<string>()};
            Check(ledger.Find(op.Id)?.State=="failed"&&scripted.Commands.ToArray().SequenceEqual(expected)&&!ledger.Recovery,"unsafe or rejected initial START is blocked without replay: "+scenario);
        }
        await coord.StopAsync(default);
    }finally{Directory.Delete(testPath,true);}
}

// V7.5.2: manual read and restart are suboperations on the existing camper worker.
{
    var testPath=Path.Combine(Path.GetTempPath(),"audi-camp-manual-"+Guid.NewGuid().ToString("N"));
    try{
        using var data=new PrivateData(testPath);using var ledger=new Ledger(data);var dp=DataProtectionProvider.Create(new DirectoryInfo(Path.Combine(testPath,"keys")));
        using var protocol=new AudiProtocol(new NoNetwork());var vault=new TokenVault(protocol,dp,data);var identity=new VehicleIdentity(data,dp);
        var testCfg=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{["Audi:Mode"]="Live",["Audi:EnableLiveControls"]="true"}).Build();
        var scripted=new RenewalBackend("initial_adopt");var coord=new VehicleCoordinator(scripted,ledger,identity,vault,testCfg);
        var jsonOptions=new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web);
        System.Text.Json.JsonElement State()=>System.Text.Json.JsonSerializer.SerializeToElement(coord.Status(),jsonOptions);
        bool Available()=>State().GetProperty("camperActionsAvailable").GetBoolean();
        async Task AwaitAvailable(){for(int i=0;i<150&&!Available();i++)await Task.Delay(40);Check(Available(),"camper manual action available");}
        async Task Complete(Operation op){for(int i=0;i<150&&ledger.Find(op.Id)?.State=="running";i++)await Task.Delay(40);Check(ledger.Find(op.Id)?.State=="succeeded",op.Command+" completed");}
        var camp=coord.Submit("camper",new(Guid.NewGuid().ToString("N"),120,30,ConfirmedParked:true));
        await AwaitAvailable();var initial=State().GetProperty("camper");var session=initial.GetProperty("sessionId").GetString();var totalRemaining=initial.GetProperty("remainingSeconds").GetDouble();
        var read=coord.Submit("read",new(Guid.NewGuid().ToString("N")));await Complete(read);await AwaitAvailable();
        Check(scripted.Commands.IsEmpty&&ledger.Recovery,"manual read does not send climate command or clear camper ownership");
        for(int i=0;i<2;i++){
            var restart=coord.Submit("restart",new(Guid.NewGuid().ToString("N"),ConfirmedParked:true));
            var duplicate=coord.Submit("read",new(Guid.NewGuid().ToString("N")));
            Check(duplicate.State=="failed"&&duplicate.Error=="vehicle_busy","no concurrent manual action");
            await Complete(restart);await AwaitAvailable();
        }
        var state=State().GetProperty("camper");
        Check(state.GetProperty("active").GetBoolean()&&state.GetProperty("sessionId").GetString()==session&&state.GetProperty("remainingSeconds").GetDouble()<totalRemaining&&state.GetProperty("cycles").GetInt32()==3,"manual restarts reset only round, not camper session or total time");
        Check(scripted.Commands.ToArray().SequenceEqual(new[]{"stop","restart","stop","restart"})&&ledger.Recovery,"two serialized STOP/OFF/START/ON sequences");
        var stop=coord.Submit("stop",new(Guid.NewGuid().ToString("N")));await Complete(stop);Check(!ledger.Recovery&&!State().GetProperty("camper").GetProperty("active").GetBoolean(),"stop still ends camper");
        await coord.StopAsync(default);
    }finally{Directory.Delete(testPath,true);}
}

sealed class NoNetwork:HttpMessageHandler{protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,CancellationToken ct)=>throw new Exception("Unexpected live request");}

sealed class RenewalBackend(string scenario):IVehicleBackend,IObservedCommandBackend,IClimateWakeBackend{
    Observation sample=new(scenario=="initial_unknown"?"unknown":scenario.StartsWith("initial_")&&scenario!="initial_adopt"?"off":"on",DateTimeOffset.UtcNow.AddSeconds(scenario is ("initial_stale_off" or "initial_wake_stale_battery" or "initial_wake_failed" or "initial_wake_on")?-600:-1),scenario=="initial_low_battery"?20:80,DateTimeOffset.UtcNow.AddSeconds(scenario is ("initial_stale_battery" or "initial_wake_stale_battery")?-600:-1),scenario=="initial_adopt"?30:scenario.StartsWith("initial_")?0:4,DriveState:scenario=="initial_driving"?"on":"unknown",DriveAt:scenario=="initial_driving"?DateTimeOffset.UtcNow.AddSeconds(-1):null);
    public System.Collections.Concurrent.ConcurrentQueue<string> Commands{get;}=new();
    public volatile bool StartConfirmed;
    public Task<Observation> Read(CancellationToken ct){ct.ThrowIfCancellationRequested();return Task.FromResult(sample);}
    public Task<Snapshot> ReadFull(CancellationToken ct)=>Task.FromResult(new Snapshot(DateTimeOffset.UtcNow,sample,new(),true,[]));
    public Task Command(string command,Action guard,CancellationToken ct)=>throw new Exception("Must confirm observed transition");
    public Task<(Observation Sample,bool CloudOnly)> WakeForClimate(DateTimeOffset? baseline,DateTimeOffset? watermark,CancellationToken ct,Action<ClimateCommandView>? progress=null){
        ct.ThrowIfCancellationRequested();Commands.Enqueue("refresh");
        if(scenario=="initial_wake_failed")throw new AudiException("climate_wake_unconfirmed");
        bool cloudOnly=scenario is ("initial_stale_off" or "initial_wake_stale_battery");
        if(!cloudOnly)sample=sample with{State=scenario=="initial_wake_on"?"on":"off",CapturedAt=DateTimeOffset.UtcNow,RemainingMinutes=scenario=="initial_wake_on"?30:0};
        return Task.FromResult((sample,cloudOnly));
    }
    public async Task<Observation> CommandObserved(string command,Action guard,Func<Observation,ConfirmationEvidence> confirm,CancellationToken ct,Action<ClimateCommandView>? progress=null){
        guard();Commands.Enqueue(command);await Task.Delay(20,ct);var stamp=DateTimeOffset.UtcNow;
        if(command=="start"&&scenario=="initial_rejected")throw new AudiException("request_rejected",httpStatus:403);
        if(command=="stop"&&scenario=="stop_timeout")throw new AudiException("vehicle_confirmation_timeout");
        sample=command switch{
            "refresh"=>sample with{CapturedAt=stamp,BatteryAt=stamp},
            "stop"=>sample with{State="off",RemainingMinutes=0,CapturedAt=stamp,BatteryAt=stamp,Battery=scenario=="low_battery"?20:80,DriveState=scenario=="drive_on"?"on":"unknown",DriveAt=scenario=="drive_on"?stamp:null},
            "restart" or "start"=>sample with{State="on",RemainingMinutes=30,CapturedAt=stamp,BatteryAt=stamp},
            _=>throw new Exception("unexpected command "+command)
        };
        if(!confirm(sample).Confirmed)throw new AudiException("vehicle_confirmation_timeout");
        if(command is "restart" or "start")StartConfirmed=true;
        return sample;
    }
}
