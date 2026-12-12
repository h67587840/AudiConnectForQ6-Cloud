using System.Diagnostics;
using System.Drawing;
using System.Net.NetworkInformation;
using System.Reflection;
using System.Windows.Forms;

namespace AudiConnect.Launcher;

internal sealed class LauncherForm : Form
{
    private static readonly string DisplayVersion = Assembly.GetExecutingAssembly().GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion
        ?? Assembly.GetExecutingAssembly().GetName().Version?.ToString(3) ?? "unknown";
    private const string Url = "http://localhost:8080/";
    private const string ReadyPrefix = "AUDICONNECT_LAUNCHER_READY_V1|";
    private readonly EventWaitHandle activation;
    private readonly bool simulation;
    private readonly Icon appIcon;
    private readonly NotifyIcon tray;
    private readonly ContextMenuStrip trayMenu;
    private readonly System.Windows.Forms.Timer activationTimer = new() { Interval = 300 };
    private readonly Label state = new() { AutoSize = true, Text = "準備啟動…", Font = new Font("Microsoft JhengHei UI", 13, FontStyle.Bold) };
    private readonly Label mode = new() { AutoSize = true, Text = "尚未啟動" };
    private readonly Label detail = new() { AutoSize = true, MaximumSize = new Size(420, 0), Text = "正在準備本機 Web Server。" };
    private readonly Button browser = new() { Text = "開啟運動座艙", Enabled = false };
    private readonly Button restart = new() { Text = "啟動服務", Enabled = false };
    private readonly Button minimize = new() { Text = "縮小至系統匣" };
    private readonly Button exit = new() { Text = "關閉服務並離開" };
    private readonly ToolStripMenuItem trayBrowser = new("開啟運動座艙") { Enabled = false };
    private Process? child;
    private bool starting, stopping, ready, exitRequested, allowClose;
    private bool firstShown, resourcesDisposed;
    private static readonly Color Accent = Color.FromArgb(238, 26, 67);
    private static readonly Color Green = Color.FromArgb(85, 217, 142);
    private static readonly Color Muted = Color.FromArgb(166, 171, 182);
    private static readonly Color PanelColor = Color.FromArgb(35, 37, 43);

    public LauncherForm(EventWaitHandle activation, bool simulation)
    {
        this.activation = activation;
        this.simulation = simulation;
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("AudiConnect.ico")!;
        using var loadedIcon = new Icon(stream);
        appIcon = (Icon)loadedIcon.Clone();
        Icon = appIcon;
        Text = $"AudiConnect · V{DisplayVersion}";
        BackColor = Color.FromArgb(18, 19, 23);
        ForeColor = Color.FromArgb(239, 240, 244);
        Font = new Font("Microsoft JhengHei UI", 10);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(470, 454);
        var layout = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(22), ColumnCount = 1, RowCount = 6 };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 72));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 126));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 50));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 47));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 23));
        var header = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 2, Margin = new Padding(0) };
        header.RowStyles.Add(new RowStyle(SizeType.Absolute, 39));
        header.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        header.Controls.Add(new Label { Text = "AudiConnect", AutoSize = true, Font = new Font("Segoe UI", 25, FontStyle.Bold) }, 0, 0);
        header.Controls.Add(new Label { Text = "RS SPORT  ·  VIRTUAL COCKPIT", AutoSize = true, ForeColor = Accent, Font = new Font("Segoe UI", 10, FontStyle.Bold) }, 0, 1);
        layout.Controls.Add(header, 0, 0);
        var info = new TableLayoutPanel { Dock = DockStyle.Fill, BackColor = PanelColor, Padding = new Padding(12), ColumnCount = 2, RowCount = 3, Margin = new Padding(0, 3, 0, 6) };
        info.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 100));
        info.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        for (var i = 0; i < 3; i++) info.RowStyles.Add(new RowStyle(SizeType.Percent, 33.33f));
        state.ForeColor = Muted; state.Anchor = AnchorStyles.Left;
        mode.Anchor = AnchorStyles.Left;
        info.Controls.Add(state, 0, 0); info.SetColumnSpan(state, 2);
        info.Controls.Add(InfoLabel("連線網址"), 0, 1);
        info.Controls.Add(new Label { Text = Url, AutoSize = true, Anchor = AnchorStyles.Left }, 1, 1);
        info.Controls.Add(InfoLabel("執行模式"), 0, 2); info.Controls.Add(mode, 1, 2);
        layout.Controls.Add(info, 0, 1);
        detail.ForeColor = Muted; detail.Dock = DockStyle.Fill; detail.Margin = new Padding(0, 6, 0, 0);
        layout.Controls.Add(detail, 0, 2);
        Style(browser, Color.FromArgb(19, 116, 63)); browser.Margin = new Padding(0, 2, 0, 5);
        layout.Controls.Add(browser, 0, 3);
        var buttons = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 3, Margin = new Padding(0) };
        buttons.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 26)); buttons.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 34)); buttons.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 40));
        Style(restart, PanelColor); Style(minimize, PanelColor); Style(exit, Color.FromArgb(129, 27, 48));
        restart.Margin = new Padding(0, 2, 4, 2); minimize.Margin = new Padding(4, 2, 4, 2); exit.Margin = new Padding(4, 2, 0, 2);
        buttons.Controls.Add(restart, 0, 0); buttons.Controls.Add(minimize, 1, 0); buttons.Controls.Add(exit, 2, 0);
        layout.Controls.Add(buttons, 0, 4);
        layout.Controls.Add(new Label { AutoSize = true, Text = "非 Audi 官方應用程式  ·  僅本機連線", ForeColor = Muted, Font = new Font("Microsoft JhengHei UI", 8), Anchor = AnchorStyles.Left }, 0, 5);
        Controls.Add(layout);
        trayMenu = new ContextMenuStrip();
        trayMenu.Items.Add("顯示 Launcher", null, (_, _) => ShowWindow());
        trayMenu.Items.Add(trayBrowser);
        trayMenu.Items.Add(new ToolStripSeparator());
        trayMenu.Items.Add("關閉服務並離開", null, async (_, _) => await ExitAsync());
        tray = new NotifyIcon { Icon = appIcon, Text = $"AudiConnect V{DisplayVersion}", ContextMenuStrip = trayMenu, Visible = true };
        tray.DoubleClick += (_, _) => ShowWindow();
        trayBrowser.Click += (_, _) => OpenBrowser();
        browser.Click += (_, _) => OpenBrowser();
        restart.Click += async (_, _) => await StartAsync();
        minimize.Click += (_, _) => HideToTray();
        exit.Click += async (_, _) => await ExitAsync();
        activationTimer.Tick += (_, _) => { if (activation.WaitOne(0)) ShowWindow(); };
        activationTimer.Start();
        Shown += async (_, _) => { if (!firstShown) { firstShown = true; await StartAsync(); } };
        Resize += (_, _) => { if (WindowState == FormWindowState.Minimized) HideToTray(); };
        FormClosing += Closing;
    }

    private static Label InfoLabel(string text) => new() { Text = text, AutoSize = true, ForeColor = Muted, Anchor = AnchorStyles.Left };
    private static void Style(Button b, Color color)
    {
        b.Dock = DockStyle.Fill; b.FlatStyle = FlatStyle.Flat; b.FlatAppearance.BorderSize = 0;
        b.BackColor = color; b.ForeColor = Color.White; b.Cursor = Cursors.Hand;
    }
    private void ShowWindow() { Show(); WindowState = FormWindowState.Normal; Activate(); }
    private void HideToTray() { Hide(); }
    private void SetState(string text, Color color, string message)
    {
        state.Text = text; state.ForeColor = color; detail.Text = message;
        browser.Enabled = trayBrowser.Enabled = ready && !stopping && !exitRequested;
        restart.Enabled = child == null && !starting && !stopping && !exitRequested;
        exit.Enabled = !exitRequested;
    }

    private static (string Exe, string Root) FindServer()
    {
        var published = Path.Combine(AppContext.BaseDirectory, "Web");
        var exe = Path.Combine(published, "AudiConnect.Web.exe");
        if (File.Exists(exe) && File.Exists(Path.Combine(published, "wwwroot", "index.html"))) return (exe, published);
        // VS F5: project reference builds Web first. Only use a known solution tree.
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d != null; d = d.Parent)
        {
            if (!File.Exists(Path.Combine(d.FullName, "AudiConnect.sln"))) continue;
            var web = Path.Combine(d.FullName, "AudiConnect.Web");
#if DEBUG
            const string configuration = "Debug";
#else
            const string configuration = "Release";
#endif
            var built = Path.Combine(web, "bin", configuration, "net8.0", "AudiConnect.Web.exe");
            if (File.Exists(built) && File.Exists(Path.Combine(web, "wwwroot", "index.html"))) return (built, web);
            break;
        }
        throw new FileNotFoundException("找不到 Web Server。請解壓縮完整發行資料夾，或在 Visual Studio 建置整個方案。");
    }

    private async Task StartAsync()
    {
        if (starting || child != null || exitRequested) return;
        starting = true; ready = false; mode.Text = "尚未啟動";
        SetState("正在啟動…", Muted, "正在啟動本機 Web Server，成功後會自動開啟預設瀏覽器。");
        try
        {
            var (exe, root) = FindServer();
            // Fixed OAuth callback: never switch ports or open an unrelated service.
            if (IPGlobalProperties.GetIPGlobalProperties().GetActiveTcpListeners().Any(x => x.Port == 8080))
                throw new InvalidOperationException("Port 8080 已被占用。請關閉原本的 AudiConnect、IIS 或其他占用服務，再按啟動服務。");
            var psi = new ProcessStartInfo(exe) { WorkingDirectory = root, UseShellExecute = false, CreateNoWindow = true, RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true };
            psi.Environment["AUDICONNECT_LAUNCHER_PIPE"] = "1";
            psi.Environment["ASPNETCORE_ENVIRONMENT"] = "Production";
            psi.Environment["DOTNET_ENVIRONMENT"] = "Production";
            if (simulation) { psi.ArgumentList.Add("--Audi:Mode=Simulation"); psi.ArgumentList.Add("--Audi:EnableLiveControls=false"); }
            var signal = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
            var p = new Process { StartInfo = psi };
            p.OutputDataReceived += (_, e) => {
                if (e.Data == ReadyPrefix + "Live") signal.TrySetResult("Live");
                else if (e.Data == ReadyPrefix + "Simulation") signal.TrySetResult("Simulation");
            };
            // Drain both pipes without persisting OAuth/vehicle diagnostic output.
            p.ErrorDataReceived += (_, _) => { };
            try { if (!p.Start()) throw new InvalidOperationException("Web Server 無法啟動。"); }
            catch { p.Dispose(); throw; }
            child = p;
            try { p.BeginOutputReadLine(); p.BeginErrorReadLine(); }
            finally { _ = ObserveExitAsync(p, signal); }
            var result = await signal.Task.WaitAsync(TimeSpan.FromSeconds(40));
            if (child != p || exitRequested || stopping || result == "exited") return;
            ready = true; mode.Text = result == "Simulation" ? "Simulation（模擬）" : "Live（實車）";
            SetState("● Web Server 運作中", Green, "關閉瀏覽器不會停止服務。按視窗 × 或縮小可保留於系統匣。");
            OpenBrowser();
        }
        catch (TimeoutException)
        {
            if (!exitRequested && child != null && !stopping) {
                stopping = true;
                SetState("啟動逾時 · 正在停止", Accent, "未收到 Web Server 的啟動確認，正在要求服務正常停止。");
                RequestStop();
            }
        }
        catch (Exception ex)
        {
            if (!exitRequested) {
                if (child != null) { stopping = true; RequestStop(); }
                var message = ex is FileNotFoundException or InvalidOperationException ? ex.Message : "無法啟動 Web Server。請確認完整發行資料夾、資料目錄權限及 Port 8080。";
                SetState("啟動失敗", Accent, message);
            }
        }
        finally { starting = false; if (!IsDisposed) restart.Enabled = child == null && !stopping && !exitRequested; }
    }

    private async Task ObserveExitAsync(Process p, TaskCompletionSource<string> signal)
    {
        int code = -1;
        try { await p.WaitForExitAsync(); code = p.ExitCode; }
        catch (InvalidOperationException) { }
        finally {
            signal.TrySetResult("exited");
            if (child == p) {
                var requested = stopping;
                child = null; ready = false; stopping = false; mode.Text = "尚未啟動";
                if (exitRequested) { allowClose = true; Close(); }
                else SetState(requested ? "服務已停止" : "Web Server 已結束", requested ? Muted : Accent,
                    requested ? "可重新啟動服務。請在原廠 App 或車旁確認空調狀態。" : $"服務已結束（代碼 {code}）。請檢查 8080、資料目錄或以 Web 專案直接啟動查看診斷。");
            }
            p.Dispose();
        }
    }

    private void OpenBrowser()
    {
        if (!ready || stopping || exitRequested || child == null) return;
        try { Process.Start(new ProcessStartInfo(Url) { UseShellExecute = true })?.Dispose(); }
        catch { detail.Text = "無法開啟預設瀏覽器，請手動輸入 " + Url; }
    }

    private void RequestStop()
    {
        // EOF is also a shutdown signal; this handles ordinary parent termination.
        var p = child;
        if (p == null) return;
        try { p.StandardInput.Close(); }
        catch (Exception e) when (e is IOException or InvalidOperationException) { }
    }

    private async Task ExitAsync()
    {
        if (exitRequested) return;
        if (child == null) { allowClose = true; Close(); return; }
        ShowWindow();
        if (MessageBox.Show(this, "關閉服務將停止智慧露營及背景監控，並可能中斷正在進行的車輛指令。停止服務不代表實車空調已關閉，請在車旁或原廠 App 確認。\n\n確定關閉服務？", "確認關閉 AudiConnect", MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
        exitRequested = true; stopping = true; ready = false;
        SetState("正在安全停止…", Muted, "正在等待 Web Server 結束與露營清理；不會強制終止程序。");
        RequestStop();
        await Task.Delay(TimeSpan.FromSeconds(185));
        if (!IsDisposed && exitRequested && child != null) detail.Text = "服務仍在停止中。請勿強制結束程序；請在原廠 App 或車旁確認實車空調。";
    }

    private void Closing(object? sender, FormClosingEventArgs e)
    {
        if (allowClose) return;
        if (e.CloseReason is CloseReason.WindowsShutDown or CloseReason.TaskManagerClosing)
        {
            RequestStop(); return; // OS may terminate before cleanup finishes.
        }
        e.Cancel = true; HideToTray();
    }
    protected override void Dispose(bool disposing)
    {
        if (disposing && !resourcesDisposed) { resourcesDisposed = true; RequestStop(); activationTimer.Dispose(); tray.Visible = false; tray.Dispose(); trayMenu.Dispose(); appIcon.Dispose(); }
        base.Dispose(disposing);
    }
}
