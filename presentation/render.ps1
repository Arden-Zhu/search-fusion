# Render every slide of a .pptx to PNG through the installed PowerPoint (for checking only).
# Usage:  powershell -File presentation/render.ps1 -Deck presentation/search_fusion.pptx -Out <folder>
# Attaches to a running PowerPoint if there is one and leaves it running; otherwise starts and quits its own.
param(
  [Parameter(Mandatory = $true)][string]$Deck,
  [Parameter(Mandatory = $true)][string]$Out,
  [int]$Width = 1600,
  [int]$Height = 900
)
$deckPath = (Resolve-Path $Deck).Path
New-Item -ItemType Directory -Force $Out | Out-Null
Get-ChildItem $Out -Filter "slide-*.png" -ErrorAction SilentlyContinue | Remove-Item -Force
$before = @(Get-Process POWERPNT -ErrorAction SilentlyContinue).Count
$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Open($deckPath, $true, $false, $false)   # ReadOnly, Untitled=false, WithWindow=false
$n = $pres.Slides.Count
foreach ($i in 1..$n) {
  $name = "slide-{0:D2}.png" -f $i
  $pres.Slides.Item($i).Export((Join-Path (Resolve-Path $Out).Path $name), "PNG", $Width, $Height)
}
$pres.Close()
if ($before -eq 0) { $app.Quit() }
[System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
"rendered $n slides of $Deck to $Out"
