param([switch]$OnlyContent,[string]$Python='')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$t=if($env:ECHO_PILOT_BUILD){$env:ECHO_PILOT_BUILD}else{'F:\AI\tmp\echopilot2'}
if(!$Python){$Python=Join-Path $t 'env\Scripts\python.exe'}
$stage=Join-Path $t 'EchoPilot'
$env:TEMP=$env:TMP=$t
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:PYINSTALLER_CONFIG_DIR="$t\piconfig"
$env:PIP_CACHE_DIR="$t\pip-cache"
New-Item -ItemType Directory -Path $t,$stage -Force | Out-Null
if(!(Test-Path $Python)){throw "Set -Python to the Python 3.12 x64 venv containing requirements.txt."}
Push-Location $root
try {
  & $Python -B plans.py
  if ($LASTEXITCODE) { throw 'Guide validation failed.' }
  & $Python -B tools/icon.py
  if ($LASTEXITCODE) { throw 'Icon generation failed.' }
  if (!$OnlyContent) {
    $abi = & $Python -B -c "from pathlib import Path; import sys; print(Path(sys.base_prefix)/'python3.dll')"
    if (!(Test-Path -LiteralPath $abi)){throw "Missing CPython stable ABI required by windows_capture.pyd"}
    & $Python -B -m PyInstaller --noconfirm --onedir --console --noupx --name EchoCore --distpath "$t\dist" --workpath "$t\build" --specpath "$t" --add-binary "$($abi):." --collect-binaries onnxruntime --exclude-module onnxruntime.tools --exclude-module onnxruntime.transformers --exclude-module onnxruntime.quantization --exclude-module onnxruntime.datasets --exclude-module onnxruntime.backend --exclude-module tkinter --log-level WARN backend.py
    if ($LASTEXITCODE) { throw 'Python packaging failed.' }
    New-Item -ItemType Directory -Path "$stage\lib" -Force|Out-Null
    Copy-Item -Path "$t\dist\EchoCore\*" -Destination "$stage\lib" -Recurse -Force
  }
  if (!(Test-Path -LiteralPath "$stage\lib\EchoCore.exe")){throw 'Compile EchoCore before updating content.'}
  if (!(Test-Path -LiteralPath "$stage\lib\_internal\python3.dll")){throw 'CPython stable ABI was not included.'}
  foreach ($name in 'engine','model','art','ui','data','licenses','capture','examples') {
    New-Item -ItemType Directory -Path "$stage\$name" -Force|Out-Null
    Copy-Item -Path "$root\$name\*" -Destination "$stage\$name" -Recurse -Force
  }
  foreach($name in 'IMPORTS.md','README.md','使用说明.txt','NOTICE.md','VERSION') {
    if(Test-Path "$root\$name"){Copy-Item -LiteralPath "$root\$name" -Destination "$stage" -Force}
  }
  & "$root\tools\build-host.ps1" -Destination $stage
  $size=(Get-ChildItem $stage -Recurse -File |Measure-Object -Property Length -Sum).Sum
  Write-Output ('Portable stage {0:N1} MiB in {1}' -f ($size/1MB),$stage)
} finally {Pop-Location}

