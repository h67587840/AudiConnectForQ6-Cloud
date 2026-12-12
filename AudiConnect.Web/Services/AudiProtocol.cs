using System.Net;
using System.Diagnostics;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.DataProtection;
namespace AudiConnect;
public sealed class AudiProtocol : IDisposable
{
    public const string Authorize="https://group.identity.vwgroup.io/authorize", TokenUrl="https://group.identity.vwgroup.io/oauth/token", Redirect="http://localhost:8080/myaudi-callback", Audience="https://api.cariad.com", Scope="openid profile offline_access", PublicClient="09b6cbec-cd19-4589-82fd-363dfa8c24da@apps_vw-dilab_com";
    readonly HttpClient http;
    readonly object rateSync=new();
    readonly Dictionary<string,DateTimeOffset> rateUntil=new(StringComparer.OrdinalIgnoreCase);
    async Task WaitForQuota(string host,CancellationToken ct){
        TimeSpan wait;lock(rateSync)wait=rateUntil.TryGetValue(host,out var until)?until-DateTimeOffset.UtcNow:TimeSpan.Zero;
        if(wait<=TimeSpan.Zero)return;
        // Do not keep a foreground operation blocked indefinitely by a long Retry-After.
        // A caller may poll later, but no HTTP request (especially a write) is replayed.
        if(wait>TimeSpan.FromSeconds(20))throw new AudiException("service_unavailable",true,httpStatus:429);
        await Task.Delay(wait,ct);
    }
    void NoteQuota(string host,HttpResponseMessage response){
        if((int)response.StatusCode!=429)return;
        var now=DateTimeOffset.UtcNow;var header=response.Headers.RetryAfter;
        var wait=header?.Delta??(header?.Date is {} date?date-now:TimeSpan.FromSeconds(15));
        wait=TimeSpan.FromSeconds(Math.Clamp(wait.TotalSeconds,15,86400));
        var until=now+wait;lock(rateSync){if(!rateUntil.TryGetValue(host,out var old)||until>old)rateUntil[host]=until;}
    }
    public AudiProtocol() : this(AudiTransport.Create()) {}
    public AudiProtocol(HttpMessageHandler handler) { http=new HttpClient(handler){Timeout=Timeout.InfiniteTimeSpan}; }
    public static string RandomToken(int size=32)=>Convert.ToBase64String(RandomNumberGenerator.GetBytes(size)).TrimEnd('=').Replace('+','-').Replace('/','_');
    public static string Challenge(string verifier)=>Convert.ToBase64String(SHA256.HashData(Encoding.ASCII.GetBytes(verifier))).TrimEnd('=').Replace('+','-').Replace('/','_');
    public static string Query(Dictionary<string,string> values)=>string.Join("&",values.Select(p=>Uri.EscapeDataString(p.Key)+"="+Uri.EscapeDataString(p.Value)));
    public static string ValidateBase(string? value, bool metadata=false) {
        if(!Uri.TryCreate(value,UriKind.Absolute,out var u)||u.Scheme!="https"||!u.IsDefaultPort||u.UserInfo.Length!=0||u.Query.Length!=0||u.Fragment.Length!=0||!Regex.IsMatch(u.Host,"^[a-z0-9-]+\\.bff\\.cariad\\.digital$")|| (metadata?u.AbsolutePath!="/auth/v1/idk/oidc/openid-configuration":u.AbsolutePath.TrimEnd('/') is not ("" or "/vehicle/v1"))) throw new AudiException("untrusted_endpoint");
        return "https://"+u.Host+"/vehicle/v1";
    }
    public async Task<(int Status,JsonNode Body)> Send(string method,string url,Dictionary<string,string>? form=null,string? token=null,bool market=false,Action? guard=null,CancellationToken ct=default,Action<int,Dictionary<string,string>>? diagnostics=null,JsonObject? json=null,Action<int,string>? rawResponse=null) {
        if(!Uri.TryCreate(url,UriKind.Absolute,out var u)||u.Scheme!="https"||!u.IsDefaultPort||u.UserInfo.Length!=0||u.Fragment.Length!=0 || !(url==TokenUrl||u.Host=="content.app.my.audi.com"||Regex.IsMatch(u.Host,"^[a-z0-9-]+\\.bff\\.cariad\\.digital$"))) throw new AudiException("untrusted_endpoint");
        if(token!=null && !Regex.IsMatch(u.Host,"^[a-z0-9-]+\\.bff\\.cariad\\.digital$")) throw new AudiException("untrusted_endpoint");
        using var req=new HttpRequestMessage(new HttpMethod(method),u);
        // Match the supplied auth0.py / market.py header contract for each request type.
        bool oauth=url==TokenUrl;
        bool refresh=oauth&&form?.GetValueOrDefault("grant_type")=="refresh_token";
        bool discoveryHeaders=market||(oauth&&!refresh);
        req.Headers.TryAddWithoutValidation("Accept","application/json");
        req.Headers.TryAddWithoutValidation("User-Agent",discoveryHeaders?"myAudi-Android/4.23.1 (Android 11; SDK 30)":"Android/4.31.0 (Build 800341641.root project 'myaudi_android'.ext.buildTime) Android/13");
        if(!refresh){req.Headers.TryAddWithoutValidation("X-App-Name","myAudi");req.Headers.TryAddWithoutValidation("X-App-Version",discoveryHeaders?"4.23.1":"4.31.0");}
        if(!market) req.Headers.TryAddWithoutValidation("Accept-Charset","utf-8");
        if(token!=null) req.Headers.Authorization=new AuthenticationHeaderValue("Bearer",token);
        if(form!=null) { req.Content=new StringContent(Query(form),Encoding.UTF8,"application/x-www-form-urlencoded"); }
        if(method=="PUT" && (json==null||token==null||form!=null||!Regex.IsMatch(u.AbsolutePath,@"^/vehicle/v1/vehicles/[A-HJ-NPR-Z0-9]{17}/climatisation/settings$")||u.Query.Length!=0))throw new AudiException("invalid_request");
        if(json?.ContainsKey("spin")==true && (method!="POST"||token==null||form!=null||json.Count!=1||!AccessPinSettings.ValidPin(Rules.Str(json["spin"]))||!Regex.IsMatch(u.AbsolutePath,@"^/vehicle/v1/vehicles/[A-HJ-NPR-Z0-9]{17}/access/(lock|unlock)$")||u.Query.Length!=0))throw new AudiException("invalid_request");
        if(json!=null){if(form!=null||token==null||method is not ("POST" or "PUT"))throw new AudiException("invalid_request");req.Content=new StringContent(json.ToJsonString(),Encoding.UTF8,"application/json");}
        // Log only the endpoint template, never VIN, credentials, query tokens or bodies.
        var route=Regex.Replace(u.AbsolutePath,@"(?<=/)[A-HJ-NPR-Z0-9]{17}(?=/|$)","{VIN}");
        var watch=Stopwatch.StartNew();int? responseStatus=null;
        using var timeout=CancellationTokenSource.CreateLinkedTokenSource(ct); timeout.CancelAfter(TimeSpan.FromSeconds(20));
        try {
            await WaitForQuota(u.Host,timeout.Token);
            guard?.Invoke(); ct.ThrowIfCancellationRequested();
            using var resp=await http.SendAsync(req,HttpCompletionOption.ResponseHeadersRead,timeout.Token);
            responseStatus=(int)resp.StatusCode;NoteQuota(u.Host,resp);
            if(diagnostics!=null)diagnostics((int)resp.StatusCode,ApiDiagnostics.Quota(resp));
            using var stream=await resp.Content.ReadAsStreamAsync(timeout.Token); using var buf=new MemoryStream(); var block=new byte[8192]; int n;
            while((n=await stream.ReadAsync(block,timeout.Token))>0) { if(buf.Length+n>2_000_000) throw new AudiException("response_too_large"); buf.Write(block,0,n); }
            var responseBytes=buf.ToArray();
            // Capture before normalization/error handling, including non-object JSON and non-2xx bodies.
            rawResponse?.Invoke((int)resp.StatusCode,Encoding.UTF8.GetString(responseBytes));
            JsonNode body=new JsonObject(); if(buf.Length>0) { try { body=JsonNode.Parse(responseBytes) as JsonObject??new JsonObject(); } catch(JsonException) { if(resp.IsSuccessStatusCode&&method=="GET") throw new AudiException("invalid_response"); } }
            return ((int)resp.StatusCode,body);
        } catch(OperationCanceledException) when(!ct.IsCancellationRequested) { throw new AudiException("network_error",true); } catch(HttpRequestException) { throw new AudiException("network_error",true); } catch(IOException) { throw new AudiException("network_error",true); }
        finally{Console.WriteLine($"[AudiConnect] api {method} {u.Host}{route} HTTP={responseStatus?.ToString()??"none"} elapsedMs={watch.ElapsedMilliseconds}");}
    }
    public async Task<MarketProfile> Discover(CancellationToken ct=default) {
        var (s,m)=await Send("GET","https://content.app.my.audi.com/service/mobileapp/configurations/markets",market:true,ct:ct);
        if(s!=200||Rules.Str(Rules.At(m,"countries/countrySpecifications/TW/defaultLanguage"))!="zh") throw new AudiException("taiwan_market_required");
        var (status,c)=await Send("GET","https://content.app.my.audi.com/service/mobileapp/configurations/market/TW/zh?v=4.23.1",market:true,ct:ct);
        if(status!=200) throw new AudiException("market_config_failed");
        var raw=Rules.At(c,"connectedVehicleVehicleServiceBaseURLProduction"); var root=raw!=null?ValidateBase(Rules.Str(raw)):ValidateBase(Rules.Str(Rules.At(c,"idkLoginServiceConfigurationURLProduction")),true);
        var client=Rules.Str(Rules.At(c,"idkClientIDAndroidLive"))??PublicClient;
        if(client.Length is <1 or >256 || client.Any(ch=>ch<33||ch>126)) throw new AudiException("invalid_client_id");
        return new(root,client);
    }
    public static string LoginUrl(MarketProfile p,string state,string verifier)=>Authorize+"?"+Query(new(){["client_id"]=p.ClientId,["audience"]=Audience,["redirect_uri"]=Redirect,["response_type"]="code",["scope"]=Scope,["code_challenge"]=Challenge(verifier),["code_challenge_method"]="S256",["state"]=state,["ui_locales"]="zh-TW"});
    public void Dispose()=>http.Dispose();
}
public sealed record TokenState(MarketProfile Profile,string? Access=null,string? Refresh=null,DateTimeOffset? Expires=null,string? Block=null,bool Pending=false,string? DisplayName=null,string? PinBinding=null);
public sealed class TokenVault(AudiProtocol protocol, IDataProtectionProvider protection, PrivateData data)
{
    readonly SemaphoreSlim gate=new(1,1);
    readonly IDataProtector protector=protection.CreateProtector("AudiConnect.Tokens.v1");
    string FilePath=>Path.Combine(data.Path,"tokens.enc");
    TokenState? Load()=>File.Exists(FilePath)?JsonSerializer.Deserialize<TokenState>(protector.Unprotect(File.ReadAllText(FilePath))):null;
    void Save(TokenState state)=>PrivateData.AtomicWrite(FilePath,protector.Protect(JsonSerializer.Serialize(state)));
    bool storageFailed; MarketProfile? verifiedProfile;DateTimeOffset profileVerifiedAt;
    // All profile state is accessed under the token vault gate.
    void InvalidateDiscovery(){verifiedProfile=null;profileVerifiedAt=default;}
    void Commit(TokenState s) { try { Save(s); } catch { storageFailed=true; throw new AudiException("atomic_save_failed",authorization:true); } }
    // Local credential check only; never refresh or contact Audi here.
    public async Task<bool> CanRead(CancellationToken ct){await gate.WaitAsync(ct);try{var s=Load();return !storageFailed&&s is {Pending:false,Block:null,Access:not null,Refresh:not null};}catch{return false;}finally{gate.Release();}}
    public async Task<object> Status() { await gate.WaitAsync();try { var s=Load();return new { hasTokens=s?.Access!=null, blocked=storageFailed||s?.Pending==true||s?.Block!=null, expiresAt=s?.Expires, displayName=!storageFailed&&s?.Pending!=true&&s?.Block==null&&s?.Access!=null?s.DisplayName:null }; } catch { return new {hasTokens=false,blocked=true}; } finally {gate.Release();} }
    // A random local authorization binding survives token refresh, never a new login.
    public async Task<string?> AccessPinBinding(bool create, CancellationToken ct) {
        await gate.WaitAsync(ct);try {
            var s=Load();if(storageFailed||s is not {Pending:false,Block:null,Access:not null,Refresh:not null})return null;
            if(s.PinBinding==null&&create){s=s with{PinBinding=AudiProtocol.RandomToken()};Commit(s);}
            return s.PinBinding;
        }finally{gate.Release();}
    }
    public async Task Exchange(MarketProfile p,string code,string verifier,CancellationToken ct) {
        await gate.WaitAsync(ct);try {
            AccessPinSettings.ClearLive(data);
            var old=Load(); var pending=new TokenState(p,Pending:true); Commit(old is null?pending:old with{Pending=true});
            var (status,body)=await protocol.Send("POST",AudiProtocol.TokenUrl,new(){["client_id"]=p.ClientId,["grant_type"]="authorization_code",["code"]=code,["code_verifier"]=verifier,["redirect_uri"]=AudiProtocol.Redirect},ct:ct);
            if(status>=400&&status<500) { if(old!=null) Commit(old); else Commit(pending with {Pending=false,Block="login_rejected"}); throw new AudiException("login_rejected",authorization:true); }
            Complete(pending with {DisplayName=ReadDisplayName(body,p.ClientId)},status,body);InvalidateDiscovery();storageFailed=false;
        } finally {gate.Release();}
    }
    // Display only. Called exclusively on the response from our fixed HTTPS token endpoint
    // after the state/PKCE-bound code exchange. OIDC Core 3.1.3.7 permits direct TLS issuer
    // validation here; this is not a general JWT validator and never authorizes API calls.
    public static string? ReadDisplayName(JsonNode body,string clientId) {
        try {
            var token=Rules.Str(Rules.At(body,"id_token"));
            if(string.IsNullOrEmpty(token)||token.Length>32768)return null;
            var parts=token.Split('.');if(parts.Length!=3||parts.Any(string.IsNullOrEmpty))return null;
            static JsonObject? Decode(string segment) {
                if(!Regex.IsMatch(segment,"^[A-Za-z0-9_-]+$"))return null;
                var b=segment.Replace('-','+').Replace('_','/');b=b.PadRight((b.Length+3)/4*4,'=');
                return JsonNode.Parse(Convert.FromBase64String(b)) as JsonObject;
            }
            var header=Decode(parts[0]);var claims=Decode(parts[1]);if(header==null||claims==null)return null;
            var alg=Rules.Str(header["alg"]);if(string.IsNullOrEmpty(alg)||alg.Equals("none",StringComparison.OrdinalIgnoreCase))return null;
            var issuer=Rules.Str(claims["iss"]);if(issuer!="https://group.identity.vwgroup.io/"&&issuer!="https://group.identity.vwgroup.io")return null;
            // Accept a single client audience only; reject unknown additional audiences.
            var aud=claims["aud"];if(Rules.Str(aud)!=clientId&&!(aud is JsonArray array&&array.Count==1&&Rules.Str(array[0])==clientId))return null;
            if(claims["azp"]!=null&&Rules.Str(claims["azp"])!=clientId)return null;
            var now=DateTimeOffset.UtcNow.ToUnixTimeSeconds();var exp=Rules.Num(claims["exp"]);var iat=Rules.Num(claims["iat"]);
            if(exp==null||exp<=now||iat==null||iat>now+60||iat>exp||string.IsNullOrWhiteSpace(Rules.Str(claims["sub"])))return null;
            foreach(var key in new[]{"name","preferred_username","given_name","nickname"}) {
                var value=Rules.Str(claims[key])?.Trim();
                if(!string.IsNullOrWhiteSpace(value)&&value.Length<=100&&!value.Any(c=>char.IsControl(c)||char.GetUnicodeCategory(c)==System.Globalization.UnicodeCategory.Format))return value;
            }
        } catch { /* Missing or malformed optional profile must not break existing login. */ }
        return null;
    }
    void Complete(TokenState pending,int status,JsonNode body) {
        if(status!=200) { Commit(pending with {Block="authorization_blocked"}); throw new AudiException("authorization_blocked",authorization:true); }
        var rotated=Rules.Str(Rules.At(body,"refresh_token")); if(!string.IsNullOrEmpty(rotated)) { pending=pending with{Refresh=rotated};Commit(pending); }
        var a=Rules.Str(Rules.At(body,"access_token")); var seconds=Rules.Num(Rules.At(body,"expires_in"),1,31536000);
        if(seconds==null && double.TryParse(Rules.Str(Rules.At(body,"expires_in")),System.Globalization.CultureInfo.InvariantCulture,out var d)&&double.IsFinite(d)&&d>=1&&d<=31536000) seconds=d;
        if(string.IsNullOrWhiteSpace(a)||a.Any(char.IsControl)||string.IsNullOrWhiteSpace(pending.Refresh)||seconds==null) throw new AudiException("invalid_oauth_response",authorization:true);
        Commit(pending with{Access=a,Expires=DateTimeOffset.UtcNow.AddSeconds(seconds.Value),Pending=false,Block=null});
    }
    public async Task<(MarketProfile Profile,string Access)> Get(CancellationToken ct) {
        await gate.WaitAsync(ct);try {
            var s=Load();if(storageFailed||s?.Pending==true||s?.Block!=null) throw new AudiException("reauthorize_required",authorization:true);
            if(s?.Access==null||s.Refresh==null) throw new AudiException("login_required",authorization:true);
            var now=DateTimeOffset.UtcNow;
            bool refreshing=s.Expires==null||s.Expires<=now.AddSeconds(60);
            if(verifiedProfile==null||now<profileVerifiedAt||now-profileVerifiedAt>=TimeSpan.FromMinutes(30)||refreshing){
                var discovered=await protocol.Discover(ct);
                if(discovered!=s.Profile){InvalidateDiscovery();Commit(s with{Block="service_profile_changed"});throw new AudiException("service_profile_changed",authorization:true);}
                verifiedProfile=discovered;profileVerifiedAt=DateTimeOffset.UtcNow;
            }
            var p=verifiedProfile!;
            if(p!=s.Profile){InvalidateDiscovery();Commit(s with{Block="service_profile_changed"});throw new AudiException("service_profile_changed",authorization:true);}
            if(s.Expires==null||s.Expires<=DateTimeOffset.UtcNow.AddSeconds(60)) {
                var pending=s with{Pending=true};Commit(pending);
                var (status,body)=await protocol.Send("POST",AudiProtocol.TokenUrl,new(){["client_id"]=p.ClientId,["grant_type"]="refresh_token",["refresh_token"]=s.Refresh,["audience"]=AudiProtocol.Audience,["scope"]=AudiProtocol.Scope},ct:ct);
                Complete(pending,status,body);s=Load()!;
            }
            return (p,s.Access!);
        } finally {gate.Release();}
    }
    public async Task Reject() { await gate.WaitAsync();try {InvalidateDiscovery();if(Load() is {} s)Commit(s with{Block="authorization_blocked"});}finally{gate.Release();} }
    public async Task Clear() { await gate.WaitAsync();try {AccessPinSettings.ClearLive(data);File.Delete(FilePath);InvalidateDiscovery();storageFailed=false;}finally{gate.Release();} }
}
