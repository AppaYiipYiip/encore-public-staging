# Frees a Flutter SDK whose tool lock is stuck, before an APK build (the owner's rule, 30 Nov 2026).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools/clean-flutter.ps1            (does it)
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools/clean-flutter.ps1 -DryRun    (only says what it would do)
#
# It stops ONLY processes of the Flutter TOOL of this SDK (the ones that hold the lock): never other Java, Dart or Gradle programs, and not an editor's Dart analysis server.
# It stops a build or a test run of this SDK that is still going: that is the point. Lock files are removed only when no such process is left.
param(
    [switch]$DryRun,
    [string]$FlutterRoot = $(if ($env:FLUTTER_ROOT) { $env:FLUTTER_ROOT } else { 'C:\dev\flutter' })
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path (Join-Path $FlutterRoot 'bin\flutter.bat'))) {
    Write-Host "No Flutter SDK at $FlutterRoot (set FLUTTER_ROOT or pass -FlutterRoot)."
    exit 1
}
$root = (Resolve-Path $FlutterRoot).Path.TrimEnd('\')

function Get-FlutterToolProcess {
    # The tool is a Dart program started with ...\flutter_tools.snapshot, wrapped by a cmd.exe that runs ...\bin\flutter.bat. Both name this SDK in their command line.
    Get-CimInstance Win32_Process |
        Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine } |
        Where-Object {
            $line = $_.CommandLine.Replace('/', '\')
            $mine = $line.IndexOf($root, [System.StringComparison]::OrdinalIgnoreCase) -ge 0
            $mine -and (($_.Name -in 'dart.exe', 'dartvm.exe' -and $line -match 'flutter_tools\.snapshot') -or ($_.Name -eq 'cmd.exe' -and $line -match 'bin\\flutter(\.bat)?\b'))
        }
}

$found = @(Get-FlutterToolProcess)
foreach ($p in $found) {
    Write-Host ("{0} Flutter tool process {1} ({2})" -f $(if ($DryRun) { 'Would stop' } else { 'Stopping' }), $p.ProcessId, $p.Name)
    if (-not $DryRun) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
}
if ($found.Count -eq 0) { Write-Host 'No Flutter tool process of this SDK is running.' }
if (-not $DryRun -and $found.Count -gt 0) { Start-Sleep -Seconds 2 }

if (-not $DryRun -and @(Get-FlutterToolProcess).Count -gt 0) {
    Write-Host 'A Flutter tool process of this SDK is still running; the lock files were left in place.'
    exit 1
}
foreach ($name in 'lockfile', 'flutter.bat.lock') {
    $lock = Join-Path $root "bin\cache\$name"
    if (-not (Test-Path $lock)) { continue }
    if ($DryRun) { Write-Host "Would remove $lock"; continue }
    try { Remove-Item $lock -Force; Write-Host "Removed $lock" }
    catch { Write-Host "Could not remove $lock : $($_.Exception.Message)"; exit 1 }
}
Write-Host 'Done.'
