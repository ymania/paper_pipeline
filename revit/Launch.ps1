param([string]$Revit,[string]$Template)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
function Select-AutoBimFile($title,$filter){
 $dlg=New-Object System.Windows.Forms.OpenFileDialog
 $dlg.Title=$title
 $dlg.Filter=$filter
 if($dlg.ShowDialog() -ne 'OK'){throw 'Cancelled'}
 return $dlg.FileName
}
if(Test-Path $PSScriptRoot/Check-*){throw 'Use fresh directory'}
if(!$Revit){$Revit=@("$env:ProgramFiles\Autodesk\Revit 2024\Revit.exe") | Where-Object {Test-Path $_} | Select-Object -First 1}
if(!$Revit){$Revit=Select-AutoBimFile 'Choose Revit 2024' 'Revit|Revit.exe'}
if((Get-Item $Revit).VersionInfo.FileMajorPart -ne 24){throw 'Requires Revit 2024'}
if(!$Template){
 $roots=@("$env:ProgramData\Autodesk\RVT 2024\Templates")
 foreach($root in $roots){
  if(Test-Path $root){
   $Template=Get-ChildItem -LiteralPath $root -Recurse -Filter DefaultCHSCHS.rte -File -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
   if($Template){break}
  }
 }
}
if(!$Template){$Template=Select-AutoBimFile 'Choose an architectural template with hosted windows' 'Template|*.rte'}
$bin=Split-Path $Revit
$dest=Join-Path $PSScriptRoot ('Check-'+(Get-Date -Format yyyyMMdd-HHmmss))
New-Item -ItemType Directory -Path $dest | Out-Null
try {
Copy-Item "$PSScriptRoot\*.tsv" $dest
Set-Content "$dest\template.txt" (Resolve-Path $Template).Path -Encoding UTF8
$dll="$dest\Native.dll"
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /target:library /nologo "/out:$dll" "/reference:$bin\RevitAPI.dll" "/reference:$bin\RevitAPIUI.dll" /reference:System.Core.dll "/reference:$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\WPF\WindowsBase.dll" "$PSScriptRoot\Native.cs" 2>&1 | Tee-Object "$dest\compile.txt"
if($LASTEXITCODE -ne 0){throw 'Compiler failed. See compile.txt'}
$folder="$env:APPDATA\Autodesk\Revit\Addins\2024"
New-Item -ItemType Directory -Force $folder | Out-Null
$manifest="$folder\AutoBIM-$([guid]::NewGuid()).addin"
$xml=[xml](Get-Content "$PSScriptRoot\Native.addin" -Raw)
$xml.RevitAddIns.AddIn.Assembly=$dll
$xml.Save($manifest)
try {
 $proc=Start-Process $Revit -PassThru -WindowStyle Hidden
 Write-Host "Monitor Revit dialogs. Output: $dest"
  $deadline=(Get-Date).AddMinutes(6)
 while(!(Test-Path "$dest\result.txt")){
 if((Get-Date) -gt $deadline){throw "Timeout"}; if($proc.HasExited){throw 'Revit exited without a result'}
 Start-Sleep 2
 }
 Start-Sleep 1
 Get-Content "$dest\result.txt"

} finally {Remove-Item -LiteralPath $manifest}

} catch {
 $_.Exception.ToString() | Out-File "$dest\launcher-error.txt"
 throw
} finally {
 $logs=Get-ChildItem -LiteralPath $dest -File | Where-Object {$_.Name -in @('compile.txt','audit.txt','readback.tsv','motion.tsv','span.tsv','edits.tsv','result.txt','launcher-error.txt')}
 if($logs){Compress-Archive -LiteralPath $logs.FullName -DestinationPath "$dest\Diagnostics.zip"}
}
