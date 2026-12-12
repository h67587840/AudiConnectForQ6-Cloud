namespace AudiConnect;

// Opt-in background collection: one existing read operation per interval, no wake-up or control.
public sealed class TripCollectionService(VehicleCoordinator coordinator, TokenVault vault, IConfiguration config) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var minutes=config.GetValue<int>("Audi:TripCollectionIntervalMinutes",0);
        if(minutes<15||minutes>1440)return; // disabled or out of range
        var interval=TimeSpan.FromMinutes(minutes);
        using var timer=new PeriodicTimer(interval);
        while(await timer.WaitForNextTickAsync(stoppingToken)){
            try{
                if(config["Audi:Mode"]!="Simulation"&&!await vault.CanRead(stoppingToken))continue;
                coordinator.TryScheduledRead(interval);
            }catch(OperationCanceledException) when(stoppingToken.IsCancellationRequested){break;}
            catch{ /* Skip this interval. Never retry or send control commands. */ }
        }
    }
}
