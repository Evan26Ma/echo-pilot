using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using System.Reflection;
[assembly: AssemblyTitle("声骸工坊 · Echo Pilot")]
[assembly: AssemblyProduct("Echo Pilot")]
[assembly: AssemblyDescription("鸣潮角色配装、声骸评分和窗口强化助手")]
[assembly: AssemblyVersion("2.2.2.0")]
internal class Pilot : Form {
    const string Url = "https://pilot.local/index.html";
    static readonly string Dir = AppDomain.CurrentDomain.BaseDirectory;
    static readonly Encoding Utf = new UTF8Encoding(false);
    readonly WebView2 ui = new WebView2();
    readonly bool testing;
    readonly string data;
    Process bridge;
    IntPtr job;
    volatile bool closing;
    bool loaded;
    bool active;
    string lastError = "";
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h,int key,ref int v,int len);
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode)] static extern IntPtr CreateJobObject(IntPtr attr,string name);
    [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr h,int kind,byte[] info,int size);
    [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr h,IntPtr p);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    protected override bool ShowWithoutActivation { get { return testing; } }
    public Pilot(bool verify) {
        testing=verify;
        data=Path.Combine(Dir, testing ? "diagnostics" : "user");
        Directory.CreateDirectory(data);
        string tmp=Path.Combine(data,"temp");
        Directory.CreateDirectory(tmp);
        foreach(string key in new string[]{"TEMP","TMP","XDG_CACHE_HOME","PYTHONPYCACHEPREFIX"})
            Environment.SetEnvironmentVariable(key,tmp);
        Environment.SetEnvironmentVariable("WEBVIEW2_USER_DATA_FOLDER",Path.Combine(data,"view"));
        Environment.SetEnvironmentVariable("PYTHONDONTWRITEBYTECODE","1");
        Environment.SetEnvironmentVariable("PYTHONUTF8","1");
        Text="声骸工坊   ·   Echo Pilot";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor=Color.FromArgb(9,11,15);
        ui.DefaultBackgroundColor=BackColor;
        ui.Dock=DockStyle.Fill;
        ui.AllowExternalDrop=false;
        Controls.Add(ui);
        AutoScaleMode=AutoScaleMode.None;
        var screen=Screen.FromPoint(Cursor.Position).WorkingArea;
        float scale;
        using(var g=CreateGraphics()) scale=g.DpiX/96f;
        StartPosition=FormStartPosition.Manual;
        int width=Math.Min((int)(1380*scale),screen.Width-44);
        int height=Math.Min((int)(884*scale),screen.Height-40);
        MinimumSize=new Size(Math.Min((int)(920*scale),width),Math.Min((int)(620*scale),height));
        Size=new Size(width,height);
        Location=new Point(screen.Left+(screen.Width-Width)/2,screen.Top+(screen.Height-Height)/2);
        if(verify) {
            ShowInTaskbar=false;
            MinimumSize=new Size(400,320);
            Location=new Point(-20000,-20000);
            ClientSize=new Size((int)(1380*scale),(int)(860*scale));
        }
        Shown+=OnOpen;
        FormClosing+=OnClosing;
        Activated+=delegate {active=true; MemoryTarget();};
        Deactivate+=delegate {active=false; MemoryTarget();};
        Resize+=delegate { MemoryTarget(); };
    }
    // Don't suspend WebView while the user is watching a video. Progress, the
    // stop button and the game worker must stay live even when we are inactive.
    void MemoryTarget() {
        if (testing || closing || !loaded) return;
        SetMemoryLevel(ui.CoreWebView2,!active || WindowState==FormWindowState.Minimized);
    }
    static void SetMemoryLevel(CoreWebView2 web,bool low) {
        if(web==null)return;
        try { web.MemoryUsageTargetLevel=low?CoreWebView2MemoryUsageTargetLevel.Low:CoreWebView2MemoryUsageTargetLevel.Normal; }
        catch(NotImplementedException) {} // older Evergreen runtime
        catch(COMException) {}
        catch(InvalidOperationException) {}
    }
    void OnClosing(object sender,FormClosingEventArgs e) {
        closing=true;
        if(bridge!=null) {
            try { bridge.StandardInput.Close(); } catch {}
            try { if (!bridge.WaitForExit(1200)) bridge.Kill(); } catch {}
            bridge.Dispose();
        }
        if(job!=IntPtr.Zero) { CloseHandle(job); job=IntPtr.Zero; }
        ui.Dispose();
    }
    void Error(string message) {
        if(closing) return;
        if(testing) { File.WriteAllText(Path.Combine(data,"failed.txt"),message,Utf); Environment.ExitCode=1; }
        else MessageBox.Show(this,message,"声骸工坊",MessageBoxButtons.OK,MessageBoxIcon.Warning);
        Close();
    }
    void StartEngine() {
        var info=new ProcessStartInfo(Path.Combine(Dir,"lib","EchoCore.exe"),testing?"--test":"");
#if DEVELOPMENT
        if(!File.Exists(info.FileName)) {
            info.FileName=Environment.GetEnvironmentVariable("PILOT_PYTHON");
            info.Arguments="-B -u "+(char)34+Path.Combine(Dir,"backend.py")+(char)34+" "+info.Arguments;
        }
#endif
        info.WorkingDirectory=Dir;
        info.CreateNoWindow=true;
        info.UseShellExecute=false;
        info.RedirectStandardInput=info.RedirectStandardOutput=info.RedirectStandardError=true;
        info.StandardOutputEncoding=Utf;
        info.StandardErrorEncoding=Utf;
        info.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";
        info.EnvironmentVariables["PILOT_HOME"]=Dir.TrimEnd('\\');
        bridge=new Process { StartInfo=info, EnableRaisingEvents=true };
        bridge.OutputDataReceived+=delegate(object s,DataReceivedEventArgs ev) {
            var raw=ev.Data;
            if (!closing&&!String.IsNullOrEmpty(raw)) {
                try { BeginInvoke((Action)delegate {
                    if (!closing&&loaded&&ui.CoreWebView2.Source==Url) ui.CoreWebView2.PostWebMessageAsJson(raw);
                }); } catch (InvalidOperationException) {}
            }
        };
        bridge.ErrorDataReceived+=delegate(object s,DataReceivedEventArgs ev) {
            if(!String.IsNullOrEmpty(ev.Data)) {
                lastError=ev.Data;
                if(testing) File.AppendAllText(Path.Combine(data,"engine.log"),ev.Data+"\n",Utf);
            }
        };
        bridge.Exited+=delegate {
            if(!closing) try { BeginInvoke((Action)delegate { Error("本地引擎已退出。请检查 lib、model 和 engine 目录是否完整。\n"+lastError); }); } catch(InvalidOperationException){}
        };
        job=CreateJobObject(IntPtr.Zero,null);
        // x64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION. LimitFlags at byte offset 16.
        byte[] flags=new byte[144];
        Buffer.BlockCopy(BitConverter.GetBytes(0x2000),0,flags,16,4);
        if(job==IntPtr.Zero || !SetInformationJobObject(job,9,flags,flags.Length))
            throw new Exception("无法创建受控的本地进程组。");
        bridge.Start();
        if(!AssignProcessToJobObject(job,bridge.Handle)) throw new Exception("无法安全管理本地引擎。");
        bridge.BeginOutputReadLine(); bridge.BeginErrorReadLine();
    }
    void Relay(string line) {
        if(closing) return;
        try {
            var bytes=Utf.GetBytes(line+"\n");
            var pipe=bridge.StandardInput.BaseStream;
            pipe.Write(bytes,0,bytes.Length);pipe.Flush();
        } catch(Exception e) { if(!closing) Error("本地通道已断开。\n"+e.Message); }
    }
    async void OnOpen(object sender,EventArgs e) {
        try {
            int on=1, tint=0x000F0B09;
            DwmSetWindowAttribute(Handle,20,ref on,4);
            DwmSetWindowAttribute(Handle,35,ref tint,4);
            StartEngine();
            string flags="--disable-background-networking --disable-sync --disable-component-update --disk-cache-size=8388608";
            // Software compositing keeps the small static UI off the game's GPU.
            if(!testing || Environment.GetEnvironmentVariable("PILOT_TEST_GPU")!="1")flags+=" --disable-gpu";
            var options=new CoreWebView2EnvironmentOptions(flags);
            var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(data,"view"),options);
            if(closing) return;
            await ui.EnsureCoreWebView2Async(env);
            var w=ui.CoreWebView2;
            w.SetVirtualHostNameToFolderMapping("pilot.local",Path.Combine(Dir,"ui"),CoreWebView2HostResourceAccessKind.Deny);
            w.SetVirtualHostNameToFolderMapping("art.pilot.local",Path.Combine(Dir,"art"),CoreWebView2HostResourceAccessKind.DenyCors);
            w.Settings.AreDevToolsEnabled=false;
            w.Settings.AreBrowserAcceleratorKeysEnabled=false;
            w.Settings.IsStatusBarEnabled=false;
            w.Settings.AreDefaultContextMenusEnabled=false;
            w.Settings.AreHostObjectsAllowed=false;
            w.Settings.IsZoomControlEnabled=false;
            w.Settings.IsPinchZoomEnabled=false;
            w.Settings.IsSwipeNavigationEnabled=false;
            w.Settings.IsPasswordAutosaveEnabled=false;
            w.Settings.IsGeneralAutofillEnabled=false;
            w.NewWindowRequested+=(o,n)=>n.Handled=true;
            w.NavigationStarting+=(o,n)=>{if(n.Uri!=Url || loaded) n.Cancel=true;else {loaded=true;MemoryTarget();}};
            w.PermissionRequested+=(o,n)=>n.State=CoreWebView2PermissionState.Deny;
            w.DownloadStarting+=(o,n)=>n.Cancel=true;
            w.ProcessFailed+=(o,n)=>{if(!closing) Error("显示组件意外退出，已取消当前任务。请重新打开工坊。");};
            w.WebMessageReceived+=(o,n)=>{
                if(n.Source!=Url || w.Source!=Url) return;
                var json=n.WebMessageAsJson;
                if(json.Length>36000000 || !json.StartsWith("{")) return;
                Relay(json);
            };
            w.Navigate(Url);
            if(testing) await ScreenTests(w);
        } catch(Exception err) { if(!closing) Error("无法启动。请确认 WebView2 运行时已安装，并把工坊保存在可写目录。\n"+err.ToString()); }
    }
    async Task ScreenTests(CoreWebView2 w) {
        for(int i=0;i<200;++i) {
            await Task.Delay(120);
            if(await w.ExecuteScriptAsync("Boolean(window.pilotReady)")=="true") break;
            if(i==199) throw new Exception("初始化超时 "+await w.ExecuteScriptAsync("document.body.innerText.slice(0,1000)"));
        }
        bool profile=Environment.GetEnvironmentVariable("PILOT_MEMORY_TEST")=="1";
        string[] cases=profile ? new string[]{"overview","score","ocr","verify"} :
            Environment.GetEnvironmentVariable("PILOT_GUIDE_ONLY")=="1" ?
            new string[]{"overview","team","small","narrow","verify"} :
            new string[]{"overview","lookup","team","practice","score","import","library","groups","pick","fit","faces","automation","small","smallScore","smallAuto","narrow","review","ocr","verify"};
        foreach(var name in cases) {
            if(name=="small")ClientSize=new Size(1120,700);
            if(name=="narrow")ClientSize=new Size(912,600);
            if(!profile && name=="verify")ClientSize=new Size(1380,860);
            await w.ExecuteScriptAsync("window.pilotCheck('"+name+"')");
            string state="";
            for(int i=0;i<250;++i) {
                await Task.Delay(100);
                state=await w.ExecuteScriptAsync("window.checkState");
                if(state!="\"busy\"") break;
            }
            if(state!="\"ok\"") throw new Exception(name+" "+state+" "+await w.ExecuteScriptAsync("JSON.stringify(window.pilotIssues())+' '+document.body.innerText.slice(0,1000)"));
            await Task.Delay(430);
            var result=await w.ExecuteScriptAsync("JSON.stringify({viewport:[innerWidth,innerHeight],issues:window.pilotIssues(),screen:document.body.innerText.slice(0,170)})");
            File.AppendAllText(Path.Combine(data,"ui.txt"),name+" "+result+"\n",Utf);
            if(profile) {
                await Task.Delay(3500);
                continue;
            }
            using(var f=File.Create(Path.Combine(data,name+".png")))
                await w.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,f);
        }
        if(profile) {
            SetMemoryLevel(w,true);
            File.AppendAllText(Path.Combine(data,"ui.txt"),"inactive low\n",Utf);
            await Task.Delay(4800);
        }
        File.WriteAllText(Path.Combine(data,"passed.txt"),"OK",Utf);
        Close();
    }
    [STAThread] static void Main(string[] args) {
        bool verify=Array.IndexOf(args,"--test")>=0;
        bool first=false;
        using(var gate=new Mutex(true,"Local\\EchoPilot_2_0"+(verify?"_test":""),out first)){
            if(!first) {
                if(!verify) MessageBox.Show("声骸工坊已打开。请从任务栏切回，无需重复启动。","Echo Pilot");
                Environment.ExitCode=2;return;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            try { Application.Run(new Pilot(verify)); }
            catch(Exception e) {
                Environment.ExitCode=1;
                if(!verify) MessageBox.Show("启动失败。请检查文件夹写入权限。\n"+e.Message,"Echo Pilot");
                else File.WriteAllText(Path.Combine(Dir,"test-error.txt"),e.ToString(),Utf);
            } finally {gate.ReleaseMutex();}
        }
    }
}

