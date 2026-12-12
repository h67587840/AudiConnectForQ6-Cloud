using AudiConnect;
using System.Text.Json.Nodes;
using System.Net;
using System.Text;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.DataProtection;
var count=0;
void Check(bool test,string name){if(!test)throw new Exception("FAILED: "+name);Console.WriteLine("PASS: "+name);count++;}
void Reject(Action a,string name){try{a();}catch(AudiException){Check(true,name);return;}throw new Exception("FAILED: "+name);}
Check(Enumerable.Range(0,7).Select(i=>CommandPolling.DelaySeconds(i)).SequenceEqual(new[]{2,3,5,8,12,15,15}),"adaptive polling delays");
Check(CommandPolling.DelaySeconds(0,true)==15&&CommandPolling.DelaySeconds(3,true)==15,"rate limit delay floor");
Check(CommandPolling.ReadVehicle("in_progress",1)&&!CommandPolling.ReadVehicle("in_progress",2)&&CommandPolling.ReadVehicle("successful",2)&&CommandPolling.ReadVehicle("unrecognized",2),"targeted reads while pending, always confirm terminal or unknown");
var pfNow=DateTimeOffset.UtcNow;
var pfOff=new Observation("off",pfNow,80,pfNow,0,"off",pfNow);
Check(ClimateCommands.Preflight(pfOff,"stop",pfNow)=="already_off","preflight OFF plus STOP is no-op");
Check(ClimateCommands.Preflight(pfOff with{State="on"},"start",pfNow)=="already_on","preflight ON plus START is no-op");
Check(ClimateCommands.Preflight(pfOff,"start",pfNow)=="proceed","preflight OFF plus START proceeds");
Check(ClimateCommands.Preflight(pfOff with{State="on"},"stop",pfNow)=="proceed","preflight ON plus STOP proceeds");
Reject(()=>ClimateCommands.Preflight(pfOff with{CapturedAt=pfNow.AddMinutes(-4)},"start",pfNow),"stale state cannot authorize start");
Reject(()=>ClimateCommands.Preflight(pfOff with{State="unknown"},"stop",pfNow),"unknown state cannot authorize stop");
Reject(()=>ClimateCommands.Preflight(pfOff,"stop",pfNow,pfNow.AddSeconds(1)),"regressed timestamp cannot authorize stop");
// V7.4.5: ReStart requires a new usable timer; cloud-only acknowledgement is not success.
var restartSent=pfNow.AddSeconds(-100);
var restartBefore=pfOff with{State="on",CapturedAt=restartSent.AddSeconds(-29),RemainingMinutes=15};
var restartSame=restartBefore with{CapturedAt=restartSent.AddSeconds(91),RemainingMinutes=13};
var restartUnchanged=ClimateCommands.ConfirmRestart(restartSame,restartBefore,restartSent,null,pfNow);
Check(!restartUnchanged.Confirmed&&restartUnchanged.Reason=="timer_extension_not_confirmed","restart newer sample with unchanged expiry is not success");
Check(ClimateCommands.RestartReadComplete("successful",restartUnchanged)&&!ClimateCommands.RestartReadComplete("accepted",restartUnchanged),"restart stops polling early only with cloud success and usable new timer");
var restartExtended=ClimateCommands.ConfirmRestart(restartSame with{RemainingMinutes=30},restartBefore,restartSent,null,pfNow);
Check(restartExtended.Confirmed&&!ClimateCommands.RestartReadComplete("successful",restartExtended),"restart extended expiry confirms successfully");
var restartCached=ClimateCommands.ConfirmRestart(restartBefore,restartBefore,restartSent,null,pfNow);
Check(!restartCached.Confirmed&&!ClimateCommands.RestartReadComplete("successful",restartCached),"restart rejects cached sample");
var restartMissing=ClimateCommands.ConfirmRestart(restartSame with{RemainingMinutes=null},restartBefore,restartSent,null,pfNow);
Check(!restartMissing.Confirmed&&!ClimateCommands.RestartReadComplete("successful",restartMissing),"restart missing timer cannot finish early");
var restartOff=ClimateCommands.ConfirmRestart(restartSame with{State="off",RemainingMinutes=0},restartBefore,restartSent,null,pfNow);
Check(!restartOff.Confirmed&&!ClimateCommands.RestartReadComplete("successful",restartOff),"restart OFF is not a valid active timer");
Check(!ClimateCommands.ConfirmRestart(restartSame with{RemainingMinutes=14},restartBefore,restartSent,null,pfNow).Confirmed,"restart preserves one-minute rounding margin");
Check(ClimateCommands.RestartMaxPolls==8&&5+Enumerable.Range(1,7).Sum(ClimateCommands.RestartNextDelay)==105&&ClimateCommands.RestartConfirmationSeconds==110,"restart sparse schedule fits deadline");
// V7.4.7: each ReStart leg needs a new physical transition, not just an accepted request.
var stopSent=pfNow.AddSeconds(-50);var stopBefore=restartBefore with{CapturedAt=stopSent.AddSeconds(-2)};
var stopSample=pfOff with{CapturedAt=stopSent.AddSeconds(2)};
Check(ClimateCommands.ConfirmRestartLeg(stopSample,"off",stopBefore,stopSent,null,pfNow).Confirmed,"restart confirms new OFF");
Check(!ClimateCommands.ConfirmRestartLeg(stopSample with{CapturedAt=stopSent.AddSeconds(-1)},"off",stopBefore,stopSent,null,pfNow).Confirmed,"restart rejects cached OFF");
Check(!ClimateCommands.ConfirmRestartLeg(stopSample with{State="on"},"off",stopBefore,stopSent,null,pfNow).Confirmed,"restart rejects ON as STOP confirmation");
var newStartSent=stopSent.AddSeconds(5);var newOn=pfOff with{State="on",CapturedAt=newStartSent.AddSeconds(2),RemainingMinutes=30};
Check(ClimateCommands.ConfirmRestartLeg(newOn,"on",stopSample,newStartSent,stopSample.CapturedAt,pfNow).Confirmed,"restart confirms new ON timer");
Check(!ClimateCommands.ConfirmRestartLeg(newOn with{RemainingMinutes=0},"on",stopSample,newStartSent,stopSample.CapturedAt,pfNow).Confirmed,"restart rejects expired timer");
Check(!ClimateCommands.ConfirmRestartLeg(newOn with{RemainingMinutes=null},"on",stopSample,newStartSent,stopSample.CapturedAt,pfNow).Confirmed,"restart requires reported timer");
// V7.3.1: fresh, relevant telemetry is required after a wake, not just a cloud acknowledgement.
var sentWake=pfNow.AddSeconds(-10);var olderWake=pfNow.AddMinutes(-5);
Check(WakeEvidence.Climate(pfOff,sentWake,olderWake,null,pfNow),"wake accepts new climate sample");
Check(!WakeEvidence.Climate(pfOff with{CapturedAt=olderWake},sentWake,olderWake,null,pfNow),"wake rejects cached climate sample");
Check(!WakeEvidence.Climate(pfOff with{State="unknown"},sentWake,olderWake,null,pfNow),"wake rejects battery-only update");
Check(!WakeEvidence.Climate(pfOff,sentWake,olderWake,pfNow.AddSeconds(1),pfNow),"wake preserves watermark");
Check(WakeEvidence.AccessReady("locked",pfNow,pfNow)&&!WakeEvidence.AccessReady("locked",olderWake,pfNow)&&!WakeEvidence.AccessReady("unknown",pfNow,pfNow),"access needs known fresh door state");
Check(!WakeEvidence.NewStamp(sentWake,sentWake,olderWake,pfNow)&&WakeEvidence.NewStamp(pfNow,sentWake,olderWake,pfNow),"wake requires post-request timestamp");
// V7.5.7: local wake cooldown only suppresses another wake POST.
Check(WakeEvidence.ClimateReadyAfterCooldown(pfOff,null,pfNow),"cooldown accepts fresh OFF");
Check(WakeEvidence.ClimateReadyAfterCooldown(pfOff with{State="on"},null,pfNow),"cooldown accepts fresh ON");
Check(!WakeEvidence.ClimateReadyAfterCooldown(pfOff with{State="unknown"},null,pfNow),"cooldown rejects unknown climate");
Check(!WakeEvidence.ClimateReadyAfterCooldown(pfOff with{CapturedAt=olderWake},null,pfNow),"cooldown rejects stale climate");
Check(!WakeEvidence.ClimateReadyAfterCooldown(pfOff with{CapturedAt=null},null,pfNow),"cooldown rejects missing timestamp");
Check(!WakeEvidence.ClimateReadyAfterCooldown(pfOff with{CapturedAt=pfNow.AddSeconds(1)},null,pfNow),"cooldown rejects future timestamp");
Check(!WakeEvidence.ClimateReadyAfterCooldown(pfOff,pfNow.AddSeconds(1),pfNow),"cooldown preserves watermark");
int cooldownReads=0;
var cooldownSample=await WakeEvidence.RecheckAfterCooldown(_=>Task.FromResult(++cooldownReads==1?pfOff with{CapturedAt=olderWake}:pfOff),o=>WakeEvidence.ClimateReadyAfterCooldown(o,null,pfNow),CancellationToken.None,delay:(_,_)=>Task.CompletedTask);
Check(cooldownReads==2&&ClimateCommands.ManualPreflight(cooldownSample,"start",pfNow,null,false)=="proceed","cooldown waits for fresh sample and permits normal START");
Check(ClimateCommands.ManualPreflight(cooldownSample,"stop",pfNow,null,false)=="already_off","cooldown preserves no-op STOP");
cooldownReads=0;
try{await WakeEvidence.RecheckAfterCooldown(_=>{cooldownReads++;return Task.FromResult(pfOff with{State="unknown"});},o=>WakeEvidence.ClimateReadyAfterCooldown(o,null,pfNow),CancellationToken.None,delay:(_,_)=>Task.CompletedTask);throw new Exception("unexpected cooldown success");}
catch(AudiException e){Check(e.Code=="wake_cooldown_status_unavailable"&&cooldownReads==3,"cooldown stops after three invalid reads");}
using(var cancelledCooldown=new CancellationTokenSource()){
    cancelledCooldown.Cancel();cooldownReads=0;
    try{await WakeEvidence.RecheckAfterCooldown(_=>{cooldownReads++;return Task.FromResult(pfOff);},_=>true,cancelledCooldown.Token);throw new Exception("unexpected cooldown success");}
    catch(OperationCanceledException){Check(cooldownReads==0,"cancelled cooldown cannot read or proceed");}
}
// V7.3.4: cloud-only wake can authorize an explicit manual climate attempt, but is not a physical confirmation.
var staleOff=pfOff with{CapturedAt=olderWake};
var staleOn=staleOff with{State="on"};
Check(WakeEvidence.ClimateReadAfterCloudSuccess(staleOff,null,pfNow),"cloud-only wake accepts readable stale OFF");
Check(!WakeEvidence.ClimateReadAfterCloudSuccess(staleOff with{State="unknown"},null,pfNow),"cloud-only wake rejects unknown climate");
Check(!WakeEvidence.ClimateReadAfterCloudSuccess(staleOff with{CapturedAt=null},null,pfNow),"cloud-only wake rejects missing timestamp");
Check(!WakeEvidence.ClimateReadAfterCloudSuccess(staleOff with{CapturedAt=pfNow.AddSeconds(1)},null,pfNow),"cloud-only wake rejects future timestamp");
Check(!WakeEvidence.ClimateReadAfterCloudSuccess(staleOff,pfNow,pfNow),"cloud-only wake rejects regressed timestamp");
Check(ClimateCommands.ManualPreflight(staleOff,"start",pfNow,null,true)=="proceed_stale","cloud-only wake permits explicit START");
Check(ClimateCommands.ManualPreflight(staleOn,"stop",pfNow,null,true)=="proceed_stale","cloud-only wake permits explicit STOP");
Check(ClimateCommands.ManualPreflight(staleOff,"stop",pfNow,null,true)=="proceed_stale","stale OFF must not claim already stopped");
Check(ClimateCommands.ManualPreflight(staleOn,"start",pfNow,null,true)=="proceed_stale","stale ON must not claim already started");
Check(ClimateCommands.ManualPreflight(pfOff,"stop",pfNow,null,true)=="already_off","fresh OFF remains no-op after cloud wake");
Reject(()=>ClimateCommands.ManualPreflight(staleOff,"start",pfNow,null,false),"without correlated wake success stale START remains blocked");
Reject(()=>ClimateCommands.ManualPreflight(staleOff,"stop",pfNow,pfNow,true),"cloud-only wake cannot bypass watermark");
Check(!ClimateCommands.Confirm(staleOn,"on",sentWake,null,staleOff,pfNow).Confirmed,"cloud-only wake does not relax actual START confirmation");
var bhNow=DateTimeOffset.UtcNow;
var bhEstimate=BatteryHealthEstimator.Estimate(new(80,30,46.5,true),bhNow);
Check(Math.Abs(bhEstimate.CapacityKwh!.Value-93)<.001&&Math.Abs(bhEstimate.SohPct!.Value-98.0)<.1,"battery capacity estimate 80 to 30 percent");
Reject(()=>BatteryHealthEstimator.Estimate(new(80,70,9,true),bhNow),"battery rejects small SOC interval");
Reject(()=>BatteryHealthEstimator.Estimate(new(80,30,46.5,false),bhNow),"battery requires measurement confirmation");
Check(BatteryHealthEstimator.Parse(JsonNode.Parse("""{"batteryHealthState":{"stateOfHealth":{"error":{"code":4112}}}}""")!,bhNow)==null,"battery 4112 is unknown, not 100 percent");
Check(BatteryHealthEstimator.Parse(JsonNode.Parse("""{"batteryHealthState":{"stateOfHealth":{"value":{"ubeIndicator_pct":98.5,"usableBatteryCapacity":93.5}}}}""")!,bhNow) is {SohPct:98.5,CapacityKwh:93.5},"battery valid OEM report");
Check(BatteryHealthEstimator.Parse(JsonNode.Parse("""{"batteryHealthState":{"stateOfHealth":{"value":{"ubeIndicator_pct":0,"usableBatteryCapacity":0}}}}""")!,bhNow)==null,"battery rejects zero sentinel");
Check(BatteryHealthEstimator.Median(new double?[]{90,98,99})==98,"battery median isolates outlier");
Check(AudiProtocol.Challenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")=="E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM","RFC 7636 PKCE");
Check(AudiProtocol.ValidateBase("https://test.bff.cariad.digital")=="https://test.bff.cariad.digital/vehicle/v1","BFF normalization");
foreach(var url in new[]{"http://test.bff.cariad.digital","https://test.bff.cariad.digital.evil.invalid","https://test.bff.cariad.digital:8443","https://test.bff.cariad.digital/?x=1"})Reject(()=>AudiProtocol.ValidateBase(url),"untrusted host rejected");
// OS selection and curl protocol tests: no live Audi calls and no OS-dependent executables.
Check(AudiTransport.SelectCurl("Auto",true)&&!AudiTransport.SelectCurl("Auto",false)&&AudiTransport.SelectCurl("Curl",false)&&!AudiTransport.SelectCurl("Native",true),"transport mode override");
Check(AudiTransport.IsWindows10Client(true,new Version(10,0,19045)),"Windows 10 selects OpenSSL curl");
Check(!AudiTransport.IsWindows10Client(true,new Version(10,0,22000))&&!AudiTransport.IsWindows10Client(true,new Version(10,0,26100)),"Windows 11 selects native HTTP");
Check(!AudiTransport.IsWindows10Client(true,new Version(10,0,20348),true)&&!AudiTransport.IsWindows10Client(false,new Version(10,0,19045)),"Server and Linux use native HTTP");
// Portable curl path resolution, using isolated fixture directories (no executable launched).
var curlFixture=Path.Combine(Path.GetTempPath(),"audi-curl-path-"+Guid.NewGuid().ToString("N"));
try {
    var webRoot=Path.Combine(curlFixture,"AudiConnect.Web"); var appBase=Path.Combine(curlFixture,"publish");
    Directory.CreateDirectory(webRoot); Directory.CreateDirectory(appBase); File.WriteAllText(Path.Combine(curlFixture,"AudiConnect.sln"),"");
    var candidates=OpenSslCurlHandler.LocalCandidates(null,webRoot,appBase).ToArray();
    Check(candidates.SequenceEqual(new[]{Path.Combine(webRoot,"tools","curl","bin","curl.exe"),Path.Combine(appBase,"tools","curl","bin","curl.exe"),Path.Combine(curlFixture,"tools","curl","bin","curl.exe")}),"portable curl lookup from content, publish and solution roots");
    var rel=Path.Combine("custom","curl","bin","curl.exe");
    var driveRoot=Path.Combine(curlFixture,"drive-c");
    var driveCurl=Path.Combine(driveRoot,"tools","curl","bin","curl.exe");
    foreach(var legacy in new string?[]{null,"", "tools/curl/bin/curl.exe", @"tools\curl\bin\curl.exe"})
        Check(OpenSslCurlHandler.LocalCandidates(legacy,webRoot,appBase,driveRoot).SequenceEqual(candidates.Append(driveCurl)),"automatic curl includes C drive fallback, including legacy default");
    Check(OpenSslCurlHandler.LocalCandidates(rel,webRoot,appBase,driveRoot).Single()==Path.Combine(webRoot,rel),"custom relative path does not fall back");
    Check(OpenSslCurlHandler.LocalCandidates(driveCurl,webRoot,appBase,driveRoot).Single()==driveCurl,"explicit C drive path authoritative");
    Check(OpenSslCurlHandler.LocalCandidates(rel,webRoot,appBase).Single()==Path.Combine(webRoot,rel),"explicit relative curl path is content-root relative");
    var absolute=Path.Combine(curlFixture,rel);
    Check(OpenSslCurlHandler.LocalCandidates(absolute,webRoot,appBase).Single()==absolute,"explicit absolute curl path remains authoritative");
} finally {Directory.Delete(curlFixture,true);}
Check(OpenSslCurlHandler.SupportsOpenSsl("curl 8.10.1 libcurl/8.10.1 OpenSSL/3.5.5")&&OpenSslCurlHandler.SupportsOpenSsl("curl 7.88.1 OpenSSL/1.1.1w")&&!OpenSslCurlHandler.SupportsOpenSsl("curl 8.0.0 Schannel")&&!OpenSslCurlHandler.SupportsOpenSsl("curl 7.0.0 OpenSSL/1.0.2"),"TLS 1.3 capable OpenSSL backend only");
Reject(()=>OpenSslCurlHandler.Quote("line1\nline2"),"curl config rejects line injection");
using(var request=new HttpRequestMessage(HttpMethod.Post,AudiProtocol.TokenUrl)){request.Content=new StringContent("grant_type=refresh_token&refresh_token=synthetic%2Btoken",Encoding.UTF8,"application/x-www-form-urlencoded");var config=await OpenSslCurlHandler.BuildConfig(request,default);Check(config.Contains("tlsv1.2")&&config.Contains("proto = \"=https\"")&&config.Contains("data-raw = \"grant_type=refresh_token&refresh_token=synthetic%2Btoken\"")&&!config.Contains("insecure")&&!config.Contains("location"),"curl TLS and OAuth form configuration");}
using(var request=new HttpRequestMessage(HttpMethod.Get,"https://emea.bff.cariad.digital/vehicle/v1/vehicles/test/selectivestatus?jobs=charging")){request.Headers.Authorization=new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer","synthetic-token");var config=await OpenSslCurlHandler.BuildConfig(request,default);Check(config.Contains("tlsv1.3")&&config.Contains("http2")&&config.Contains("Authorization: Bearer synthetic-token"),"vehicle curl TLS 1.3 and bearer configuration");}
using(var response=OpenSslCurlHandler.ParseResponse(Encoding.UTF8.GetBytes("HTTP/1.1 100 Continue\r\n\r\nHTTP/2 207\r\nX-RateLimit-Remaining: 5\r\nContent-Encoding: gzip\r\n\r\n{\"ok\":true}"))){Check((int)response.StatusCode==207&&ApiDiagnostics.Quota(response)["X-RateLimit-Remaining"]=="5"&&await response.Content.ReadAsStringAsync()=="{\"ok\":true}","curl HTTP 207, quota and interim response parsing");}
using(var response=OpenSslCurlHandler.ParseResponse(Encoding.UTF8.GetBytes("HTTP/1.1 401 Unauthorized\r\n\r\n{}")))Check((int)response.StatusCode==401,"curl preserves HTTP error status");
Reject(()=>OpenSslCurlHandler.ParseResponse(Encoding.UTF8.GetBytes("invalid")),"malformed curl HTTP response rejected");
Check(Rules.ValidVin(new string('A',17))&&!Rules.ValidVin(new string('I',17)),"VIN validation");
Reject(()=>Rules.Validate(new CamperSettings(1441,30)),"duration >24h");Reject(()=>Rules.Validate(new CamperSettings(10,101)),"invalid SOC");Rules.Validate(new CamperSettings(1440,null));
var now=DateTimeOffset.UtcNow;var o=new Observation("on",now,30,now,30);
Check(Rules.BatteryIssue(o,30,now)=="battery","SOC equals threshold");Check(Rules.BatteryIssue(o with{BatteryAt=now.AddMinutes(-6)},30,now)=="battery_stale","stale SOC");Check(Rules.BatteryIssue(o with{Battery=null},null,now)==null,"null disables battery gate");Check(!Rules.Fresh(now.AddSeconds(1),now,180),"future timestamps rejected");
// V7.1.2: verify exact target validation and settings preservation without a vehicle.
var tempPayload=JsonNode.Parse("""{"climatisation":{"climatisationSettings":{"value":{"targetTemperature_C":23,"targetTemperature_F":73,"unitInCar":"celsius","climatisationMode":"comfort","climatizationAtUnlock":true,"windowHeatingEnabled":false,"zoneFrontLeftEnabled":true,"zoneFrontRightEnabled":false,"zoneRearLeftEnabled":false,"zoneRearRightEnabled":true,"carCapturedTimestamp":"2026-01-01T00:00:00Z"}}}}""");
var putBody=TemperatureCommands.Build(tempPayload,22.5);
Check(Rules.Num(putBody["targetTemperature"])==22.5&&Rules.Str(putBody["targetTemperatureUnit"])=="celsius"&&!putBody.ContainsKey("carCapturedTimestamp")&&!putBody.ContainsKey("targetTemperature_C"),"temperature canonical PUT payload");
Check((bool)putBody["zoneFrontLeftEnabled"]!&&!(bool)putBody["windowHeatingEnabled"]!&&(bool)putBody["zoneRearRightEnabled"]!&&Rules.Str(putBody["climatisationMode"])=="comfort","temperature preserves returned settings");
var settingsPatch=new ClimateSettingsPatch(Mode:"economy",Unlock:false,FrontRight:true,RearRight:false);
var patchedBody=TemperatureCommands.Build(tempPayload,22.5,"Canonical",settingsPatch);
Check(Rules.Str(patchedBody["climatisationMode"])=="economy"&&!(bool)patchedBody["climatizationAtUnlock"]!&&(bool)patchedBody["zoneFrontRightEnabled"]!&&!(bool)patchedBody["zoneRearRightEnabled"]!&&(bool)patchedBody["zoneFrontLeftEnabled"]!&&!(bool)patchedBody["windowHeatingEnabled"]!,"settings patch preserves untouched fields");
Check(!settingsPatch.Matches(tempPayload),"temperature alone cannot confirm all changes");
var matchedPayload=tempPayload!.DeepClone();var matchedSettings=TemperatureCommands.ReadSettings(matchedPayload)!;foreach(var pair in settingsPatch.Changes())matchedSettings[pair.Key]=pair.Value.DeepClone();
Check(settingsPatch.Matches(matchedPayload),"all selected settings confirmed");
var missingSeat=tempPayload!.DeepClone();TemperatureCommands.ReadSettings(missingSeat)!.Remove("zoneFrontRightEnabled");Reject(()=>TemperatureCommands.Build(missingSeat,22.5,"Canonical",settingsPatch),"unreported setting not invented");
Reject(()=>TemperatureCommands.Build(tempPayload,22.5,"Canonical",new ClimateSettingsPatch(Mode:"invalid")),"invalid mode rejected");
var reportedBody=TemperatureCommands.Build(tempPayload,22.5,"ReportedFields");
Check(Rules.Num(reportedBody["targetTemperature_C"])==22.5&&Rules.Num(reportedBody["targetTemperature_F"])==73&&!reportedBody.ContainsKey("carCapturedTimestamp"),"alternate explicit reported fields mode");
foreach(var invalid in new[]{15.5,30.5,22.25,double.NaN,double.PositiveInfinity})Reject(()=>TemperatureCommands.Build(tempPayload,invalid),"invalid temperature rejected");
Reject(()=>TemperatureCommands.Build(null,22.5),"missing settings rejected");
var unknownPayload=tempPayload!.DeepClone();TemperatureCommands.ReadSettings(unknownPayload)!["unknownSetting"]=true;Reject(()=>TemperatureCommands.Build(unknownPayload,22.5),"unknown settings not overwritten");
var sample=TemperatureCommands.Report(tempPayload)! with{Number=22.5,CapturedAt=now.AddSeconds(-1)};
Check(TemperatureCommands.Confirmed(sample,22.5,now.AddSeconds(-2),now.AddSeconds(-3),now),"fresh matching temperature confirmed");
Check(!TemperatureCommands.Confirmed(sample,22.5,now,now.AddSeconds(-3),now)&&!TemperatureCommands.Confirmed(sample,23,now.AddSeconds(-2),now.AddSeconds(-3),now),"old or mismatching temperature not confirmed");
var temperatureUrl="https://emea.bff.cariad.digital/vehicle/v1/vehicles/"+new string('A',17)+"/climatisation/settings";
using(var request=new HttpRequestMessage(HttpMethod.Put,temperatureUrl)){request.Content=new StringContent(putBody.ToJsonString(),Encoding.UTF8,"application/json");var curl=await OpenSslCurlHandler.BuildConfig(request,default);Check(curl.Contains("request = \"PUT\"")&&curl.Contains("data-raw")&&curl.Contains("tlsv1.3"),"curl temperature PUT uses TLS 1.3 and JSON");}
using(var http=new AudiProtocol(new TemperatureTestHandler())){
 var result=await http.Send("PUT",temperatureUrl,token:"synthetic-token",json:putBody);Check(result.Status==204,"native HTTP temperature PUT accepted");
 try{await http.Send("PUT",temperatureUrl.Replace("/settings","/start"),token:"synthetic-token",json:putBody);throw new Exception("FAILED: PUT path restriction");}catch(AudiException e){Check(e.Code=="invalid_request","PUT restricted to climate settings");}
}
var accessUrl="https://emea.bff.cariad.digital/vehicle/v1/vehicles/"+new string('A',17)+"/access/lock";
using(var accessProtocol=new AudiProtocol(new AccessTestHandler())){
 var syntheticPin=new JsonObject{["spin"]="0123"};
 Check((await accessProtocol.Send("POST",accessUrl,token:"synthetic-token",json:syntheticPin)).Status==204,"synthetic access POST accepts empty acknowledgement");
 try{await accessProtocol.Send("POST",temperatureUrl,token:"synthetic-token",json:syntheticPin);throw new Exception("FAILED: PIN path restriction");}catch(AudiException e){Check(e.Code=="invalid_request","PIN restricted to access routes");}
}
var raw=JsonNode.Parse("""{"climatisation":{"climatisationStatus":{"value":{"climatisationState":"heating","remainingClimatisationTime_min":30,"carCapturedTimestamp":"2026-01-01T00:00:00Z"}}},"charging":{"batteryStatus":{"value":{"currentSOC_pct":80,"carCapturedTimestamp":"2026-01-01T00:00:01Z"}}},"fuelStatus":{"rangeStatus":{"value":{"carCapturedTimestamp":"2026-01-01T00:00:02Z","primaryEngine":{"type":"gasoline","currentSOC_pct":99}}}}}""");
var parsed=Rules.Parse(raw);Check(parsed.State=="on"&&parsed.Battery==80&&parsed.RemainingMinutes==30&&parsed.BatteryAt>parsed.CapturedAt,"SOC uses own timestamp and electric engine only");Check(Rules.Parse(JsonNode.Parse("""{"charging":{"batteryStatus":{"value":{"currentSOC_pct":80}}}}""")).Battery==null,"missing timestamp never fresh");
var conflict=JsonNode.Parse("""{"charging":{"batteryStatus":{"value":{"currentSOC_pct":80,"carCapturedTimestamp":"2026-01-01T00:00:01Z"}}},"measurements":{"fuelLevelStatus":{"value":{"currentSOC_pct":20,"carCapturedTimestamp":"2026-01-01T00:00:01Z"}}}}""");
Check(Rules.Parse(conflict).Battery==null,"conflicting same-time SOC fails closed");
var path=Path.Combine(Path.GetTempPath(),"audi-test-"+Guid.NewGuid().ToString("N"));
try{
 using var data=new PrivateData(path);using(var ledger=new Ledger(data)){var r=ledger.Begin("request_001","camper",new {total=120});Check(r.New,"operation inserted");Check(!ledger.Begin("request_001","camper",new {total=120}).New,"request dedupe");Reject(()=>ledger.Begin("request_001","camper",new {total=60}),"request conflict");}
 using(var ledger=new Ledger(data)){Check(ledger.Recovery&&ledger.Find("request_001")?.State=="outcome_unknown","restart fail closed, no replay");ledger.SetRecovery(false);}
 // V7.4.6: persisted history distinguishes completed verification without extension
 // from unresolved transport outcomes and unrelated climate recovery.
 using(var ledger=new Ledger(data)){
  ledger.Begin("restart_legacy_01","restart",new{confirmedParked=true});ledger.Finish("restart_legacy_01","outcome_unknown","restart_timer_not_extended");
  ledger.Begin("restart_blocked_01","restart",new{confirmedParked=true});ledger.Finish("restart_blocked_01","failed","confirm_stop_before_retry");
  Check(ledger.LastClimateOperation() is {Id:"restart_legacy_01",Error:"restart_timer_not_extended"},"legacy recovery ignores rejected retry only");
  ledger.Begin("restart_timeout_01","restart",new{confirmedParked=true});ledger.Finish("restart_timeout_01","outcome_unknown","vehicle_confirmation_timeout");
  Check(ledger.LastClimateOperation()?.Id=="restart_timeout_01","ambiguous restart supersedes resolved legacy result");
  ledger.Begin("stop_uncertain_01","stop",new{});ledger.Finish("stop_uncertain_01","outcome_unknown","stop_unconfirmed");
  Check(ledger.LastClimateOperation()?.Command=="stop","other climate operation protects its recovery flag");
 }
 // Trip history: stable vehicle timestamp, partial enrichment, dedupe, separate long memory, retention and reset.
 using(var ledger=new Ledger(data)){
  var tripAt=now.AddHours(-1);var observation=new Observation("off",now,80,now,0);
  FieldValue F(string kind,string key,double value,DateTimeOffset? at)=>new(kind+"_"+key,"/synthetic/"+key,kind,key,value.ToString(),value,at,"ok");
  Snapshot S(params FieldValue[] f)=>new(now,observation,f.ToList(),true,Array.Empty<string>());
  var first=S(F("trip_short","distance",20,tripAt),F("trip_long","distance",100,tripAt));
  ledger.Save(first);ledger.Save(first);ledger.Save(S(F("trip_short","distance",20,tripAt),F("trip_short","total_energy",4,tripAt)));
  var r=ledger.Trips(now.AddDays(-1),now.AddDays(1)).Records;Check(r.Count==2,"trip memory dedupe and separate long memory");Check(r.Single(x=>x.Kind=="trip_short").EnergyKwh==4,"partial trip enriched");
  ledger.Save(S(F("trip_short","distance",30,tripAt)));Check(ledger.Trips(now.AddDays(-1),now.AddDays(1)).Records.Single(x=>x.Kind=="trip_short").Conflict,"conflicting trip excluded by UI");
  ledger.Save(S(F("trip_short","distance",99,null)));ledger.Save(S(F("trip_short","distance",99,now.AddHours(1))));for(int i=0;i<20;i++)ledger.Save(S());
  Check(ledger.History().Count==16&&ledger.Trips(now.AddDays(-1),now.AddDays(1)).Records.Count==2,"trip retention independent of snapshots; missing and future excluded");
 }
 using(var ledger=new Ledger(data)){Check(ledger.Trips(now.AddDays(-1),now.AddDays(1)).Records.Count==2,"trip history survives restart");ledger.Reset();Check(ledger.Trips(now.AddDays(-1),now.AddDays(1)).Records.Count==0,"reset clears private trip history");}
 // Camper history is independently durable, idempotent, and conservative about energy.
 using(var ledger=new Ledger(data)){
  var record=new CamperRecord("camp_test_1",now.AddHours(-2),94.9,1.2,State:"running",StartedAt:now.AddHours(-2),StartSoc:50,StartSocAt:now.AddHours(-2));
  ledger.SaveCamper(record);ledger.SaveCamper(record with{State="completed",EndedAt=now,EndSoc=45,EndSocAt=now,StopConfirmed=true,Cycles=4});
  var row=ledger.CamperHistory().Single();Check(row.NetEnergyKwh is double net&&Math.Abs(net-4.745)<1e-8,"camper SOC energy formula and upsert");Check(row.ModelEnergyKwh is double model&&Math.Abs(model-2.4)<1e-8,"camper power model");
  Check((row with{EndSocAt=row.StartSocAt}).NetEnergyKwh==null,"same timestamp not a new SOC reading");Check((row with{StopConfirmed=false}).NetEnergyKwh==null,"unconfirmed stop no energy");Check((row with{EndSoc=55}).NetEnergyKwh<0,"SOC gain is negative net use");
  ledger.SaveCamper(new CamperRecord("camp_test_2",now,94.9,1.2));
 }
 using(var ledger=new Ledger(data)){var records=ledger.CamperHistory();Check(records.Count==2&&records[0].State=="interrupted"&&records[1].State=="completed","camper restart retains records and marks interruption");ledger.Reset();Check(ledger.CamperHistory().Count==0,"reset clears camper history");}
 var registryPath=Path.Combine(AppContext.BaseDirectory,"vehicle-fields.json");if(!File.Exists(registryPath))registryPath=Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,"../../../../AudiConnect.Web/Services/vehicle-fields.json"));var fields=new FieldRegistry(registryPath);
 var selected=fields.Project(new(){["selectivestatus"]=raw!});Check(selected.First(f=>f.Id=="battery").Number==80,"field allowlist excludes gasoline");
 var cfg=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{{"Audi:Mode","Simulation"},{"Audi:SimulationCycleMinutes","0.5"}}).Build();var sim=new SimulatedBackend(cfg,fields);await sim.Command("start",()=>{},default);Check((await sim.Read(default)).State=="on","simulation START");await sim.Command("stop",()=>{},default);Check((await sim.Read(default)).State=="off","simulation STOP");
 var marketHandler=new FakeHandler();using var transport=new AudiProtocol(marketHandler);var profile=await transport.Discover();Check(profile.BaseUrl=="https://test.bff.cariad.digital/vehicle/v1","TW discovery mocked");var dp=DataProtectionProvider.Create(new DirectoryInfo(Path.Combine(path,"keys")));var vault=new TokenVault(transport,dp,data);await vault.Exchange(profile,"synthetic-code","synthetic-verifier",default);Check((await vault.Get(default)).Access=="synthetic-access","encrypted token exchange mocked");var marketGets=marketHandler.MarketGets;await vault.Get(default);await vault.Get(default);Check(marketHandler.MarketGets==marketGets,"market profile reused across operations");
 // V7.1.4: local demo marker and authorization-bound Windows DPAPI storage.
 var pins=new AccessPinSettings(data);Check(!pins.DemoConfigured,"no default demo PIN");Reject(()=>pins.SaveDemo("0000"),"wrong demo PIN rejected");pins.SaveDemo("1234");Check(pins.DemoConfigured&&new AccessPinSettings(data).DemoConfigured,"demo setup survives service instance");pins.ClearDemo();Check(!pins.DemoConfigured,"demo setup removable");
 Check(AccessPinSettings.ValidPin("0123")&&!AccessPinSettings.ValidPin("１２３４")&&!AccessPinSettings.ValidPin("12345"),"ASCII PIN validation");
 var binding=await vault.AccessPinBinding(true,default);Check(binding!=null&&binding==await vault.AccessPinBinding(false,default),"stable local authorization binding");
 if(OperatingSystem.IsWindows()){
  pins.SaveLive("0123",binding!);Check(pins.LiveConfigured(binding)&&!pins.LiveConfigured("different_binding"),"Windows DPAPI credential bound to local authorization");
  Check(!File.ReadAllText(Path.Combine(data.Path,"access-pin.dpapi")).Equals("0123"),"no plaintext credential file");Check(pins.ReadLive(binding)=="0123","DPAPI read only with matching binding");Reject(()=>pins.ReadLive("wrong_binding"),"wrong binding cannot read PIN");
 }else Reject(()=>pins.SaveLive("0123",binding!),"live PIN storage unsupported outside Windows");
 await vault.Exchange(profile,"synthetic-code","synthetic-verifier",default);Check(await vault.AccessPinBinding(false,default)==null&&!File.Exists(Path.Combine(data.Path,"access-pin.dpapi")),"new authorization clears previous PIN");await vault.Get(default);Check(marketHandler.MarketGets==marketGets+2,"new login invalidates market profile");
 using(var throttle=new AudiProtocol(new ThrottleTestHandler())){
  var url="https://test.bff.cariad.digital/vehicle/v1/vehicles/AAAAAAAAAAAAAAAAA/pendingrequests";
  Check((await throttle.Send("GET",url,token:"synthetic-token")).Status==429,"429 response retained");
  bool guardCalled=false;
  try{await throttle.Send("POST","https://test.bff.cariad.digital/vehicle/v1/vehicles/AAAAAAAAAAAAAAAAA/climatisation/start",token:"synthetic-token",guard:()=>guardCalled=true);throw new Exception("expected cooldown");}
  catch(AudiException e){Check(e.HttpStatus==429&&!guardCalled,"Retry-After blocks write before send guard; no replay");}
 }

 var id=new VehicleIdentity(data,dp);id.Set(new string('A',17));
 // Exercise the real LiveBackend/AudiProtocol guard against an offline transport.
 var wakeHandler=new CooldownTestHandler();
 using(var wakeProtocol=new AudiProtocol(wakeHandler)){
  var wakeCfg=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{{"Audi:EnableLiveControls","true"}}).Build();
  var live=new LiveBackend(wakeProtocol,vault,id,fields,wakeCfg);
  await live.Command("refresh",()=>{},CancellationToken.None);
  var stages=new List<string>();
  var reused=await live.WakeForClimate(DateTimeOffset.UtcNow.AddMinutes(-5),null,CancellationToken.None,v=>stages.Add(v.Result));
  Check(wakeHandler.WakePosts==1&&wakeHandler.StatusGets==1,"cooldown suppresses duplicate wake POST in LiveBackend");
  Check(!reused.CloudOnly&&reused.Sample.State=="off"&&stages.Contains("wake_cooldown_rechecking"),"cooldown returns fresh GET evidence not cloud-only permission");
 }
 using(var ledger=new Ledger(data)){var coord=new VehicleCoordinator(sim,ledger,id,vault,cfg);var op=coord.Submit("start",new("start_001"));await Wait(ledger,op.Id);Check(ledger.Find(op.Id)?.State=="succeeded","coordinator confirms ON");Check(ledger.History().First().Observation.State=="on","manual START saves refreshed vehicle snapshot");var stop=coord.Submit("stop",new("stop_0001"));await Wait(ledger,stop.Id);Check(ledger.Find(stop.Id)?.State=="succeeded","coordinator confirms OFF");Check(ledger.History().First().Observation.State=="off","manual STOP saves refreshed vehicle snapshot");var temp=coord.Submit("temperature",new("temp_0001",TargetTemperatureC:22.5));await Wait(ledger,temp.Id);Check(ledger.Find(temp.Id)?.State=="succeeded"&&ledger.History().First().Fields.Single(f=>f.Id=="climate_target").Number==22.5&&(await sim.Read(default)).State=="off","coordinator temperature saves confirmed value without starting climate");Check(coord.Submit("temperature",new("temp_0001",TargetTemperatureC:22.5)).State=="succeeded","temperature request ID deduplicated");var settingStatus=System.Text.Json.JsonSerializer.SerializeToElement(coord.Status(),new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web)).GetProperty("temperatureCommand");Check(settingStatus.GetProperty("operationId").GetString()==temp.Id&&settingStatus.GetProperty("refreshState").GetString()=="saved"&&settingStatus.GetProperty("result").GetString()=="vehicle_confirmed","confirmed standalone settings report correlated full refresh");Reject(()=>coord.Submit("unlock",new("door_no_confirm")),"simulation lock requires explicit confirmation");
 ledger.SetRecovery(true);var recoveryTemp=coord.Submit("temperature",new("temp_recovery_001",TargetTemperatureC:24));await Wait(ledger,recoveryTemp.Id);Check(ledger.Find(recoveryTemp.Id)?.State=="succeeded"&&ledger.Recovery&&(await sim.Read(default)).State=="off","temperature independent of climate recovery, preserves flag and does not start climate");ledger.SetRecovery(false);
 var combined=coord.Submit("start",new("combined_001",TargetTemperatureC:25));await Wait(ledger,combined.Id);Check(ledger.Find(combined.Id)?.State=="succeeded"&&(await sim.Read(default)).State=="on"&&(await sim.ReadFull(default)).Fields.Single(f=>f.Id=="climate_target").Number==25,"combined start sets temperature then starts");var beforeDup=await sim.Read(default);var dup=coord.Submit("start",new("dup_start_001",TargetTemperatureC:29));await Wait(ledger,dup.Id);Check(ledger.Find(dup.Id) is {State:"succeeded",Result:"already_on",Error:null}&&(await sim.Read(default)).CapturedAt==beforeDup.CapturedAt&&(await sim.ReadFull(default)).Fields.Single(f=>f.Id=="climate_target").Number==25,"already ON: no temperature write and no duplicate start");Check(coord.Submit("start",new("dup_start_001",TargetTemperatureC:29)).Result=="already_on","no-op result survives request deduplication");var combinedStop=coord.Submit("stop",new("combined_stop"));await Wait(ledger,combinedStop.Id);Check(ledger.Find(combinedStop.Id)?.State=="succeeded","combined start stops normally");
 var beforeStopDup=await sim.Read(default);var stopDup=coord.Submit("stop",new("dup_stop_001"));await Wait(ledger,stopDup.Id);Check(ledger.Find(stopDup.Id) is {State:"succeeded",Result:"already_off",Error:null}&&(await sim.Read(default)).CapturedAt==beforeStopDup.CapturedAt,"already OFF: no duplicate stop");
 var unlock=coord.Submit("unlock",new("unlock_001",ConfirmedParked:true));await Wait(ledger,unlock.Id);Check(ledger.Find(unlock.Id)?.State=="succeeded"&&ledger.History().First().Fields.Single(f=>f.Id=="door_lock").Display=="未上鎖","simulation unlock saved and confirmed");
 Check(coord.Submit("unlock",new("unlock_001",ConfirmedParked:true)).State=="succeeded","simulation lock deduplicated");
 var lockOp=coord.Submit("lock",new("lock_0001",ConfirmedParked:true));await Wait(ledger,lockOp.Id);Check(ledger.Find(lockOp.Id)?.State=="succeeded"&&ledger.History().First().Fields.Single(f=>f.Id=="door_lock").Display=="已上鎖","simulation relock saved and confirmed");
 sim.SetDrive("on");var blockedLock=coord.Submit("unlock",new("door_running",ConfirmedParked:true));await Wait(ledger,blockedLock.Id);Check(ledger.Find(blockedLock.Id)?.State=="failed"&&(await sim.ReadFull(default)).Fields.Single(f=>f.Id=="door_lock").Display=="已上鎖","simulation door command rejected while driving");
 var liveCfg=new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string,string?>{{"Audi:Mode","Live"},{"Audi:EnableLiveControls","true"}}).Build();var liveCoord=new VehicleCoordinator(sim,ledger,id,vault,liveCfg);Reject(()=>liveCoord.Submit("unlock",new("live_denied",ConfirmedParked:true)),"live lock fails closed even when general controls enabled");
 await coord.StopAsync(default);}
}finally{Directory.Delete(path,true);}
Console.WriteLine($"{count} offline assertions passed; no Audi calls.");
static async Task Wait(Ledger ledger,string id){for(int i=0;i<100;i++){if(ledger.Find(id)?.State!="running")return;await Task.Delay(100);}throw new Exception("offline operation timed out");}
sealed class FakeHandler:HttpMessageHandler{
 public int MarketGets;
 protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage req,CancellationToken ct){var url=req.RequestUri!.AbsoluteUri;if(url.Contains("content.app.my.audi.com"))MarketGets++;string body=url.EndsWith("/markets")?"""{"countries":{"countrySpecifications":{"TW":{"defaultLanguage":"zh"}}}}""":url.Contains("/market/TW/zh?")?"""{"connectedVehicleVehicleServiceBaseURLProduction":"https://test.bff.cariad.digital"}""":url==AudiProtocol.TokenUrl?"""{"access_token":"synthetic-access","refresh_token":"synthetic-refresh","expires_in":3600}""":throw new Exception("unexpected synthetic endpoint");return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=new StringContent(body,Encoding.UTF8,"application/json")});}
}

sealed class TemperatureTestHandler:HttpMessageHandler{
 protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage req,CancellationToken ct){
  if(req.Method!=HttpMethod.Put||!req.RequestUri!.AbsolutePath.EndsWith("/climatisation/settings")||req.Headers.Authorization?.Parameter!="synthetic-token")throw new Exception("unexpected test request");
  var body=JsonNode.Parse(await req.Content!.ReadAsStringAsync(ct));if(Rules.Num(Rules.At(body,"targetTemperature"))!=22.5)throw new Exception("unexpected test payload");
  return new HttpResponseMessage(HttpStatusCode.NoContent);
 }
}

sealed class AccessTestHandler:HttpMessageHandler{
 protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage req,CancellationToken ct){
  if(req.Method!=HttpMethod.Post||!req.RequestUri!.AbsolutePath.EndsWith("/access/lock")||req.Headers.Authorization?.Parameter!="synthetic-token")throw new Exception("unexpected synthetic request");
  var body=JsonNode.Parse(await req.Content!.ReadAsStringAsync(ct));if(Rules.Str(Rules.At(body,"spin"))!="0123")throw new Exception("unexpected synthetic PIN");
  return new HttpResponseMessage(HttpStatusCode.NoContent);
 }
}

sealed class CooldownTestHandler:HttpMessageHandler{
 public int WakePosts,StatusGets;
 protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,CancellationToken ct){
  ct.ThrowIfCancellationRequested();
  string path=request.RequestUri!.AbsolutePath;JsonObject body;
  if(request.Method==HttpMethod.Post&&path.EndsWith("/vehiclewakeup")){WakePosts++;body=new JsonObject();}
  else if(request.Method==HttpMethod.Get&&path.EndsWith("/selectivestatus")){
   StatusGets++;
   body=new JsonObject{["climatisation"]=new JsonObject{["climatisationStatus"]=new JsonObject{["value"]=new JsonObject{["climatisationState"]="off",["carCapturedTimestamp"]=DateTimeOffset.UtcNow.AddSeconds(-1).ToString("O"),["remainingClimatisationTime_min"]=0}}}};
  }else throw new Exception("unexpected offline wake endpoint");
  return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=new StringContent(body.ToJsonString(),Encoding.UTF8,"application/json")});
 }
}

sealed class ThrottleTestHandler:HttpMessageHandler{
 int count;
 protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,CancellationToken ct){
  if(++count!=1)throw new Exception("unexpected replay");
  var response=new HttpResponseMessage(HttpStatusCode.TooManyRequests){Content=new StringContent("{}")};
  response.Headers.RetryAfter=new System.Net.Http.Headers.RetryConditionHeaderValue(TimeSpan.FromSeconds(60));
  return Task.FromResult(response);
 }
}
