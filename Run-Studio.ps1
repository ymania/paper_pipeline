param([Parameter(Mandatory)][string]$Photos,[string]$Python="python",
 [string]$Config="$PSScriptRoot/studio/scenes.json",[switch]$BuildRvt,
 [string]$Revit,[string]$Template,[string]$FamilyTemplate)
$ErrorActionPreference="Stop"
$Photos=(Resolve-Path -LiteralPath $Photos).Path
$Config=(Resolve-Path -LiteralPath $Config).Path
if($BuildRvt){
 foreach($file in @($Revit,$Template,$FamilyTemplate)){
  if(!$file -or !(Test-Path -LiteralPath $file -PathType Leaf)){throw "Provide Revit, Template and FamilyTemplate paths"}
 }
 $Revit=(Resolve-Path -LiteralPath $Revit).Path
 $Template=(Resolve-Path -LiteralPath $Template).Path
 $FamilyTemplate=(Resolve-Path -LiteralPath $FamilyTemplate).Path
}
Push-Location $PSScriptRoot
try {
 $out=Join-Path $PSScriptRoot ("output/"+[guid]::NewGuid())
 New-Item -ItemType Directory -Force output | Out-Null
 Write-Output $out
 & $Python -m studio $out --config $Config --root $Photos
 if($LASTEXITCODE){throw "Vision failed"}
 if($BuildRvt){
  Copy-Item revit/Native.cs,revit/Native.addin,revit/Launch.ps1 $out
  Set-Content "$out/family.tsv" $FamilyTemplate -Encoding UTF8
  & "$out/Launch.ps1" -Revit $Revit -Template $Template
  $check=(Get-Item "$out/Check-*").FullName
  foreach($module in "studio.audit_types","studio.audit_motion","studio.audit_span"){
   & $Python -m $module $check
   if($LASTEXITCODE){throw "Failed $module"}
  }
 }
} finally {Pop-Location}
