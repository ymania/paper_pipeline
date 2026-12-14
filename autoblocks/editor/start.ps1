$ErrorActionPreference="Stop"
cd $PSScriptRoot
$file="$env:APPDATA\Autodesk\Revit\Addins\2024\AutoBlocksStudio-e355.addin"
if(Test-Path $file){throw "Studio manifest already exists"}
[xml]$xml='<RevitAddIns><AddIn Type="Command"><Text>AutoBlocks Studio</Text><Assembly>Studio.dll</Assembly><AddInId>0de603d1-5083-474e-8fe8-31bfa9b7e355</AddInId><FullClassName>Studio</FullClassName><VendorId>ABIM</VendorId></AddIn></RevitAddIns>'
$xml.RevitAddIns.AddIn.Assembly="$pwd\Studio.dll"
$xml.Save($file)
try{Start-Process "$env:REVIT2024_DIR\Revit.exe" -Wait}
finally{Remove-Item -LiteralPath $file}

