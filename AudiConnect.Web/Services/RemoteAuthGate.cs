using Microsoft.AspNetCore.DataProtection;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace AudiConnect;

public sealed class RemoteAuthGate
{
    public const string CookieName = "__Host-audi_gate";
    public const string CsrfCookieName = "__Host-audi_gate_csrf";
    private const int Pbkdf2Iterations = 600_000;
    private const int MaxAttemptsPerIp = 5;
    private const int MaxGlobalAttempts = 20;
    private static readonly TimeSpan Window = TimeSpan.FromMinutes(15);
    private static readonly TimeSpan LockoutDuration = TimeSpan.FromMinutes(15);

    private readonly string configFile;
    private readonly IDataProtector protector;
    private readonly int cookieDays;
    private readonly object fileSync = new();
    private readonly object globalSync = new();
    private readonly ConcurrentDictionary<string, AttemptTracker> ipTrackers = new();
    private readonly AttemptTracker globalTracker = new();

    private StoredAuth? cached;
    private DateTime cachedWriteUtc;

    public RemoteAuthGate(string dataRootFolder, IDataProtectionProvider dpProvider, int cookieDays = 30)
    {
        Directory.CreateDirectory(dataRootFolder);
        configFile = Path.Combine(dataRootFolder, "remote-auth.json");
        protector = dpProvider.CreateProtector("AudiConnect.RemoteGate.v1");
        this.cookieDays = Math.Clamp(cookieDays, 1, 90);
    }

    public bool IsConfigured => LoadAuth() != null;

    public string ConfigPath => configFile;

    public bool IsAuthenticated(HttpContext ctx)
    {
        var auth = LoadAuth();
        if (auth == null) return false;
        if (!ctx.Request.Cookies.TryGetValue(CookieName, out var raw) || string.IsNullOrWhiteSpace(raw))
            return false;
        try
        {
            var json = protector.Unprotect(raw);
            var payload = JsonSerializer.Deserialize<SessionPayload>(json);
            if (payload == null || payload.V != 1) return false;
            if (payload.Exp <= DateTimeOffset.UtcNow.ToUnixTimeSeconds()) return false;
            return FixedEquals(payload.Gen, auth.Generation);
        }
        catch
        {
            return false;
        }
    }

    public async Task<(bool Ok, bool LockedOut, string Error)> TryLoginAsync(HttpContext ctx, string? password)
    {
        var auth = LoadAuth();
        if (auth == null)
            return (false, false, "尚未設定遠端存取密碼，請先在電腦上執行 Set-RemotePassword.cmd。");

        var clientKey = ExtractClientIp(ctx);
        var now = DateTimeOffset.UtcNow;

        if (IsLockedOut(clientKey, now))
            return (false, true, "嘗試次數過多，請 15 分鐘後再試。");

        bool valid = !string.IsNullOrEmpty(password) && VerifyPassword(password, auth);
        if (!valid)
        {
            RecordFailure(clientKey, now);
            await Task.Delay(400, ctx.RequestAborted);
            return (false, IsLockedOut(clientKey, DateTimeOffset.UtcNow), "密碼錯誤，請重新輸入。");
        }

        ipTrackers.TryRemove(clientKey, out _);
        var exp = now.AddDays(cookieDays);
        var payload = new SessionPayload(1, exp.ToUnixTimeSeconds(), auth.Generation);
        var token = protector.Protect(JsonSerializer.Serialize(payload));
        ctx.Response.Cookies.Append(CookieName, token, new CookieOptions
        {
            HttpOnly = true,
            Secure = true,
            SameSite = SameSiteMode.Lax,
            Path = "/",
            MaxAge = TimeSpan.FromDays(cookieDays),
            IsEssential = true
        });
        return (true, false, "");
    }

    public string IssueLoginCsrf(HttpContext ctx)
    {
        var token = Convert.ToHexString(RandomNumberGenerator.GetBytes(24));
        ctx.Response.Cookies.Append(CsrfCookieName, token, new CookieOptions
        {
            HttpOnly = true,
            Secure = true,
            SameSite = SameSiteMode.Strict,
            Path = "/",
            MaxAge = TimeSpan.FromMinutes(30),
            IsEssential = true
        });
        return token;
    }

    public bool VerifyLoginCsrf(HttpContext ctx, string? formToken)
    {
        if (!ctx.Request.Cookies.TryGetValue(CsrfCookieName, out var cookieToken))
            return false;
        return FixedEquals(cookieToken, formToken);
    }

    public void Logout(HttpContext ctx)
    {
        ctx.Response.Cookies.Delete(CookieName, new CookieOptions
        {
            HttpOnly = true,
            Secure = true,
            SameSite = SameSiteMode.Lax,
            Path = "/"
        });
    }

    public static string CreateStoredJson(string password)
    {
        var salt = RandomNumberGenerator.GetBytes(16);
        var hash = Rfc2898DeriveBytes.Pbkdf2(
            Encoding.UTF8.GetBytes(password),
            salt,
            Pbkdf2Iterations,
            HashAlgorithmName.SHA256,
            32);
        var generation = Convert.ToHexString(RandomNumberGenerator.GetBytes(16));
        var record = new StoredAuth(1, Pbkdf2Iterations, Convert.ToBase64String(salt), Convert.ToBase64String(hash), generation);
        return JsonSerializer.Serialize(record, new JsonSerializerOptions { WriteIndented = true });
    }

    public static string RenderLoginPage(string? errorMessage, bool isConfigured, string csrfToken)
    {
        var errHtml = string.IsNullOrEmpty(errorMessage)
            ? ""
            : $"<p class=\"err\" role=\"alert\">{System.Net.WebUtility.HtmlEncode(errorMessage)}</p>";
        var disabledAttr = isConfigured ? "" : " disabled";
        var note = isConfigured
            ? "輸入遠端存取密碼以進入 Q6 e-tron 座艙。驗證成功後本裝置將保持登入 30 天（可使用 iPhone Face ID 鑰匙圈記憶密碼）。"
            : "尚未在電腦設定遠端存取密碼，目前禁止外網連線。";

        return $$"""
<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AudiConnect · 安全驗證</title>
<meta name="theme-color" content="#101116">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta name="apple-mobile-web-app-title" content="AudiConnect">
<style>
*{box-sizing:border-box}
body{margin:0;min-height:100dvh;display:grid;place-items:center;padding:24px;background:#0e0f14;color:#f1f2f6;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",sans-serif}
.card{width:100%;max-width:380px;background:#181a22;border:1px solid #2b2e3a;border-radius:18px;padding:28px 24px;box-shadow:0 20px 50px rgba(0,0,0,.5)}
.kicker{font-size:11px;letter-spacing:.18em;color:#ee1a43;font-weight:700;margin-bottom:6px}
h1{margin:0 0 8px;font-size:24px;font-weight:700}
.note{margin:0 0 20px;font-size:13px;line-height:1.55;color:#a5aab8}
.err{margin:0 0 16px;padding:10px 12px;border-radius:10px;background:rgba(238,26,67,.16);border:1px solid rgba(238,26,67,.45);color:#ff8ea3;font-size:13px}
label{display:block;font-size:13px;color:#cfd3df;margin-bottom:6px}
input[type=password]{width:100%;padding:13px 14px;border-radius:12px;border:1px solid #353949;background:#101218;color:#fff;font-size:16px;outline:none}
input[type=password]:focus{border-color:#ee1a43}
button{margin-top:16px;width:100%;padding:13px;border:0;border-radius:12px;background:#ee1a43;color:#fff;font-size:16px;font-weight:600;cursor:pointer}
button:disabled{opacity:.45;cursor:not-allowed}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)}
</style>
</head>
<body>
<main class="card">
  <div class="kicker">RS SPORT · REMOTE ACCESS</div>
  <h1>AudiConnect</h1>
  <p class="note">{{note}}</p>
  {{errHtml}}
  <form method="post" action="/gate/login">
    <input type="hidden" name="gate_csrf" value="{{System.Net.WebUtility.HtmlEncode(csrfToken)}}">
    <input class="sr" type="text" name="username" value="audi-q6" autocomplete="username" tabindex="-1" aria-hidden="true">
    <label for="pw">遠端存取密碼</label>
    <input id="pw" name="password" type="password" autocomplete="current-password" required autofocus{{disabledAttr}}>
    <button type="submit"{{disabledAttr}}>解鎖座艙</button>
  </form>
</main>
</body>
</html>
""";
    }

    private StoredAuth? LoadAuth()
    {
        lock (fileSync)
        {
            if (!File.Exists(configFile))
            {
                cached = null;
                return null;
            }
            var writeUtc = File.GetLastWriteTimeUtc(configFile);
            if (cached != null && writeUtc == cachedWriteUtc)
                return cached;
            try
            {
                var raw = File.ReadAllText(configFile, Encoding.UTF8);
                var parsed = JsonSerializer.Deserialize<StoredAuth>(raw);
                if (parsed == null || parsed.V != 1 || parsed.Iterations < 100_000
                    || string.IsNullOrWhiteSpace(parsed.Salt)
                    || string.IsNullOrWhiteSpace(parsed.Hash)
                    || string.IsNullOrWhiteSpace(parsed.Generation))
                {
                    cached = null;
                    return null;
                }
                cached = parsed;
                cachedWriteUtc = writeUtc;
                return cached;
            }
            catch
            {
                cached = null;
                return null;
            }
        }
    }

    private static bool VerifyPassword(string password, StoredAuth auth)
    {
        try
        {
            var salt = Convert.FromBase64String(auth.Salt);
            var expected = Convert.FromBase64String(auth.Hash);
            var actual = Rfc2898DeriveBytes.Pbkdf2(
                Encoding.UTF8.GetBytes(password),
                salt,
                auth.Iterations,
                HashAlgorithmName.SHA256,
                expected.Length);
            return CryptographicOperations.FixedTimeEquals(actual, expected);
        }
        catch
        {
            return false;
        }
    }

    private static bool FixedEquals(string? a, string? b)
    {
        if (string.IsNullOrEmpty(a) || string.IsNullOrEmpty(b)) return false;
        var ba = Encoding.UTF8.GetBytes(a);
        var bb = Encoding.UTF8.GetBytes(b);
        return ba.Length == bb.Length && CryptographicOperations.FixedTimeEquals(ba, bb);
    }

    private static string ExtractClientIp(HttpContext ctx)
    {
        var xff = ctx.Request.Headers["X-Forwarded-For"].ToString();
        if (!string.IsNullOrWhiteSpace(xff))
        {
            var first = xff.Split(',')[0].Trim();
            if (!string.IsNullOrEmpty(first)) return first;
        }
        return ctx.Connection.RemoteIpAddress?.ToString() ?? "unknown";
    }

    private bool IsLockedOut(string clientKey, DateTimeOffset now)
    {
        lock (globalSync)
        {
            if (globalTracker.LockedUntil > now) return true;
        }
        if (ipTrackers.TryGetValue(clientKey, out var tracker))
        {
            lock (tracker)
            {
                if (tracker.LockedUntil > now) return true;
            }
        }
        return false;
    }

    private void RecordFailure(string clientKey, DateTimeOffset now)
    {
        lock (globalSync)
        {
            globalTracker.Record(now, Window, MaxGlobalAttempts, LockoutDuration);
        }
        var tracker = ipTrackers.GetOrAdd(clientKey, _ => new AttemptTracker());
        lock (tracker)
        {
            tracker.Record(now, Window, MaxAttemptsPerIp, LockoutDuration);
        }
        if (ipTrackers.Count > 500)
        {
            foreach (var kv in ipTrackers)
            {
                lock (kv.Value)
                {
                    if (kv.Value.LockedUntil <= now && kv.Value.Failures.Count == 0)
                        ipTrackers.TryRemove(kv.Key, out _);
                }
            }
        }
    }

    private sealed class AttemptTracker
    {
        public readonly Queue<DateTimeOffset> Failures = new();
        public DateTimeOffset LockedUntil = DateTimeOffset.MinValue;

        public void Record(DateTimeOffset now, TimeSpan window, int maxAttempts, TimeSpan lockout)
        {
            while (Failures.Count > 0 && now - Failures.Peek() > window)
                Failures.Dequeue();
            Failures.Enqueue(now);
            if (Failures.Count >= maxAttempts)
            {
                LockedUntil = now.Add(lockout);
                Failures.Clear();
            }
        }
    }

    private sealed record StoredAuth(int V, int Iterations, string Salt, string Hash, string Generation);
    private sealed record SessionPayload(int V, long Exp, string Gen);
}
