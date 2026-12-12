using Microsoft.AspNetCore.WebUtilities;
using System.Security.Cryptography;
using System.Text;
using System.Diagnostics;
namespace AudiConnect;
public sealed class LoginFlow(AudiProtocol protocol,TokenVault vault,VehicleCoordinator coordinator)
{
    sealed record Pending(MarketProfile Profile,string State,string Verifier,string Browser,long Started);
    readonly object sync=new();Pending? pending;
    static bool Equal(string? a,string b)=>a!=null&&CryptographicOperations.FixedTimeEquals(Encoding.UTF8.GetBytes(a),Encoding.UTF8.GetBytes(b));
    public async Task<string> Begin(HttpContext context){return await coordinator.Account(async()=>{var p=await protocol.Discover(context.RequestAborted);var state=AudiProtocol.RandomToken();var verifier=AudiProtocol.RandomToken(48);var browser=AudiProtocol.RandomToken();lock(sync)pending=new(p,state,verifier,browser,Stopwatch.GetTimestamp());context.Response.Cookies.Append("audi_login",browser,new CookieOptions{HttpOnly=true,SameSite=SameSiteMode.Lax,Secure=context.Request.IsHttps,Path="/",MaxAge=TimeSpan.FromMinutes(10),IsEssential=true});return AudiProtocol.LoginUrl(p,state,verifier);});}
    public void Clear(){lock(sync)pending=null;}
    public async Task Finish(HttpContext context,string query,bool pasted){await coordinator.Account(async()=>{
        Pending p;string code;lock(sync){p=pending??throw new AudiException("login_not_pending");var q=QueryHelpers.ParseQuery(query);if(Stopwatch.GetElapsedTime(p.Started)>TimeSpan.FromMinutes(10)||q.Count>12||!q.TryGetValue("state",out var s)||s.Count!=1||!Equal(s[0],p.State)||(!pasted&&!Equal(context.Request.Cookies["audi_login"],p.Browser)))throw new AudiException("callback_invalid");pending=null;if(q.ContainsKey("error")||!q.TryGetValue("code",out var c)||c.Count!=1||string.IsNullOrEmpty(c[0])||c[0]!.Length>4096)throw new AudiException("login_rejected");code=c[0]!;}
        await vault.Exchange(p.Profile,code,p.Verifier,context.RequestAborted);context.Response.Cookies.Delete("audi_login");return true;
    });}
    public static string ParseCallback(string input){if(input.Length>8192||!Uri.TryCreate(input,UriKind.Absolute,out var u)||u.GetLeftPart(UriPartial.Path)!=AudiProtocol.Redirect||u.Fragment!=""||u.UserInfo!="")throw new AudiException("callback_invalid");return u.Query;}
}
