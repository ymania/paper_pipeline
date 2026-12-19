param([string]$Revit)
$ErrorActionPreference='Stop'
if(!$Revit){$Revit=@("$env:ProgramFiles\Autodesk\Revit 2024\Revit.exe","$HOME\Downloads\YINGYONG\cad\Revit 2024\Revit.exe")|Where-Object {Test-Path $_}|Select-Object -First 1}
if(!$Revit -or (Get-Item $Revit).VersionInfo.FileMajorPart -ne 24){throw 'Specify -Revit path to Revit 2024'}
$bin=Split-Path $Revit
$model=(Resolve-Path "$PSScriptRoot/Court44.rvt").Path
$dest=New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("AutoBIM44-"+[guid]::NewGuid()))
Copy-Item "$PSScriptRoot/links.tsv" $dest.FullName
New-Item -ItemType File -Path "$dest/claimed.lock"|Out-Null
$dll="$dest/Native.dll"
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /target:library /nologo "/out:$dll" "/reference:$bin\RevitAPI.dll" "/reference:$bin\RevitAPIUI.dll" /reference:System.Core.dll "/reference:$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\WPF\WindowsBase.dll" "$PSScriptRoot\Native.cs"
if($LASTEXITCODE){throw 'Compile failed'}
$xml=[xml](Get-Content "$PSScriptRoot/Native.addin" -Raw)
$xml.RevitAddIns.AddIn.Assembly=$dll
$manifest="$env:APPDATA\Autodesk\Revit\Addins\2024\Court-$([guid]::NewGuid()).addin"
try {
 $xml.Save($manifest)
 $proc=Start-Process $Revit -ArgumentList ('"'+$model+'"') -PassThru
 $deadline=(Get-Date).AddMinutes(4)
 while(!(Test-Path "$dest/ready.txt")){
  if($proc.HasExited -or (Get-Date) -gt $deadline){throw 'AxisSync not confirmed'}
  Start-Sleep 2
 }
 Write-Host "AxisSync loaded. Move a grid in AB-Frame."
}finally{if(Test-Path $manifest){Remove-Item -LiteralPath $manifest}}
