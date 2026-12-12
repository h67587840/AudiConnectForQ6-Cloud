using System.Threading;

namespace AudiConnect.Launcher;

internal static class Program
{
    [STAThread]
    private static void Main(string[] args)
    {
        ApplicationConfiguration.Initialize();
        // Per Windows session. The Web host's fixed loopback port and private-data lock
        // remain the authoritative checks across sessions and standalone Web instances.
        using var activation = new EventWaitHandle(false, EventResetMode.AutoReset, @"Local\AudiConnect.Launcher.Activate.v1");
        using var mutex = new Mutex(false, @"Local\AudiConnect.Launcher.Instance.v1");
        bool owns;
        try { owns = mutex.WaitOne(0); }
        catch (AbandonedMutexException) { owns = true; }
        if (!owns) { activation.Set(); return; }
        try { using var form = new LauncherForm(activation, args.Contains("--simulation", StringComparer.OrdinalIgnoreCase)); Application.Run(form); }
        finally { mutex.ReleaseMutex(); }
    }
}
