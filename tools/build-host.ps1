param([string] $Destination = '',[switch] $Dev)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cache=if($env:ECHO_PILOT_BUILD){$env:ECHO_PILOT_BUILD}else{'F:\AI\tmp\echopilot2'}
$env:TEMP = $env:TMP = $cache
if(!$Destination){$Destination=Join-Path $cache 'test'}
$web = Join-Path $cache 'wvsdk'
New-Item -Path $Destination,$cache -ItemType Directory -Force | Out-Null
if (!(Test-Path "$web\lib\net462\Microsoft.Web.WebView2.Core.dll")) {
  curl.exe -fsSL 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.2957.106/microsoft.web.webview2.1.0.2957.106.nupkg' -o "$cache\sdk.zip"
  if ($LASTEXITCODE -ne 0) { throw 'WebView2 SDK package unavailable.' }
  Expand-Archive -LiteralPath "$cache\sdk.zip" -DestinationPath $web -Force
}
$refs = @('Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll')
$opts = @('/nologo','/platform:x64','/target:winexe','/optimize+','/codepage:65001','/r:System.Windows.Forms.dll','/r:System.Drawing.dll',"/win32manifest:$root\native\app.manifest","/out:$Destination\EchoPilot.exe")
if ($Dev) { $opts += '/define:DEVELOPMENT' }
if (Test-Path "$root\native\icon.ico") { $opts += "/win32icon:$root\native\icon.ico" }
foreach ($ref in $refs) {
    Copy-Item -LiteralPath "$web\lib\net462\$ref" -Destination $Destination -Force
    $opts += "/r:$Destination\$ref"
}
Copy-Item -LiteralPath "$web\runtimes\win-x64\native\WebView2Loader.dll" -Destination $Destination -Force
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" @opts "$root\native\Pilot.cs"
if ($LASTEXITCODE -ne 0) { throw 'Native build failed' }
Get-Item -LiteralPath "$Destination\EchoPilot.exe" | Select-Object FullName,Length

