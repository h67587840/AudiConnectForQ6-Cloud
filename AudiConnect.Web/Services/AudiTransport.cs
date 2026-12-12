using System.ComponentModel;
using System.Diagnostics;
using System.Net;
using System.Text;
using Microsoft.Win32;

namespace AudiConnect;

// Select once per process, never retry a vehicle command through another transport.
public static class AudiTransport
{
    public static bool IsWindows10Client(bool windows, Version version, bool server = false) =>
        windows && !server && version.Major == 10 && version.Minor == 0 && version.Build >= 10240 && version.Build < 22000;

    public static bool UseCurl
    {
        get
        {
            if (!OperatingSystem.IsWindows()) return false;
            var version = Environment.OSVersion.Version;
            bool server = version.Build == 20348; // Server 2022, even if registry access is restricted.
            try
            {
                var product = Registry.GetValue(@"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\ProductOptions", "ProductType", null) as string;
                server |= product is "ServerNT" or "LanmanNT";
            }
            catch (Exception e) when (e is UnauthorizedAccessException or System.Security.SecurityException or IOException) { }
            return IsWindows10Client(true, version, server);
        }
    }

    public static bool SelectCurl(string? mode, bool automatic) => (mode ?? "Auto").Trim().ToLowerInvariant() switch
    {
        "auto" => automatic,
        "curl" => true,
        "native" => false,
        _ => throw new InvalidOperationException("invalid_audi_transport")
    };

    public static HttpMessageHandler Create(string? curlPath = null, string? contentRoot = null, string? mode = null) => SelectCurl(mode, UseCurl)
        ? new OpenSslCurlHandler(curlPath, contentRoot)
        : new HttpClientHandler { AllowAutoRedirect = false, AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Deflate, UseCookies = false };
}

// curl's HTTPS transport is used only by AudiProtocol, whose endpoint allowlist remains in force.
// OAuth forms and bearer tokens travel through stdin, never through the process command line or logs.
public sealed class OpenSslCurlHandler(string? configuredPath = null, string? contentRoot = null) : HttpMessageHandler
{
    const int BodyLimit = 2_000_000, HeaderLimit = 128_000;
    readonly SemaphoreSlim selection = new(1, 1);
    string? executable;

    // Trusted application locations, not the process working directory. The solution
    // root is also supported for development when tools is next to AudiConnect.sln.
    // The shipped legacy default is an automatic search, not a user override.
    public static bool IsAutomaticPath(string? configured) =>
        string.IsNullOrWhiteSpace(configured) || configured.Trim().Replace('\\', '/').Equals("tools/curl/bin/curl.exe", StringComparison.OrdinalIgnoreCase);

    public static IEnumerable<string> LocalCandidates(string? configured, string? contentRoot, string applicationBase, string? windowsDriveRoot = null)
    {
        var root = Path.GetFullPath(contentRoot ?? applicationBase);
        if (!IsAutomaticPath(configured))
        {
            // Explicit configuration remains authoritative; relative paths are content-root relative.
            var path = configured!.Trim();
            if (Path.IsPathFullyQualified(path)) yield return path;
            else if (!Path.IsPathRooted(path)) yield return Path.GetFullPath(path, root);
            yield break;
        }
        yield return Path.Combine(root, "tools", "curl", "bin", "curl.exe");
        yield return Path.Combine(applicationBase, "tools", "curl", "bin", "curl.exe");
        var parent = Directory.GetParent(root);
        if (parent != null && File.Exists(Path.Combine(parent.FullName, "AudiConnect.sln")))
            yield return Path.Combine(parent.FullName, "tools", "curl", "bin", "curl.exe");
        // Fixed, known installation location on Windows; do not search arbitrary directories.
        if (!string.IsNullOrWhiteSpace(windowsDriveRoot))
            yield return Path.Combine(windowsDriveRoot, "tools", "curl", "bin", "curl.exe");
    }

    static IEnumerable<string> Candidates(string? configured, string? contentRoot)
    {
        foreach (var path in LocalCandidates(configured, contentRoot, AppContext.BaseDirectory, OperatingSystem.IsWindows() ? @"C:\" : null)) yield return path;
        if (!IsAutomaticPath(configured)) yield break;
        foreach (var folder in new[] { Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs") }.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            if (string.IsNullOrWhiteSpace(folder)) continue;
            yield return Path.Combine(folder, "Git", "mingw64", "bin", "curl.exe");
            yield return Path.Combine(folder, "Git", "mingw32", "bin", "curl.exe");
            yield return Path.Combine(folder, "Git", "usr", "bin", "curl.exe");
        }
        // Reuse an existing standalone OpenSSL curl on the service account's PATH.
        // Never resolve through the current directory or shell; each candidate is probed.
        foreach (var entry in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator))
        {
            var directory = entry.Trim().Trim('"');
            if (Path.IsPathFullyQualified(directory)) yield return Path.Combine(directory, "curl.exe");
        }
    }

    public static bool SupportsOpenSsl(string version) =>
        System.Text.RegularExpressions.Regex.IsMatch(version.Split('\n')[0], @"\b(?:OpenSSL/(?:1\.1\.1|[3-9]\.|[1-9][0-9]+\.)|LibreSSL/(?:[3-9]\.|[1-9][0-9]+\.))", System.Text.RegularExpressions.RegexOptions.CultureInvariant)
        && !version.Split('\n')[0].Contains("Schannel", StringComparison.OrdinalIgnoreCase);

    async Task<string> Resolve(CancellationToken ct)
    {
        await selection.WaitAsync(ct);
        try
        {
            if (executable != null) return executable;
            foreach (var path in Candidates(configuredPath, contentRoot).Distinct(StringComparer.OrdinalIgnoreCase))
            {
                Console.WriteLine($"[AudiConnect] curl probe: {path}");
                if (!File.Exists(path)) { Console.WriteLine("[AudiConnect] curl probe failed: file missing or inaccessible"); continue; }
                try
                {
                    using var probe = CancellationTokenSource.CreateLinkedTokenSource(ct);
                    probe.CancelAfter(TimeSpan.FromSeconds(10));
                    var result = await Run(path, ["-q", "--version"], null, 16_384, probe.Token);
                    var versionText = Encoding.UTF8.GetString(result.Output).TrimStart('\uFEFF');
                    bool ssl = SupportsOpenSsl(versionText);
                    bool http2 = System.Text.RegularExpressions.Regex.IsMatch(versionText, @"(?m)^\s*Features:.*\bHTTP2\b", System.Text.RegularExpressions.RegexOptions.CultureInvariant);
                    Console.WriteLine($"[AudiConnect] curl probe exit={result.ExitCode}, OpenSSL/LibreSSL={ssl}, HTTP2={http2}");
                    if (result.ExitCode == 0 && ssl && http2)
                    {
                        executable = path;
                        Console.WriteLine("[AudiConnect] OpenSSL/LibreSSL curl transport ready");
                        Console.WriteLine($"[AudiConnect] curl executable: {path}");
                        return path;
                    }
                }
                catch (OperationCanceledException) when (!ct.IsCancellationRequested) { Console.WriteLine("[AudiConnect] curl probe failed: timeout (10 seconds)"); }
                catch (Win32Exception e) { Console.WriteLine($"[AudiConnect] curl probe failed: Win32 error {e.NativeErrorCode}"); }
                catch (Exception e) when (e is AudiException or IOException or UnauthorizedAccessException) { Console.WriteLine($"[AudiConnect] curl probe failed: {e.GetType().Name}"); }
                ct.ThrowIfCancellationRequested();
            }
            throw new AudiException("curl_openssl_unavailable");
        }
        finally { selection.Release(); }
    }

    // curl config uses quoted strings and backslash escaping. Never permit a new config directive
    // or header line to be injected through a request value.
    public static string Quote(string value)
    {
        if (value.Any(c => c < 32 || c == 127)) throw new AudiException("invalid_transport_request");
        return "\"" + value.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";
    }

    public static async Task<string> BuildConfig(HttpRequestMessage request, CancellationToken ct)
    {
        if (request.RequestUri is not { Scheme: "https" } uri || request.Method != HttpMethod.Get && request.Method != HttpMethod.Post && request.Method != HttpMethod.Put)
            throw new AudiException("invalid_transport_request");
        var config = new StringBuilder("silent\nshow-error\ninclude\nsuppress-connect-headers\ncompressed\ngloboff\nproto = \"=https\"\ntlsv1.2\nconnect-timeout = 10\nmax-time = 19\nmax-filesize = 2000000\n");
        void Add(string key, string value) => config.Append(key).Append(" = ").Append(Quote(value)).Append('\n');
        // Vehicle requests use the same TLS 1.3 / HTTP2 settings as the working OpenSSL version.
        if (uri.Host.EndsWith(".bff.cariad.digital", StringComparison.OrdinalIgnoreCase))
            config.Append("tlsv1.3\ntls-max = \"1.3\"\nhttp2\n");
        Add("url", uri.AbsoluteUri);
        Add("request", request.Method.Method);
        foreach (var header in request.Headers) Add("header", header.Key + ": " + string.Join(", ", header.Value));
        if (request.Content != null)
        {
            foreach (var header in request.Content.Headers)
                if (!header.Key.Equals("Content-Length", StringComparison.OrdinalIgnoreCase)) Add("header", header.Key + ": " + string.Join(", ", header.Value));
            Add("data-raw", await request.Content.ReadAsStringAsync(ct));
        }
        else if (request.Method == HttpMethod.Post) Add("header", "Content-Length: 0");
        return config.ToString();
    }

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        var path = await Resolve(cancellationToken);
        var config = await BuildConfig(request, cancellationToken);
        try
        {
            var result = await Run(path, ["-q", "--config", "-"], config, BodyLimit + HeaderLimit, cancellationToken);
            if (result.ExitCode != 0)
            {
                // No raw stderr: it may contain private URL or server data.
                Console.WriteLine($"[AudiConnect] OpenSSL curl exit={result.ExitCode}");
                if (result.ExitCode == 63) throw new AudiException("response_too_large");
                throw new AudiException("network_error", true);
            }
            var response = ParseResponse(result.Output);
            Console.WriteLine($"[AudiConnect] curl {request.Method} {request.RequestUri!.Host} HTTP {(int)response.StatusCode}");
            return response;
        }
        catch (Win32Exception e) { Console.WriteLine($"[AudiConnect] curl request launch failed: Win32 error {e.NativeErrorCode}"); throw new AudiException("curl_openssl_unavailable"); }
    }

    public static HttpResponseMessage ParseResponse(byte[] bytes)
    {
        int offset = 0;
        while (true)
        {
            int end = -1;
            for (int i = offset; i + 3 < bytes.Length && i < HeaderLimit; i++)
                if (bytes[i] == 13 && bytes[i + 1] == 10 && bytes[i + 2] == 13 && bytes[i + 3] == 10) { end = i; break; }
            if (end < 0) throw new AudiException("invalid_response");
            var lines = Encoding.Latin1.GetString(bytes, offset, end - offset).Split("\r\n");
            var status = lines[0].Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (status.Length < 2 || !status[0].StartsWith("HTTP/", StringComparison.Ordinal) || !int.TryParse(status[1], out int code) || code is < 100 or > 599)
                throw new AudiException("invalid_response");
            offset = end + 4;
            if (code < 200) continue; // 100 Continue / 103 Early Hints
            if (bytes.Length - offset > BodyLimit) throw new AudiException("response_too_large");
            var response = new HttpResponseMessage((HttpStatusCode)code) { Content = new ByteArrayContent(bytes, offset, bytes.Length - offset) };
            foreach (var line in lines.Skip(1))
            {
                int colon = line.IndexOf(':'); if (colon <= 0) continue;
                var key = line[..colon]; var value = line[(colon + 1)..].Trim();
                // curl has already decoded the body; do not copy wire framing or cookies.
                if (key.Equals("Content-Length", StringComparison.OrdinalIgnoreCase) || key.Equals("Content-Encoding", StringComparison.OrdinalIgnoreCase) || key.Equals("Transfer-Encoding", StringComparison.OrdinalIgnoreCase) || key.Equals("Set-Cookie", StringComparison.OrdinalIgnoreCase)) continue;
                response.Headers.TryAddWithoutValidation(key, value);
            }
            return response;
        }
    }

    static void Kill(Process p) { try { if (!p.HasExited) p.Kill(entireProcessTree: true); } catch (Exception e) when (e is InvalidOperationException or Win32Exception or NotSupportedException) { } }

    static async Task<(int ExitCode, byte[] Output)> Run(string path, string[] arguments, string? config, int limit, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var start = new ProcessStartInfo(path) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true, StandardInputEncoding = new UTF8Encoding(false) };
        foreach (var argument in arguments) start.ArgumentList.Add(argument);
        // No TLS session key logging inherited from the parent environment.
        start.Environment.Remove("SSLKEYLOGFILE");
        using var process = Process.Start(start) ?? throw new AudiException("curl_openssl_unavailable");
        using var registration = ct.Register(() => Kill(process));
        async Task<byte[]> Output()
        {
            using var output = new MemoryStream(); var buffer = new byte[8192];
            int n; while ((n = await process.StandardOutput.BaseStream.ReadAsync(buffer.AsMemory(), ct)) > 0)
            {
                if (output.Length + n > limit) { Kill(process); throw new AudiException("response_too_large"); }
                output.Write(buffer, 0, n);
            }
            return output.ToArray();
        }
        async Task Input()
        {
            try { if (config != null) await process.StandardInput.WriteAsync(config.AsMemory(), ct); }
            finally { process.StandardInput.Close(); }
        }
        try
        {
            var stdout = Output();
            var stderr = process.StandardError.BaseStream.CopyToAsync(Stream.Null, ct);
            var stdin = Input();
            await Task.WhenAll(stdout, stderr, stdin, process.WaitForExitAsync(ct));
            ct.ThrowIfCancellationRequested();
            return (process.ExitCode, await stdout);
        }
        finally { Kill(process); }
    }
}
