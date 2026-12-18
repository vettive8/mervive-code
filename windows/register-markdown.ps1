# Advertise the existing launcher for Markdown without changing the default editor.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$exe = Join-Path $root 'Mervive Code.exe'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) {
    throw 'Build Mervive Code.exe with windows\build.ps1 first.'
}

function Set-ClassValue([string]$Path, [string]$Name, [string]$Value) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey("Software\Classes\$Path")
    try { $key.SetValue($Name, $Value) }
    finally { $key.Dispose() }
}

$app = 'Applications\Mervive Code.exe'
$id = 'MerviveCode.Markdown'
Set-ClassValue $app 'FriendlyAppName' 'Mervive Code'
Set-ClassValue "$app\SupportedTypes" '.md' ''
Set-ClassValue $id '' 'Markdown Document'
foreach ($class in @($app, $id)) {
    Set-ClassValue "$class\DefaultIcon" '' ('"{0}",0' -f $exe)
    Set-ClassValue "$class\shell\open\command" '' ('"{0}" "%1"' -f $exe)
}
Set-ClassValue '.md\OpenWithProgids' $id ''

if (-not ('Mervive.MerviveShell' -as [type])) {
    Add-Type -Name MerviveShell -Namespace Mervive -MemberDefinition @"
    [System.Runtime.InteropServices.DllImport("shell32.dll")]
    public static extern void SHChangeNotify(int change, uint flags, IntPtr a, IntPtr b);
"@
}
[Mervive.MerviveShell]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
