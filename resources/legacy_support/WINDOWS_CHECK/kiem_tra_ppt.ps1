param([Parameter(Mandatory=$true)][string]$Project)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$deckPath = (Get-ChildItem -LiteralPath (Join-Path $Project 'OUTPUT') -Recurse -Filter 'SLIDE_3_ACO.pptx' | Select-Object -First 1).FullName
if (-not $deckPath) { throw 'Cannot locate SLIDE_3_ACO.pptx' }
$expected=@{}
$archive=[IO.Compression.ZipFile]::OpenRead($deckPath)
try {
 for ($i=1;$i -le 63;$i++) {
  $entry=$archive.GetEntry("ppt/slides/slide$i.xml")
  $reader=New-Object IO.StreamReader($entry.Open())
  try {[xml]$xml=$reader.ReadToEnd()}finally{$reader.Dispose()}
  $ns=New-Object System.Xml.XmlNamespaceManager($xml.NameTable)
  $ns.AddNamespace('p','http://schemas.openxmlformats.org/presentationml/2006/main')
  $expected[$i]=$xml.SelectNodes('//p:timing//p:cTn[@nodeType="clickEffect"]',$ns).Count
 }
}finally{$archive.Dispose()}
$pp=$null;$deck=$null;$show=$null;$bad=0
try{
 $pp=New-Object -ComObject PowerPoint.Application
 for($i=1;$i -le $pp.Presentations.Count;$i++){
  if($pp.Presentations.Item($i).FullName -eq $deckPath){throw 'Close the selected slide deck in PowerPoint first; no user files will be closed.'}
 }
 $deck=$pp.Presentations.Open($deckPath,-1,0,-1)
 if($deck.Slides.Count -ne 63){throw "Expected 63 slides, found $($deck.Slides.Count)"}
 $show=$deck.SlideShowSettings.Run();Start-Sleep -Milliseconds 800
 for($i=1;$i -le 63;$i++){
  $show.View.GotoSlide($i,-1);Start-Sleep -Milliseconds 350
  $actual=$show.View.GetClickCount()
  $num=$expected[$i]
  if($actual -ne $num){Write-Output "CHECK slide $i : PowerPoint reports $actual vs script $num";$bad++}else{Write-Output "PASS slide $i : $actual click groups"}
 }
 if($bad -gt 0){Write-Output "REVIEW: $bad click-count differences. Check slide show manually.";exit 1}
 Write-Output 'PASS: PowerPoint slideshow opened; 63 slide click counts agree. Actual visual timing/transition must still be checked manually using F5.'
}finally{
 if($null -ne $show){try{$show.View.Exit()}catch{}}
 if($null -ne $deck){try{$deck.Close()}catch{}}
 # Do not quit PowerPoint or close any unrelated user presentation.
}
