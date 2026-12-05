[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Port,

    [ValidateSet('float', 'ptq8', 'ptq2', 'qat2')]
    [string[]]$Models = @('float', 'ptq8', 'ptq2', 'qat2'),

    [string]$BuildRoot = (Join-Path $env:TEMP 'team20-doorbell-build'),
    [string]$ArduinoCli = 'arduino-cli',
    [switch]$SkipRepeat
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) { throw 'Create the Python .venv first.' }
$BuildRoot = [IO.Path]::GetFullPath($BuildRoot)
if ($BuildRoot.Contains(',')) { throw 'Choose an Arduino build path without commas.' }

$sketch = Join-Path $BuildRoot 'doorbell_gesture'
$build = Join-Path $BuildRoot 'build'
$scratch = Join-Path $BuildRoot 'temp'
New-Item -ItemType Directory -Force -Path $sketch,$scratch | Out-Null
$env:TMP = $scratch
$env:TEMP = $scratch
$env:ARDUINO_BUILD_CACHE_PATH = Join-Path $BuildRoot 'cache'
$fqbn = 'esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,PSRAM=opi,FlashSize=16M,PartitionScheme=app3M_fat9M_16MB'

function Invoke-Checked {
    param([string]$File, [string[]]$Arguments)
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$File returned $LASTEXITCODE" }
}

Push-Location $root
try {
    Copy-Item -Path 'doorbell_gesture\*' -Destination $sketch -Force
    foreach ($model in $Models) {
        $archive = "model_$model.npz"
        Write-Host "Building and measuring $model on $Port"
        Invoke-Checked $python @('export_model.py', $archive, '--out', (Join-Path $sketch 'model.h'))
        Invoke-Checked $ArduinoCli @('compile', '--jobs', '6', '--fqbn', $fqbn, '--build-path', $build, $sketch)
        Invoke-Checked $ArduinoCli @('upload', '--fqbn', $fqbn, '--port', $Port, '--input-dir', $build, $sketch)
        Start-Sleep -Seconds 2
        Invoke-Checked $python @('board_link.py', '--port', $Port, 'info')
        Invoke-Checked $python @('-u', 'run_on_board.py', '--team', '20', '--port', $Port, '--expect', $archive)
        if (!$SkipRepeat) {
            Invoke-Checked $python @('-u', 'run_on_board.py', '--team', '20', '--port', $Port,
                '--expect', $archive, '--out', "bench_repeat/results_$model.json")
        }
        Copy-Item -LiteralPath (Join-Path $sketch 'model.h') -Destination 'doorbell_gesture\model.h' -Force
    }
} finally {
    Pop-Location
}
