namespace AudiConnect;

// Delays are between completed HTTP rounds, not absolute wall-clock promises.
// Keep the caller's existing cancellation deadline and never replay a write.
public static class CommandPolling
{
    public const int MaxPolls = 12;
    public const int FastWindowSeconds = 30;
    public static int DelaySeconds(int completedPolls, bool backoff = false)
    {
        int delay = completedPolls switch { <= 0 => 2, 1 => 3, 2 => 5, 3 => 8, 4 => 12, _ => 15 };
        return backoff ? Math.Max(15, delay) : delay;
    }
    // Settings and access only: retain the first physical read and every other
    // round while the correlated request is in progress. All terminal/unknown
    // responses still get a fresh vehicle check (unless rate limited).
    public static bool ReadVehicle(string cloud, int poll) => cloud != "in_progress" || poll % 2 == 1;
}
