param([string]$Python="python")
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
foreach ($item in @('../Journal/V9/input/regions.json','output/preview33/views.json')){
    if(!(Test-Path $item)){throw "Missing local case: $item"}
}
& $Python -m PyInstaller --noconfirm --windowed --onefile --name AutoBIM-Studio --distpath ../StudioRelease/Release50 --workpath ../StudioRelease/work50 --specpath ../StudioRelease --add-data "$pwd/jobs;jobs" --add-data "$pwd/revit/dsl/Native.cs;revit" --add-data "$pwd/revit/Native.addin;revit" --add-data "$pwd/revit/Launch.ps1;revit" --add-data "$pwd/../Journal/V9/input;f04" --add-data "$pwd/output/preview33;gaussian" --add-data "$pwd/output/hotel50;hotel50" "$pwd/desktop49.py"
exit $LASTEXITCODE
