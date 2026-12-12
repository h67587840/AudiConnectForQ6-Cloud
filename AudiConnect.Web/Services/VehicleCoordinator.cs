using System.Diagnostics;
using Microsoft.Extensions.Hosting;
namespace AudiConnect;
public sealed record CamperView(string? SessionId,string Phase,bool Active,double TotalMinutes,double? MinBatteryPercent,int Cycles,double RemainingSeconds,DateTimeOffset? NextCheckAt,string? Reason,string? CleanupError,bool StopConfirmed,double? RoundRemainingSeconds);
public sealed record LockCommandView(string Action,string Result,string? Error=null,DateTimeOffset? At=null,string? RefreshState=null,string? RefreshError=null);
public sealed record FlashView(string OperationId,string Stage="preflight",string? RefreshState=null);
public sealed record RestartView(string OperationId,double? BeforeMinutes=null,DateTimeOffset? BeforeAt=null,double? AfterMinutes=null,DateTimeOffset? AfterAt=null,string Stage="preflight",DateTimeOffset? StopAt=null,bool? TimerExtended=null);
public sealed class VehicleCoordinator(IVehicleBackend backend,Ledger ledger,VehicleIdentity identity,TokenVault vault,IConfiguration config):IHostedService
{
    readonly object sync=new(); CamperRecord? campRecord; Task? worker; Operation? camperAction; CancellationTokenSource? cancellation; string? pendingStopId,reason,cleanupError,phase="idle",sessionId; bool active,stopConfirmed; int cycles; double totalMinutes;double? threshold;long started,roundStarted;double roundSeconds;DateTimeOffset? nextCheck;Observation? latest;DateTimeOffset? watermark=ledger.Watermark; string? operationId; bool accountBusy; bool closing; bool climateOwned; bool campAdoptUnknown; bool campInitialManual; ClimateCommandView? manualClimate;TemperatureCommandView? temperatureCommand;FieldValue? confirmedTemperature;LockCommandView? lockCommand; RestartView? restartView; FlashView? flashView;
    readonly bool simulationConfigured=config["Audi:Mode"]=="Simulation";
    bool Simulation=>simulationConfigured;
    readonly bool controlsConfigured=config.GetValue<bool>("Audi:EnableLiveControls");
    bool Controls=>Simulation||controlsConfigured;
    double Elapsed=>started==0?0:Stopwatch.GetElapsedTime(started).TotalSeconds;
    double Remaining=>Math.Max(0,totalMinutes*60-Elapsed);
    // A camper owns the single vehicle worker. Manual actions are serialized on that worker.
    bool CamperActionsAvailable=>active&&cycles>0&&phase is ("running" or "waiting_expiry")&&camperAction==null&&pendingStopId==null&&!closing&&Remaining>0&&nextCheck is {} due&&due>DateTimeOffset.UtcNow;
    public object Status(){lock(sync)return new{mode=Simulation?"simulation":"live",controlsEnabled=Controls,driveMappingConfigured=Simulation||new DriveStatusMapping(config).Configured,vehicleConfigured=Simulation||identity.Configured,busy=worker is {IsCompleted:false}||accountBusy,camperActionsAvailable=CamperActionsAvailable,operationId,observation=latest,climateCommand=manualClimate,temperatureCommand,confirmedTemperature,lockControlMode=Simulation?"simulation":backend is LiveBackend {AccessEnabled:true}?"cariad":"unverified",lockCommand,restartView,flashView,camper=new CamperView(sessionId,phase??"idle",active,totalMinutes,threshold,cycles,Remaining,nextCheck,reason,cleanupError,stopConfirmed,active&&roundStarted!=0&&phase is ("running" or "waiting_expiry")?Math.Max(0,roundSeconds-Stopwatch.GetElapsedTime(roundStarted).TotalSeconds):null),recoveryRequired=ledger.Recovery};}
    public async Task<T> Account<T>(Func<Task<T>> action){lock(sync){if(closing||accountBusy||worker is {IsCompleted:false})throw new AudiException("vehicle_busy");accountBusy=true;}try{return await action();}finally{lock(sync)accountBusy=false;}}
    public async Task UpdateSimulatedDrive(CancellationToken ct){if(!Simulation)throw new AudiException("simulation_mode");await Read(ct);}
    void ResetVehicleState(){lock(sync){latest=null;watermark=null;manualClimate=null;temperatureCommand=null;confirmedTemperature=null;lockCommand=null;restartView=null;flashView=null;phase="idle";sessionId=null;reason=null;cleanupError=null;stopConfirmed=false;roundStarted=0;roundSeconds=0;cycles=0;totalMinutes=0;started=0;}}
    public async Task Reset(){await Account(async()=>{await vault.Clear();identity.Clear();ledger.Reset();ResetVehicleState();return true;});}
    // Changing VIN is a destructive, explicit account operation; the existing single-vehicle ledger cannot mix vehicles.
    public async Task<bool> ChangeVehicle(string? newVin,Action clearSession){
        var vin=newVin?.Trim().ToUpperInvariant();
        if(!Rules.ValidVin(vin))throw new AudiException("invalid_vehicle_id");
        return await Account(async()=>{
            if(Simulation)throw new AudiException("simulation_mode");
            if(identity.Get()==vin)return false;
            if(active||ledger.Recovery)throw new AudiException("confirm_stop_before_retry");
            await vault.Clear();clearSession();ledger.Reset();ResetVehicleState();
            // Replace the encrypted VIN only after the old vehicle's ledger has been cleared.
            identity.ReplaceAfterReset(vin!);return true;
        });
    }
    public Operation? TryScheduledRead(TimeSpan interval){lock(sync){
        if(closing||accountBusy||worker is {IsCompleted:false}||active||ledger.Recovery||(!Simulation&&!identity.Configured))return null;
        var last=ledger.History().FirstOrDefault();if(last!=null&&DateTimeOffset.UtcNow-last.SavedAt<interval)return null;
        return Submit("read",new CommandRequest(Guid.NewGuid().ToString("N")));
    }}
    public Operation Submit(string command,CommandRequest req){
        if(!Rules.ValidId(req.RequestId))throw new AudiException("invalid_request_id");
        if(command is not ("read" or "refresh" or "start" or "restart" or "stop" or "temperature" or "lock" or "unlock" or "camper" or "camper_update" or "camper_stop" or "charge_target" or "flash" or "horn"))throw new AudiException("unsupported_command");
        if(req.StartClimateIfOff&&(command!="camper"||!req.ConfirmedParked))throw new AudiException("park_confirmation_required");
        if(command=="charge_target" && req.TargetSoc is not (>=20 and <=100))throw new AudiException("invalid_charge_target");
        if(command!="charge_target" && req.TargetSoc.HasValue)throw new AudiException("invalid_charge_target");
        if((command is "charge_target" or "flash" or "horn" or "restart") && !req.ConfirmedParked)throw new AudiException("park_confirmation_required");
        if(command is "lock" or "unlock"){if(!(Simulation&&backend is SimulatedBackend)&&!( !Simulation&&backend is LiveBackend {AccessEnabled:true}))throw new AudiException("lock_live_unverified");if(Simulation&&!req.ConfirmedParked)throw new AudiException("lock_confirmation_required");}
        if(command=="temperature"&&!TemperatureCommands.Valid(req.TargetTemperatureC))throw new AudiException("invalid_temperature");
        if(req.TargetTemperatureC.HasValue&&(command is not ("temperature" or "start")||!TemperatureCommands.Valid(req.TargetTemperatureC)))throw new AudiException("invalid_temperature");
        if(req.ClimateSettings!=null){if(command is not ("temperature" or "start")||!TemperatureCommands.Valid(req.TargetTemperatureC))throw new AudiException("invalid_climate_settings");_ = req.ClimateSettings.Changes().ToArray();}
        if(command!="read"&&!Controls)throw new AudiException("live_controls_disabled");
        var settings=new CamperSettings(req.TotalMinutes??120,req.MinBatteryPercent,req.SessionId);
        if(command is "camper" or "camper_update")Rules.Validate(settings);
        if(command=="camper" && ((req.CapacityKwh is double cap && (!double.IsFinite(cap)||cap<1||cap>200)) || (req.PowerKw is double power && (!double.IsFinite(power)||power<.1||power>20))))throw new AudiException("invalid_settings");
        lock(sync){
            if(closing||accountBusy)throw new AudiException("vehicle_busy");
            var (op,isNew)=ledger.Begin(req.RequestId,command,req);if(!isNew)return op;
            Operation Fail(string code){ledger.Finish(op.Id,"failed",code);return op with{State="failed",Error=code};}
            if(command=="camper_update"){
                if(!active||sessionId!=settings.SessionId||Remaining<=0)return Fail("session_not_editable");
                totalMinutes=settings.TotalMinutes;threshold=settings.MinBatteryPercent;
                if(Remaining>0)cancellation!.CancelAfter(TimeSpan.FromSeconds(Remaining));
                if(Remaining<=0)Cancel("duration");else if(latest is {} o&&Rules.Fresh(o.BatteryAt,DateTimeOffset.UtcNow,300)&&Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow) is {} issue)Cancel(issue);
                ledger.Finish(op.Id,"succeeded");return op with{State="succeeded"};
            }
            if(worker is {IsCompleted:false}){
                if(command is "read" or "restart"){
                    if(!CamperActionsAvailable)return Fail("vehicle_busy");
                    if(command=="restart"&&(!Rules.FreshActiveClimate(latest,DateTimeOffset.UtcNow)||latest!.DriveState=="on"))return Fail("restart_requires_active");
                    camperAction=op;return op;
                }
                if(command is "stop" or "camper_stop"){
                    if(!active)return Fail("vehicle_busy"); // Only a camper session can queue its own cleanup STOP.
                    if(pendingStopId!=null)return Fail("vehicle_busy");
                    pendingStopId=op.Id;Cancel("manual");return op;
                }
                return Fail("vehicle_busy");
            }
            if(Simulation&&(command is "lock" or "unlock")&&ledger.Recovery)return Fail("confirm_stop_before_retry");
            if(Simulation&&(command is "lock" or "unlock")&&(lockCommand is {Result:"unconfirmed",At: {} at}?at:ledger.LastUnknownAccessAt()) is {} uncertainAt){
                var door=ledger.History().FirstOrDefault()?.Fields.FirstOrDefault(f=>f.Id=="door_lock");
                if(door==null||door.Quality!="ok"||door.CapturedAt<=uncertainAt||!Rules.Fresh(door.CapturedAt,DateTimeOffset.UtcNow,180))return Fail("lock_unconfirmed");
            }
            if(command=="camper_stop")return Fail("no_active_camper");
            // A temperature-only write is independent of the climate start/stop recovery flag.
            // The worker gate above still excludes camping and concurrent operations.
            // Do not clear recovery or send a START/STOP as part of this setting.
            if(command=="temperature"&&active)return Fail("vehicle_busy");
            if(command=="temperature"&&!Simulation&&!identity.Configured)return Fail("configure_vehicle_first");
            if(command=="temperature"&&Rules.DriveIssue(latest,DateTimeOffset.UtcNow)=="vehicle_running")return Fail("vehicle_running");
            if(command is ("camper" or "restart")&&ledger.Recovery)return Fail("confirm_stop_before_retry");
            cancellation?.Dispose();cancellation=new();var token=cancellation.Token;operationId=op.Id;
            reason=null;cleanupError=null;stopConfirmed=false;climateOwned=false;campAdoptUnknown=false;campInitialManual=false;roundStarted=0;roundSeconds=0;phase=command=="camper"?"preflight":command;active=command=="camper";
            if(command is "lock" or "unlock")lockCommand=new(command,"preflight",At:DateTimeOffset.UtcNow);
            if(command=="temperature")temperatureCommand=new(req.TargetTemperatureC!.Value,"reading",OperationId:op.Id);
            if(command=="restart")restartView=new(op.Id);
            if(command is "flash" or "horn")flashView=new(op.Id);
            if(command is "start" or "stop" or "restart"){manualClimate=new(command,"preflight","not_checked",0,null,null,null,null);temperatureCommand=null;}
            else if(command=="camper")manualClimate=null;
            if(active){sessionId=Guid.NewGuid().ToString("N");
                campRecord=new CamperRecord(sessionId,DateTimeOffset.UtcNow,req.CapacityKwh??94.9,req.PowerKw??1.2);
                try{ledger.SaveCamper(campRecord);}catch{campRecord=null;active=false;sessionId=null;phase="error";operationId=null;return Fail("operation_storage_failed");}
                started=Stopwatch.GetTimestamp();totalMinutes=settings.TotalMinutes;threshold=settings.MinBatteryPercent;cycles=0;cancellation.CancelAfter(TimeSpan.FromMinutes(totalMinutes));}
            else {campRecord=null;sessionId=null;started=0;totalMinutes=0;cycles=0;threshold=null;}
            worker=Task.Run(()=>Run(op,token,req.TargetTemperatureC,req.ClimateSettings,req.ConfirmedParked,req.TargetSoc,req.StartClimateIfOff));return op;
        }
    }
    void Cancel(string why){reason??=why;active=false;nextCheck=null;cancellation?.Cancel();}
    void EnsureCamper(){if(!active)throw new OperationCanceledException();if(Remaining<=0){Cancel("duration");throw new OperationCanceledException();}}
    void GateStart(bool camper,bool allowStale=false){lock(sync){cancellation!.Token.ThrowIfCancellationRequested();RequireStartState(latest,camper,allowStale);if(camper){EnsureCamper();if(latest==null)throw new AudiException("battery_unknown");if(Rules.BatteryIssue(latest,threshold,DateTimeOffset.UtcNow) is {} issue)throw new AudiException(issue);}ledger.SetRecovery(true);climateOwned=true;}}
    void Phase(string value){lock(sync)phase=value;}
    void Observe(Observation o){lock(sync){latest=o;}}
    async Task<Observation> Read(CancellationToken ct){var o=await backend.Read(ct);Observe(o);return o;}
    static void RequireParked(Observation o){if(Rules.DriveIssue(o,DateTimeOffset.UtcNow) is {} issue)throw new AudiException(issue);}
    // Only a supervised adoption of fresh remote climate can relax unknown drive evidence for a camper renewal.
    void RequireStartState(Observation? o,bool camper,bool allowStale=false){
        if(!camper&&!Simulation&&allowStale&&o!=null){
            if(o.DriveState=="on")throw new AudiException("vehicle_running");
            var decision=ClimateCommands.ManualPreflight(o,"start",DateTimeOffset.UtcNow,watermark,true);
            if(decision=="proceed_stale")return;
        }
        if(camper&&campInitialManual){
            if(o?.DriveState=="on")throw new AudiException("vehicle_running");
            if(o==null||o.State!="off")throw new AudiException("climate_preflight_stale");
            // Only the explicit first-start preflight may grant a correlated wake exception.
            _=ClimateCommands.ManualPreflight(o,"start",DateTimeOffset.UtcNow,watermark,allowStale);
        }
        var issue=camper&&!campInitialManual?Rules.CamperDriveIssue(o,DateTimeOffset.UtcNow,campAdoptUnknown):Rules.ManualStartIssue(o,DateTimeOffset.UtcNow,Simulation);
        if(issue!=null)throw new AudiException(issue);
    }
    async Task<Observation> Poll(Func<Observation,bool> matches,CancellationToken ct){
        var start=Stopwatch.GetTimestamp();int failures=0;
        int[] offsets=Simulation?[1,2,3,5,10]:[15,20,25,30,35,40,45,50,55,60,90,120];
        foreach(var seconds in offsets){var wait=TimeSpan.FromSeconds(seconds)-Stopwatch.GetElapsedTime(start);if(wait < TimeSpan.FromSeconds(-1))continue;if(wait>TimeSpan.Zero)await Task.Delay(wait,ct);ct.ThrowIfCancellationRequested();
            try{var o=await Read(ct);failures=0;if(matches(o))return o;}catch(AudiException e) when(e.Retryable&&++failures<3){}
        }throw new AudiException("vehicle_confirmation_timeout");
    }
    bool NewClimate(Observation o,DateTimeOffset after){if(!Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)||o.CapturedAt<=after||o.CapturedAt<=watermark)return false;if(o.State is not ("on" or "off"))return false;watermark=o.CapturedAt;ledger.SaveWatermark(o.CapturedAt!.Value);return true;}
    async Task<Observation> Switch(string command,bool camper,CancellationToken ct,bool report=false,bool allowStale=false){
        var after=DateTimeOffset.UtcNow;Observation? before=null;
        void Guard(){if(command=="start")GateStart(camper,allowStale);else {ct.ThrowIfCancellationRequested();ledger.SetRecovery(true);}lock(sync)before=latest;after=DateTimeOffset.UtcNow;}
        ConfirmationEvidence Evaluate(Observation o){
            if(command=="start"&&(camper?o.DriveState=="on":Rules.DriveIssue(o,DateTimeOffset.UtcNow)=="vehicle_running"))throw new AudiException("vehicle_running");
            var evidence=ClimateCommands.Confirm(o,command=="start"?"on":"off",after,watermark,before,DateTimeOffset.UtcNow,camper&&command=="start");
            if(evidence.Confirmed&&camper&&command=="start"&&!Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow))evidence=evidence with{Confirmed=false,Reason="remaining_time_unknown"};
            // Preserve V6.5 monotonic observation watermark, including fresh non-target samples.
            if(evidence.Reason is ("confirmed" or "target_not_reached" or "remaining_time_unknown")){watermark=o.CapturedAt;ledger.SaveWatermark(o.CapturedAt!.Value);}return evidence;
        }
        bool Match(Observation o)=>Evaluate(o).Confirmed;
        void Progress(ClimateCommandView view){if(report)lock(sync)manualClimate=view with{WakeCloudOnly=manualClimate?.WakeCloudOnly??false};}
        Observation confirmedObservation;
        var wireCommand=camper&&command=="start"&&!campInitialManual?"restart":command;
        if(backend is IObservedCommandBackend observedBackend){
            try{confirmedObservation=await observedBackend.CommandObserved(wireCommand,()=>{Guard();Phase(command=="start"?"wait_start":"wait_final_stop");},sample=>{Observe(sample);return Evaluate(sample);},ct,report?(Action<ClimateCommandView>)Progress:null);}
            catch(AudiException e) when(command=="stop"&&e.Retryable){Phase("wait_final_stop");confirmedObservation=await Poll(Match,ct); /* ambiguous receipt: reconcile, never replay STOP */}
        }else{
            try{await backend.Command(wireCommand,Guard,ct);}catch(AudiException e) when(command=="stop"&&e.Retryable){}
            Phase(command=="start"?"wait_start":"wait_final_stop");confirmedObservation=await Poll(Match,ct);
        }
        ledger.SetRecovery(camper&&command=="start");return confirmedObservation;
    }
    // V7.4.8: manual and supervised camper restarts share two distinct commands.
    // Do not START until a fresh physical OFF report confirms the STOP.
    async Task<Observation> RestartClimate(CancellationToken ct,Observation? camperBaseline=null,bool reportManual=false){
        bool camper=camperBaseline!=null;bool report=!camper||reportManual;
        var before=camperBaseline??await Read(ct);
        void CheckActive(Observation o){
            if(o.DriveState=="on")throw new AudiException("vehicle_running");
            if(Simulation&&Rules.DriveIssue(o,DateTimeOffset.UtcNow) is {} issue)throw new AudiException(issue);
            if(camper){lock(sync){EnsureCamper();if(Rules.CamperDriveIssue(o,DateTimeOffset.UtcNow,campAdoptUnknown) is {} driveIssue)throw new AudiException(driveIssue);if(Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow) is {} batteryIssue)throw new AudiException(batteryIssue);}}
            if(!Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow)||o.CapturedAt<watermark)throw new AudiException("restart_requires_active");
        }
        CheckActive(before);
        if(report)lock(sync)restartView=restartView! with{BeforeMinutes=before.RemainingMinutes,BeforeAt=before.CapturedAt,Stage="stopping"};
        Phase(camper?"camper_renew_stop":"restart_stopping");
        async Task<Observation> SendLeg(string command,Observation baseline,string target,Action check){
            var sent=DateTimeOffset.UtcNow;
            void Guard(){lock(sync){ct.ThrowIfCancellationRequested();check();sent=DateTimeOffset.UtcNow;ledger.SetRecovery(true);climateOwned=true;if(camper&&target=="on")stopConfirmed=false;}}
            ConfirmationEvidence Evaluate(Observation o){
                if(o.DriveState=="on")throw new AudiException("vehicle_running");
                var evidence=ClimateCommands.ConfirmRestartLeg(o,target,baseline,sent,watermark,DateTimeOffset.UtcNow);
                if(report&&target=="on"&&Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)&&o.CapturedAt>sent&&o.CapturedAt>baseline.CapturedAt){
                    lock(sync)restartView=restartView! with{AfterMinutes=o.RemainingMinutes,AfterAt=o.CapturedAt};
                }
                if(evidence.Confirmed){watermark=o.CapturedAt;ledger.SaveWatermark(o.CapturedAt!.Value);}
                return evidence;
            }
            if(backend is IObservedCommandBackend observed){
                return await observed.CommandObserved(command,Guard,o=>{Observe(o);return Evaluate(o);},ct,!report?null:(Action<ClimateCommandView>)(v=>{lock(sync)manualClimate=v;}));
            }
            await backend.Command(command,Guard,ct);
            return await Poll(o=>Evaluate(o).Confirmed,ct);
        }
        var off=await SendLeg("stop",before,"off",()=>CheckActive(before));
        // STOP is confirmed. No automatic cleanup/replay if the next leg cannot be sent.
        ledger.SetRecovery(false);
        if(camper){lock(sync){climateOwned=false;stopConfirmed=true;}}
        if(report)lock(sync)restartView=restartView! with{Stage="starting",StopAt=off.CapturedAt};
        Phase(camper?"camper_renew_start":"restart_starting");
        void CheckOff(){
            ct.ThrowIfCancellationRequested();
            if(off.DriveState=="on")throw new AudiException("vehicle_running");
            if(off.State!="off"||!Rules.Fresh(off.CapturedAt,DateTimeOffset.UtcNow,180)||off.CapturedAt<watermark)throw new AudiException("climate_preflight_stale");
            if(camper){lock(sync){EnsureCamper();if(Rules.CamperRestartOffIssue(before,off,DateTimeOffset.UtcNow,campAdoptUnknown&&!Simulation) is {} driveIssue)throw new AudiException(driveIssue);if(Rules.BatteryIssue(off,threshold,DateTimeOffset.UtcNow) is {} batteryIssue)throw new AudiException(batteryIssue);}}
            else RequireStartState(off,false);
        }
        CheckOff();
        // The internal restart command deliberately maps to START with null JSON (Issue #771).
        var on=await SendLeg("restart",off,"on",CheckOff);
        var beforeEnd=before.CapturedAt!.Value.AddMinutes(before.RemainingMinutes!.Value);
        var afterEnd=on.CapturedAt!.Value.AddMinutes(on.RemainingMinutes!.Value);
        var extended=afterEnd>beforeEnd.AddSeconds(Simulation?1:60);
        if(report)lock(sync)restartView=restartView! with{Stage="confirmed",AfterMinutes=on.RemainingMinutes,AfterAt=on.CapturedAt,TimerExtended=extended};
        Console.WriteLine($"[AudiConnect] {(camper?"Camper":"ReStart")} cycle confirmed OFF={off.CapturedAt:O} ON={on.CapturedAt:O} beforeRemaining={before.RemainingMinutes} min afterRemaining={on.RemainingMinutes} min deltaSeconds={(afterEnd-beforeEnd).TotalSeconds:0.##} timerExtended={extended}");
        ledger.SetRecovery(camper);
        if(report)await RefreshAfterManualClimate(ct,"restart_confirmed");
        if(camper)lock(sync){EnsureCamper();if(latest?.DriveState=="on")throw new AudiException("vehicle_running");if(Rules.BatteryIssue(latest??on,threshold,DateTimeOffset.UtcNow) is {} issue)throw new AudiException(issue);}
        return on;
    }
    async Task<Observation> Refresh(bool climateOnly,CancellationToken ct,bool parkedRequired=false){
        var after=DateTimeOffset.UtcNow;
        void Guard(){ct.ThrowIfCancellationRequested();after=DateTimeOffset.UtcNow;}
        bool Match(Observation o){if((climateOnly||parkedRequired)&&Rules.DriveIssue(o,DateTimeOffset.UtcNow)=="vehicle_running")throw new AudiException("vehicle_running");if(parkedRequired)return Rules.DriveIssue(o,DateTimeOffset.UtcNow)==null&&o.DriveAt>after;return NewClimate(o,after)||(!climateOnly&&((Rules.Fresh(o.BatteryAt,DateTimeOffset.UtcNow,300)&&o.BatteryAt>after)||(Rules.Fresh(o.DriveAt,DateTimeOffset.UtcNow,Rules.DriveFreshSeconds)&&o.DriveAt>after)));}
        if(backend is IObservedCommandBackend observedBackend)return await observedBackend.CommandObserved("refresh",()=>{Guard();Phase("wait_refresh");},sample=>{Observe(sample);var matched=Match(sample);return new ConfirmationEvidence(matched,matched?"confirmed":"refresh_not_new",after,watermark,null,null,null);},ct);
        await backend.Command("refresh",Guard,ct);Phase("wait_refresh");return await Poll(Match,ct);
    }
    async Task SaveFull(CancellationToken ct){var s=await backend.ReadFull(ct);ledger.Save(s);Observe(s.Observation);ReconcileManualStop(s.Observation);ReconcileLegacyRestart(s.Observation);}
    // A confirmed climate command is not failed just because the subsequent telemetry read fails.
    // Retain its newer confirmed climate observation if the full read returns older cloud data.
    async Task RefreshAfterManualClimate(CancellationToken ct,string result="vehicle_confirmed"){
        lock(sync){if(manualClimate is {} m)manualClimate=m with{Result=result,RefreshState="reading",RefreshError=null};}
        try{
            var full=await backend.ReadFull(ct);ledger.Save(full);
            lock(sync){
                var incoming=full.Observation;
                if(latest is {} previous && previous.State is ("on" or "off") && previous.CapturedAt is {} stamp &&
                   (incoming.State=="unknown" || incoming.CapturedAt==null || incoming.CapturedAt<=stamp))
                    incoming=incoming with{State=previous.State,CapturedAt=previous.CapturedAt,RemainingMinutes=previous.RemainingMinutes};
                latest=incoming;
                if(manualClimate is {} m)manualClimate=m with{RefreshState=full.Complete?"saved":"partial"};
            }
        }catch(Exception ex){
            lock(sync){if(manualClimate is {} m)manualClimate=m with{RefreshState="failed",RefreshError=ex is AudiException ae?ae.DisplayCode:"status_unavailable"};}
            Console.WriteLine("[AudiConnect] climate confirmed; full refresh incomplete: "+ex.GetType().Name);
        }
    }
    void ReconcileManualStop(Observation o){
        lock(sync){
            if(active||manualClimate is not {Command:"stop",Result:"vehicle_unconfirmed",SentAt:DateTimeOffset sent} m||!ledger.Recovery)return;
            if(!ClimateCommands.CanReconcileStop(o,sent,watermark,m.LatestObservedCapturedAt??m.LastPoll?.CapturedAt,DateTimeOffset.UtcNow))return;
            if(watermark==null||o.CapturedAt>watermark){ledger.SaveWatermark(o.CapturedAt!.Value);watermark=o.CapturedAt;}
            ledger.SetRecovery(false);
            // Preserve the original operation ledger and cloud outcome; only resolve the current physical state.
            manualClimate=m with{Result="vehicle_state_reconciled",ReconciledCapturedAt=o.CapturedAt};
            Console.WriteLine($"[AudiConnect] later read confirmed OFF captured={o.CapturedAt:O}; original command outcome unchanged");
        }
    }
    // Upgrade V7.4.5's resolved ReStart recovery flag only on a fresh read of active climate.
    // Never clear an ambiguous transport result or a recovery flag from START/STOP/camping.
    void ReconcileLegacyRestart(Observation o){
        lock(sync){
            if(active||!ledger.Recovery||o.DriveState=="on"||!Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow)||o.CapturedAt<watermark)return;
            if(ledger.LastClimateOperation() is not {Command:"restart",State:"outcome_unknown",Error:"restart_timer_not_extended"} previous||o.CapturedAt<=previous.CreatedAt)return;
            ledger.SaveWatermark(o.CapturedAt!.Value);watermark=o.CapturedAt;ledger.SetRecovery(false);
            Console.WriteLine("[AudiConnect] resolved previous ReStart recovery after fresh vehicle read; manual retry available");
        }
    }
    // Recordkeeping must not interrupt the existing remote-control or cleanup flow.
    void StoreCamp(CamperRecord row){campRecord=row;try{ledger.SaveCamper(row);}catch(Exception e){Trace.TraceError("Camper history save failed: "+e.GetType().Name);}}
    static bool UsableSoc(Observation? o,DateTimeOffset now)=>o is {Battery: double b} && double.IsFinite(b)&&b>=0&&b<=100&&Rules.Fresh(o.BatteryAt,now,300);
    bool CheckCamperSample(Observation check){
        if(check.DriveState=="on")throw new AudiException("vehicle_running");
        if(check.State=="off"&&Rules.Fresh(check.CapturedAt,DateTimeOffset.UtcNow,180)){
            lock(sync){reason="vehicle_stopped";stopConfirmed=true;climateOwned=false;ledger.SetRecovery(false);}return false;
        }
        if(Rules.CamperDriveIssue(check,DateTimeOffset.UtcNow,campAdoptUnknown) is {} issue)throw new AudiException(issue);
        lock(sync){EnsureCamper();if(Rules.BatteryIssue(check,threshold,DateTimeOffset.UtcNow) is {} batteryIssue)throw new AudiException(batteryIssue);}
        return true;
    }
    // The main camper task alone performs these requests. No independent START/STOP task,
    // no cancellation/recreation of the camper session, and no reset of total elapsed time.
    async Task<Observation?> RunCamperAction(Operation action,CancellationToken ct){
        string? error=null;string? result=null;bool uncertain=false;string? previousOperation;string previousPhase;
        lock(sync){previousOperation=operationId;previousPhase=phase;operationId=action.Id;phase="camper_manual_"+action.Command;
            if(action.Command=="restart"){restartView=new(action.Id);manualClimate=new("restart","preflight","not_checked",0,null,null,null,null);}}
        try{
            lock(sync)EnsureCamper();ct.ThrowIfCancellationRequested();
            if(action.Command=="read"){await SaveFull(ct);ct.ThrowIfCancellationRequested();return null;}
            var before=await Read(ct);var on=await RestartClimate(ct,before,reportManual:true);result="restart_confirmed";return on;
        }catch(OperationCanceledException){error="switch_cancelled";uncertain=action.Command=="restart"&&ledger.Recovery;throw;}
        catch(AudiException e){error=e.DisplayCode;uncertain=action.Command=="restart"&&ledger.Recovery&&restartView?.Stage is ("stopping" or "starting");if(action.Command=="restart")throw;return null;}
        catch{error="operation_failed";uncertain=action.Command=="restart"&&ledger.Recovery;if(action.Command=="restart")throw;return null;}
        finally{lock(sync){
            if(action.Command=="restart"&&manualClimate is {} m)manualClimate=m with{Result=error==null?"restart_confirmed":uncertain?"vehicle_unconfirmed":"failed"};
            ledger.Finish(action.Id,error==null?"succeeded":uncertain?"outcome_unknown":"failed",error,result);
            camperAction=null;operationId=previousOperation;phase=action.Command=="read"?previousPhase:"camper_round_update";
        }}
    }
    async Task Camper(CancellationToken ct,bool confirmedParked,bool startClimateIfOff){
        var o=await Read(ct);
        // A supervised first start uses the same preflight/wake and configured START body
        // as the ordinary climate button. An already running climate is adopted, never restarted.
        bool explicitStart=startClimateIfOff&&confirmedParked&&!Simulation;
        bool allowStale=false;
        string? issue;
        if(o.DriveState=="on")throw new AudiException("vehicle_running");
        if(explicitStart){
            lock(sync)issue=Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow);
            if(issue=="battery")throw new AudiException(issue);
            bool climateNeedsWake=!Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)||o.CapturedAt<watermark||o.State is not ("on" or "off");
            if(climateNeedsWake){
                var decision=await ManualClimatePreflight("start",ct,o,camper:true);
                o=latest!;allowStale=decision=="proceed_stale";
            }
            // If climate was already readable, allow one update for missing/stale battery
            // or missing ON timer. Never send a second wake after the manual preflight.
            lock(sync)issue=Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow);
            if(!climateNeedsWake&&(issue is ("battery_stale" or "battery_unknown")||o.State=="on"&&!Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow))){
                o=await Refresh(false,ct);allowStale=false;
            }
            if(o.DriveState=="on")throw new AudiException("vehicle_running");
            if(o.State=="off")_=ClimateCommands.ManualPreflight(o,"start",DateTimeOffset.UtcNow,watermark,allowStale);
            else if(!Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow))throw new AudiException("remaining_time_unknown");
        }else{
            var driveIssue=Rules.DriveIssue(o,DateTimeOffset.UtcNow);
            bool canAdopt=confirmedParked&&Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow);
            if(!canAdopt&&!startClimateIfOff&&!Simulation&&new DriveStatusMapping(config).Configured&&driveIssue is ("drive_stale" or "drive_unknown"))o=await Refresh(false,ct,parkedRequired:true);
            if(Rules.CamperDriveIssue(o,DateTimeOffset.UtcNow,confirmedParked) is {} initialIssue)throw new AudiException(initialIssue);
            if(Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)&&(watermark==null||o.CapturedAt>watermark)){watermark=o.CapturedAt;ledger.SaveWatermark(o.CapturedAt!.Value);}
            lock(sync)issue=Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow);
            if(issue is "battery" or "battery_unknown")throw new AudiException(issue);
            if(issue=="battery_stale"||!Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)||o.CapturedAt<watermark||o.State=="unknown"||o.State=="on"&&o.RemainingMinutes==null)o=await Refresh(true,ct);
            if(Rules.CamperDriveIssue(o,DateTimeOffset.UtcNow,confirmedParked) is {} refreshedIssue)throw new AudiException(refreshedIssue);
        }
        lock(sync){EnsureCamper();if(Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow) is {} problem)throw new AudiException(problem);}
        if(Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)&&(watermark==null||o.CapturedAt>watermark)){watermark=o.CapturedAt;ledger.SaveWatermark(o.CapturedAt!.Value);}
        Console.WriteLine($"[AudiConnect] camper preflight state={o.State} climateAt={o.CapturedAt:O} battery={o.Battery} batteryAt={o.BatteryAt:O} drive={o.DriveState} explicitStart={explicitStart} wakeCloudOnly={allowStale}");
        bool adopted=Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow);
        campAdoptUnknown=adopted&&confirmedParked;
        var baseline=o; // before first command, or first observation of already-running climate
        if(adopted){ledger.SetRecovery(true);climateOwned=true;}
        if(!adopted){
            if(o.State!="off"||(!allowStale&&!Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180))||o.CapturedAt<watermark)throw new AudiException("status_unavailable");
            campInitialManual=explicitStart;
            try{Phase("camper_initial_start");o=await Switch("start",true,ct,allowStale:allowStale);}
            catch(AudiException e) when(explicitStart&&e.HttpStatus is (400 or 401 or 403 or 404 or 405 or 422)&&e.Code is ("request_rejected" or "authorization_blocked")){
                lock(sync){climateOwned=false;ledger.SetRecovery(false);}throw;
            }finally{campInitialManual=false;}
            if(!Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow))throw new AudiException("remaining_time_unknown");
            campAdoptUnknown=startClimateIfOff&&confirmedParked&&!Simulation;
            if(Rules.CamperDriveIssue(o,DateTimeOffset.UtcNow,campAdoptUnknown) is {} startIssue)throw new AudiException(startIssue);
            lock(sync){EnsureCamper();if(Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow) is {} afterIssue)throw new AudiException(afterIssue);}
        }
        lock(sync){if(campRecord is {} row){var now=DateTimeOffset.UtcNow;var valid=UsableSoc(baseline,now);StoreCamp(row with{State="running",StartedAt=now,StartSoc=valid?baseline.Battery:null,StartSocAt=valid?baseline.BatteryAt:null,Adopted=adopted});}}
        while(true){
            if(o.RemainingMinutes is not double minutes||o.CapturedAt==null)throw new AudiException("remaining_time_unknown");
            var seconds=Math.Max(0,minutes*60-(DateTimeOffset.UtcNow-o.CapturedAt.Value).TotalSeconds);double lead=Simulation?5:300;
            bool shortCycle=cycles>0&&!adopted&&seconds<=lead;adopted=false;
            long begin=Stopwatch.GetTimestamp();double delay=shortCycle?seconds:Math.Max(0,seconds-lead);
            lock(sync){EnsureCamper();cycles++;roundStarted=begin;roundSeconds=seconds;phase=shortCycle?"waiting_expiry":"running";nextCheck=DateTimeOffset.UtcNow.AddSeconds(delay);}
            double nextDriveCheck=Simulation?1:120;
            bool manuallyRenewed=false;
            while(true){
                Operation? requested;
                lock(sync){EnsureCamper();requested=camperAction;
                    if(requested==null&&Stopwatch.GetElapsedTime(begin).TotalSeconds>=delay){phase="renewing";nextCheck=null;break;}}
                if(requested!=null){
                    var renewed=await RunCamperAction(requested,ct);
                    if(renewed!=null){if(latest is {} refreshed&&!CheckCamperSample(refreshed))return;o=latest is {} fresh&&Rules.FreshActiveClimate(fresh,DateTimeOffset.UtcNow)&&fresh.CapturedAt>=renewed.CapturedAt?fresh:renewed;manuallyRenewed=true;break;}
                    if(ledger.Find(requested.Id)?.State=="succeeded"&&latest is {} sample&&!CheckCamperSample(sample))return;
                    // A read never resets this round's deadline. Re-evaluate the original schedule.
                    continue;
                }
                if(Stopwatch.GetElapsedTime(begin).TotalSeconds>=nextDriveCheck){if(!CheckCamperSample(await Read(ct)))return;nextDriveCheck=Stopwatch.GetElapsedTime(begin).TotalSeconds+(Simulation?1:120);}
                await Task.Delay(250,ct);
            }
            if(manuallyRenewed)continue;
            lock(sync){EnsureCamper();nextCheck=null;}
            if(shortCycle){
                o=await Read(ct);
                if(o.DriveState=="on")throw new AudiException("vehicle_running");
                if(campAdoptUnknown&&Rules.DriveIssue(o,DateTimeOffset.UtcNow)!=null){
                    if(o.State=="off"&&Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)){lock(sync){reason="vehicle_stopped";stopConfirmed=true;climateOwned=false;ledger.SetRecovery(false);}return;}
                    throw new AudiException("drive_unknown");
                }
                RequireParked(o);
                lock(sync)issue=Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow);
                if(issue=="battery_stale")o=await Refresh(false,ct);
                RequireParked(o);if(o.State!="off"||!Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)||o.CapturedAt<watermark)throw new AudiException("status_unavailable");o=await Switch("start",true,ct);continue;
            }
            o=await Refresh(true,ct);
            if(o.DriveState=="on")throw new AudiException("vehicle_running");
            if(o.State=="off"&&Rules.Fresh(o.CapturedAt,DateTimeOffset.UtcNow,180)){lock(sync){reason="vehicle_stopped";stopConfirmed=true;climateOwned=false;ledger.SetRecovery(false);}return;}
            if(!Rules.FreshActiveClimate(o,DateTimeOffset.UtcNow))throw new AudiException("status_unavailable");
            if(Rules.CamperDriveIssue(o,DateTimeOffset.UtcNow,campAdoptUnknown) is {} renewIssue)throw new AudiException(renewIssue);
            lock(sync){EnsureCamper();if(Rules.BatteryIssue(o,threshold,DateTimeOffset.UtcNow) is {} problem)throw new AudiException(problem);}
            // V7.4.8: use the same confirmed two-leg restart as manual ReStart.
            o=await RestartClimate(ct,o);
        }
    }
    async Task FinalOff(bool report=false){Phase("stopping");using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(210));try{await Switch("stop",false,timeout.Token,report);lock(sync)stopConfirmed=true;}catch(AudiException e){lock(sync)cleanupError=e.DisplayCode;}catch{lock(sync)cleanupError="stop_unconfirmed";}}
    async Task<string> ManualClimatePreflight(string command,CancellationToken ct,Observation? initial=null,bool camper=false){
        var o=initial??await Read(ct);ct.ThrowIfCancellationRequested();
        string decision;
        try{decision=ClimateCommands.Preflight(o,command,DateTimeOffset.UtcNow,watermark);}
        catch(AudiException e) when(e.Code is ("climate_unknown" or "climate_preflight_stale") && backend is IClimateWakeBackend){
            // Explicit user action only. Do not wake during login, normal reads or background polling.
            if(command=="start"&&(camper?o.DriveState=="on":Rules.DriveIssue(o,DateTimeOffset.UtcNow)=="vehicle_running"))throw new AudiException("vehicle_running");
            lock(sync){if(manualClimate is {} m)manualClimate=m with{Result="waking"};}
            if(camper)Phase("camper_initial_wake");
            var wake=await ((IClimateWakeBackend)backend).WakeForClimate(o.CapturedAt,watermark,ct,v=>{
                if(camper&&v.Result=="wake_cooldown_rechecking")Phase("camper_initial_wake_recheck");
                lock(sync){if(manualClimate is {} m)manualClimate=m with{Result=v.Result=="wake_cooldown_rechecking"?v.Result:v.Result=="submitting"?"waking":"wake_confirming",CloudState=v.CloudState,Polls=v.Polls,HttpStatus=v.HttpStatus,AudiCode=v.AudiCode,LastPoll=v.LastPoll};}
            });
            ct.ThrowIfCancellationRequested();o=wake.Sample;Observe(o);
            if(command=="start"&&o.DriveState=="on")throw new AudiException("vehicle_running");
            decision=ClimateCommands.ManualPreflight(o,command,DateTimeOffset.UtcNow,watermark,wake.CloudOnly);
            lock(sync){if(manualClimate is {} m)manualClimate=m with{Result=decision=="proceed_stale"?"wake_cloud_only":"wake_rechecking",LatestObservedCapturedAt=o.CapturedAt,WakeCloudOnly=decision=="proceed_stale"};}
        }
        lock(sync){if(manualClimate is {} m)manualClimate=m with{LatestObservedCapturedAt=o.CapturedAt};}
        Console.WriteLine($"[AudiConnect] climate preflight {command} state={o.State} captured={o.CapturedAt:O} result={decision}");
        return decision;
    }
    Task<FieldValue> WriteClimate(double target,ClimateSettingsPatch? patch,CancellationToken ct,Action<TemperatureCommandView> progress){
        if(patch!=null){if(backend is not IClimateSettingsBackend full)throw new AudiException("unsupported_command");return full.SetClimateSettings(target,patch,ct,progress);}
        if(backend is not ITemperatureBackend temp)throw new AudiException("unsupported_command");return temp.SetTemperature(target,ct,progress);
    }
    async Task Run(Operation op,CancellationToken ct,double? targetTemperature=null,ClimateSettingsPatch? patch=null,bool confirmedParked=false,int? targetSoc=null,bool startClimateIfOff=false){string? error=null;string? outcome=null;bool doCleanup=false;bool recoveryBefore=ledger.Recovery;
        try{
            // V7.5.9: TokenVault validates and expires the market profile itself.
            switch(op.Command){
                case "read":await SaveFull(ct);break;
                case "refresh":await Refresh(false,ct);await SaveFull(ct);break;
                case "start":
                    var startDecision=await ManualClimatePreflight("start",ct);
                    if(startDecision=="already_on"){
                        outcome=startDecision;await RefreshAfterManualClimate(ct,outcome);break;
                    }
                    var allowStale=startDecision=="proceed_stale";
                    RequireStartState(latest,false,allowStale);
                    if(targetTemperature is double target){
                        if(backend is not ITemperatureBackend tempBackend)throw new AudiException("unsupported_command");
                        lock(sync){temperatureCommand=new(target,"reading");if(manualClimate is {} m)manualClimate=m with{Result="preparing_temperature"};}
                        var applied=await WriteClimate(target,patch,ct,view=>{lock(sync){temperatureCommand=view;if(view.Result is ("vehicle_confirmed" or "already_set")&&view.Reported is {} actual)confirmedTemperature=actual;}});
                        lock(sync)confirmedTemperature=applied;
                        ct.ThrowIfCancellationRequested();
                        var refreshed=backend is LiveBackend liveTemp?await liveTemp.ReadForTemperatureStart(target,ct,patch):await Read(ct);
                        Observe(refreshed);
                        if(ClimateCommands.ManualPreflight(refreshed,"start",DateTimeOffset.UtcNow,watermark,allowStale)=="already_on"){
                            // An external operation may have started climate during the temperature write. Do not send a second START.
                            outcome="already_on_after_temperature";await RefreshAfterManualClimate(ct,outcome);break;
                        }
                        RequireStartState(refreshed,false,allowStale);
                    }
                    await Switch("start",false,ct,true,allowStale);await RefreshAfterManualClimate(ct);break;
                case "restart":
                    await RestartClimate(ct);outcome="restart_confirmed";break;
                case "stop":
                    var stopDecision=await ManualClimatePreflight("stop",ct);
                    if(stopDecision=="already_off"){
                        // Do not clear an earlier uncertain-command recovery flag merely on a current OFF observation.
                        outcome=stopDecision;await RefreshAfterManualClimate(ct,outcome);break;
                    }
                    await FinalOff(true);if(!stopConfirmed)error=cleanupError??"stop_unconfirmed";else await RefreshAfterManualClimate(ct);break;
                case "temperature":{
                    if(backend is not ITemperatureBackend temperatureBackend)throw new AudiException("unsupported_command");
                    // V7.7.8: standalone setting has one 30-second budget for read, PUT,
                    // confirmation and refresh. Combined START keeps its original deadline.
                    using var settingsDeadline=CancellationTokenSource.CreateLinkedTokenSource(ct);
                    settingsDeadline.CancelAfter(TimeSpan.FromSeconds(30));
                    var settingsToken=settingsDeadline.Token;
                    FieldValue confirmed;
                    try{
                        confirmed=await WriteClimate(targetTemperature!.Value,patch,settingsToken,view=>{lock(sync){temperatureCommand=view with{OperationId=op.Id};if(view.Result is ("vehicle_confirmed" or "already_set")&&view.Reported is {} actual)confirmedTemperature=actual;}});
                    }catch(OperationCanceledException) when(!ct.IsCancellationRequested&&settingsDeadline.IsCancellationRequested){
                        bool uncertain;
                        lock(sync){uncertain=temperatureCommand?.Result is "unconfirmed" or "submitting" or "confirming";
                            if(temperatureCommand is {} t)temperatureCommand=t with{Result=uncertain?"unconfirmed":"failed",Error=uncertain?"temperature_unconfirmed":"temperature_timeout"};}
                        throw new AudiException(uncertain?"temperature_unconfirmed":"temperature_timeout");
                    }
                    lock(sync){confirmedTemperature=confirmed;if(temperatureCommand is {} t)temperatureCommand=t with{RefreshState="reading",RefreshError=null};}
                    // A confirmed setting remains successful even when the remaining refresh budget expires.
                    try{
                        var full=await backend.ReadFull(settingsToken);ledger.Save(full);Observe(full.Observation);ReconcileManualStop(full.Observation);
                        lock(sync){if(temperatureCommand is {} t)temperatureCommand=t with{RefreshState=full.Complete?"saved":"partial"};}
                    }catch(Exception ex){
                        lock(sync){if(temperatureCommand is {} t)temperatureCommand=t with{RefreshState="failed",RefreshError=ex is AudiException ae?ae.DisplayCode:"status_unavailable"};}
                        Console.WriteLine("[AudiConnect] temperature confirmed; snapshot refresh incomplete: "+ex.GetType().Name);
                    }
                    break;
                }
                case "lock":case "unlock":
                    // The explicit requested direction is checked by the backend before any write.
                    // Full refresh is a separate read operation initiated after the result dialog closes.
                    if(Simulation&&backend is SimulatedBackend simulated){
                        var pre=await backend.ReadFull(ct);ledger.Save(pre);Observe(pre.Observation);RequireParked(pre.Observation);
                        var door=pre.Fields.FirstOrDefault(f=>f.Id=="door_lock"&&f.Quality=="ok");
                        if(door==null||door.Display is not ("已上鎖" or "未上鎖"))throw new AudiException("lock_state_stale");
                        if(door.Display==(op.Command=="lock"?"已上鎖":"未上鎖"))outcome=op.Command=="lock"?"already_locked":"already_unlocked";
                        else{lock(sync)lockCommand=lockCommand! with{Result="submitting"};await simulated.SetLock(op.Command,ct);outcome="simulation_confirmed";}
                    }
                    else if(!Simulation&&backend is LiveBackend {AccessEnabled:true} liveAccess){
                        outcome=await liveAccess.SetAccess(op.Command,ct,stage=>{lock(sync)lockCommand=lockCommand! with{Result=stage};});
                    }else throw new AudiException("lock_live_unverified");
                    break;
                case "charge_target":case "flash":case "horn":
                    if(!Simulation&&!identity.Configured)throw new AudiException("configure_vehicle_first");
                    if(latest?.DriveState=="on"&&Rules.Fresh(latest.DriveAt,DateTimeOffset.UtcNow,180))throw new AudiException("vehicle_running");
                    if(Simulation&&backend is SimulatedBackend demo){await demo.EnergyOrFlash(op.Command,targetSoc,ct);outcome="simulation_confirmed";}
                    else if(backend is LiveBackend live){outcome=await live.EnergyOrFlash(op.Command,targetSoc,ct,stage=>{if(op.Command is "flash" or "horn")lock(sync){flashView=new(op.Id,stage);}});}
                    else throw new AudiException("unsupported_command");
                    if(op.Command is "flash" or "horn")lock(sync){flashView=new(op.Id,"refreshing");}
                    try{await SaveFull(ct);if(op.Command is "flash" or "horn")lock(sync){flashView=new(op.Id,"refreshing","saved");}}catch{if(op.Command is "flash" or "horn")lock(sync){flashView=new(op.Id,"refreshing","failed");}Console.WriteLine("[AudiConnect] post-command refresh incomplete");}
                    break;
                case "camper":await Camper(ct,confirmedParked,startClimateIfOff);break;
            }
        }catch(OperationCanceledException){lock(sync){reason??=op.Command=="camper"&&Remaining<=0?"duration":"manual";doCleanup=climateOwned&&op.Command!="restart";if(op.Command!="camper")error="switch_cancelled";}}
        catch(AudiException e){error=e.DisplayCode;lock(sync){if(op.Command=="camper")Console.WriteLine($"[AudiConnect] camper failed phase={phase} reason={e.DisplayCode} climate={latest?.State??"unknown"} climateAt={latest?.CapturedAt:O} remaining={latest?.RemainingMinutes} battery={latest?.Battery} batteryAt={latest?.BatteryAt:O}");reason??=e.DisplayCode;
            if(op.Command!="restart"&&e.Code=="vehicle_running"&&climateOwned&&latest is {} observed&&observed.State=="off"&&Rules.Fresh(observed.CapturedAt,DateTimeOffset.UtcNow,180)){stopConfirmed=true;ledger.SetRecovery(false);}
            // An explicit 4xx command rejection (except ambiguous timeout/conflict/rate limit) does not create a new recovery lock.
            if(op.Command=="start"&&climateOwned&&!recoveryBefore&&(e.Code=="audi_command_failed"||e.HttpStatus is (400 or 401 or 403 or 404 or 405 or 422))){ledger.SetRecovery(false);}
            // Do not silently reverse a one-shot manual START just because the vehicle report was late.
            // Keep recoveryRequired for an uncertain result; explicit STOP is still available.
            doCleanup=op.Command is not ("start" or "restart")&&climateOwned&&!e.Authorization&&e.Code is not ("request_rejected" or "vehicle_running");
        }}
        catch{error="operation_failed";lock(sync){reason??=error;doCleanup=op.Command is not ("start" or "restart")&&climateOwned;}}
        finally{
            bool attempted=op.Command=="stop";
            while(true){
              bool cleanup; lock(sync){active=false;nextCheck=null;if(camperAction is {} cancelled){try{ledger.Finish(cancelled.Id,"failed","switch_cancelled");}catch{cleanupError??="operation_storage_failed";}camperAction=null;}cleanup=!attempted&&(pendingStopId!=null||doCleanup)&&!(op.Command=="camper"&&stopConfirmed&&!climateOwned);
              if(!cleanup){
                try{if(op.Command=="camper"&&!stopConfirmed&&cleanupError!=null)error??=cleanupError;
                    if(op.Command=="camper"&&campRecord is {} row){var now=DateTimeOffset.UtcNow;var valid=stopConfirmed&&latest?.State=="off"&&UsableSoc(latest,now)&&latest!.BatteryAt>row.StartSocAt;
                        StoreCamp(row with{State=row.StartedAt==null?"not_started":stopConfirmed?"completed":"unconfirmed",EndedAt=now,EndSoc=valid?latest!.Battery:null,EndSocAt=valid?latest!.BatteryAt:null,Cycles=cycles,Reason=reason??error??cleanupError,StopConfirmed=stopConfirmed});}
                    bool manual=op.Command is "start" or "stop" or "restart";
                    bool temperature=op.Command=="temperature";
                    bool door=op.Command is "lock" or "unlock";
                    if(door)lockCommand=new(op.Command,error==null?(outcome??(Simulation?"simulation_confirmed":"vehicle_confirmed")):error=="lock_unconfirmed"?"unconfirmed":"failed",error,lockCommand?.At,lockCommand?.RefreshState,lockCommand?.RefreshError);
                    bool uncertain=(door&&error=="lock_unconfirmed")||(manual&&error is ("vehicle_confirmation_timeout" or "stop_unconfirmed" or "restart_timer_not_extended"))||((temperature||op.Command=="start"&&targetTemperature.HasValue)&&temperatureCommand?.Result=="unconfirmed")||error=="temperature_unconfirmed"||error=="charge_target_unconfirmed"||error=="flash_unconfirmed"||error=="horn_unconfirmed"||(op.Command=="restart"&&climateOwned&&ledger.Recovery&&error!=null);
                    if((temperature||op.Command=="start"&&targetTemperature.HasValue&&!climateOwned)&&temperatureCommand is {} tc&&error!=null&&tc.Result is ("reading" or "submitting" or "confirming"))temperatureCommand=tc with{Result="failed",Error=error};
                    if(manual&&manualClimate is {} m){
                        // Covers simulation, preflight errors and fallback reconciliation too.
                        var terminal=error==null?(outcome??"vehicle_confirmed"):uncertain&&(op.Command!="start"||climateOwned)?"vehicle_unconfirmed":m.Result is ("preflight" or "waking" or "wake_confirming" or "wake_rechecking" or "wake_cloud_only" or "preparing_temperature" or "submitting" or "confirming" or "vehicle_confirmed")?"failed":m.Result;
                        manualClimate=m with{Result=terminal};
                    }
                    ledger.Finish(op.Id,error==null?"succeeded":uncertain?"outcome_unknown":"failed",error,error==null?outcome:null);if(pendingStopId is {} id)ledger.Finish(id,stopConfirmed?"succeeded":"failed",stopConfirmed?null:cleanupError??"stop_unconfirmed");}catch{cleanupError??="operation_storage_failed";}
                pendingStopId=null;phase=(op.Command is ("start" or "stop" or "restart"))&&error is ("vehicle_confirmation_timeout" or "stop_unconfirmed" or "restart_timer_not_extended")?"unconfirmed":error!=null||cleanupError!=null?"error":"idle";operationId=null;worker=null;break;
              }}
              attempted=true;await FinalOff();
            }
        }
    }
    public Task StartAsync(CancellationToken ct)=>Task.CompletedTask;
    public async Task StopAsync(CancellationToken ct){Task? t;lock(sync){closing=true;t=worker;if(t!=null)Cancel("shutdown");}if(t!=null)await t.WaitAsync(ct);}
}
