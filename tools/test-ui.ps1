param([switch]$Guide,[string]$Package,[switch]$MeasureMemory,[switch]$Profile,[switch]$GpuRendering)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$t=if($env:ECHO_PILOT_BUILD){$env:ECHO_PILOT_BUILD}else{'F:\AI\tmp\echopilot2'}
$env:TEMP=$env:TMP=$t
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:PILOT_PYTHON="$t\env\Scripts\python.exe"
$env:PILOT_GUIDE_ONLY=if($Guide){'1'}else{'0'}
$env:PILOT_MEMORY_TEST=if($Profile){'1'}else{'0'}
$env:PILOT_TEST_GPU=if($GpuRendering){'1'}else{'0'}
$stage=Join-Path $t 'preview'
if (!$Package){
  New-Item $stage -ItemType Directory -Force | Out-Null
  foreach ($name in @('ui','art','data','engine','model','capture')){
    if(!(Test-Path "$stage\$name")) {New-Item -Path "$stage\$name" -ItemType Junction -Target "$root\$name" | Out-Null}
  }
  Get-ChildItem -Path $root -File -Filter '*.py' | Copy-Item -Destination $stage -Force
  & "$PSScriptRoot\build-host.ps1" -Dev -Destination $stage
}else{$stage=$Package}
$log="$stage\diagnostics\ui.txt"
$prior=if(Test-Path -LiteralPath $log){@(Get-Content -LiteralPath $log).Count}else{0}
$verify=Start-Process -FilePath "$stage\EchoPilot.exe" -ArgumentList '--test' -WorkingDirectory $stage -WindowStyle Hidden -PassThru
if ($MeasureMemory -or $Profile) {
  $clock=[System.Diagnostics.Stopwatch]::StartNew()
  $samples=@()
  while(!$verify.WaitForExit(350) -and $clock.Elapsed.TotalSeconds -lt 135){
    $rows=Get-CimInstance -ClassName Win32_Process -Property Name,ProcessId,ParentProcessId,PrivatePageCount -Filter "Name='msedgewebview2.exe' OR Name='EchoPilot.exe' OR Name='EchoCore.exe' OR Name='echo-solver.exe' OR Name='python.exe'"
    $tree=@([uint32]$verify.Id)
    do {
      $next=@($rows|Where-Object { $_.ParentProcessId -in $tree -and $_.ProcessId -notin $tree }|ForEach-Object { $_.ProcessId })
      $tree+=$next
    } while ($next.Count)
    $mine=@($rows|Where-Object {$_.ProcessId -in $tree})
    $total=($mine|Measure-Object -Property PrivatePageCount -Sum).Sum
    $web=($mine|Where-Object Name -eq 'msedgewebview2.exe'|Measure-Object -Property PrivatePageCount -Sum).Sum
    $core=($mine|Where-Object Name -in 'python.exe','EchoCore.exe'|Measure-Object -Property PrivatePageCount -Sum).Sum
    if(!(Test-Path -LiteralPath $log)){continue}
    $cases=@(Get-Content -LiteralPath $log -ErrorAction SilentlyContinue|Select-Object -Skip $prior)
    if($cases.Count -gt 0 -and $mine.Count -ge 6 -and $core -gt 0 -and !$verify.HasExited){
      $samples+=[pscustomobject]@{LastScreen=($cases[-1] -split ' ')[0];Processes=$mine.Count;PrivateMiB=[math]::Round($total/1MB,1);WebMiB=[math]::Round($web/1MB,1);CoreMiB=[math]::Round($core/1MB,1)}
    }
  }
  $samples | Format-Table -AutoSize
  $samples | Export-Csv -Path "$stage\diagnostics\memory.csv" -Encoding utf8NoBOM
  if($clock.Elapsed.TotalSeconds -ge 135 -and !$verify.HasExited){$verify.Kill();throw 'Measurement timed out.'}
}
if(!$verify.WaitForExit(135000)){$verify.Kill();throw 'UI inspection timed out.'}
if($verify.ExitCode -ne 0){
  foreach($n in 'diagnostics\failed.txt','test-error.txt','diagnostics\engine.log'){
    if(Test-Path "$stage\$n"){Get-Content "$stage\$n" -Tail 6}
  }
  throw "Desktop check exited $($verify.ExitCode)"
}
$results=@(Get-Content -LiteralPath $log|Select-Object -Skip $prior)
$expected=if($Guide -or $Profile){5}else{19}
if($results.Count -ne $expected){throw "Expected $expected fresh screen checks, got $($results.Count)"}
$results | ForEach-Object {($_ -split ' ')[0]+' OK'}
