@echo off
setlocal DisableDelayedExpansion
title Downloads Organizer
set "DO_SCRIPT=%~f0"
set "DO_MODE=direct"
if not "%~1"=="" set "DO_MODE=menu"
if /i "%~n0"=="Organizer-Menu" set "DO_MODE=menu"
if /i "%~1"=="watch" set "DO_MODE=watch"
if /i "%~1"=="selftest" set "DO_MODE=selftest"
pushd "%SystemRoot%\System32"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -Command "$text=[IO.File]::ReadAllText($env:DO_SCRIPT); & ([scriptblock]::Create(($text -split '(?m)^:POWERSHELL_START\r?$',2)[1]))"
set "rc=%errorlevel%"
popd
if "%DO_MODE%"=="menu" pause
exit /b %rc%
:POWERSHELL_START
$ErrorActionPreference='Stop'
$types=@{}
$rules=@{
 Software='exe msi iso msix msixbundle appx apk dmg deb rpm'
 Photos='jpg jpeg png gif heic heif webp avif bmp tif tiff svg raw dng ico'
 Documents='pdf doc docx xls xlsx ppt pptx csv txt rtf odt ods odp epub md'
 Compressed='zip rar 7z gz tgz tar bz2 xz zst'
 Videos='mp4 mkv mov webm avi wmv m4v flv mpeg mpg'
 Music='mp3 wav aac flac m4a ogg opus wma'
 Design='psd eps ai fig blend dwg stl'
 Fonts='ttf otf woff woff2'
 Code='py js ts java c cpp h cs php html css sql ipynb'
}
foreach($category in $rules.Keys){foreach($ext in $rules[$category].Split(' ')){$types[".$ext"]=$category}}
$skip=[IO.FileAttributes]'Hidden,System,ReadOnly,ReparsePoint,Offline'
$pending=@{}
$baseline=@{}
$delay=30
function Safe-Directory($path){
 if(-not [IO.Directory]::Exists($path)){return $false}
 return -not ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)
}
function Stamp($file){
 $file.Refresh()
 return "$($file.Length)/$($file.LastWriteTimeUtc.Ticks)/$($file.CreationTimeUtc.Ticks)"
}
function Eligible($f){
 $f.Refresh()
 return ($f.Exists -and $types.ContainsKey($f.Extension) -and $f.Name -notmatch '^[.~$]|\.(part|partial|tmp|crdownload|download)\.' -and -not ($f.Attributes -band $skip) -and $f.Length -gt 0)
}
function Files {
 if(-not (Safe-Directory $root)){throw 'Downloads unavailable or redirected through a link.'}
 foreach($f in ([IO.DirectoryInfo]$root).EnumerateFiles()){
  try{if(Eligible $f){$f}}catch{continue}
 }
}
function Unlocked($f){
 try{$stream=[IO.File]::Open($f.FullName,'Open','Read','None');$stream.Dispose();return $true}catch{return $false}
}
function Snapshot {
 $rows=@(foreach($f in Files){[pscustomobject]@{name=$f.Name;stamp=(Stamp $f)}})
 $temp=Join-Path $homeDir ([guid]::NewGuid().ToString()+'.tmp')
 $json=ConvertTo-Json -InputObject @{folder=$root;files=$rows} -Depth 5 -Compress
 [IO.File]::WriteAllText($temp,$json)
 if([IO.File]::Exists($snap)){[IO.File]::Replace($temp,$snap,(Join-Path $homeDir 'previous.json'))}else{[IO.File]::Move($temp,$snap)}
}
function Load-Baseline {
 $baseline.Clear()
 $cfg=ConvertFrom-Json -InputObject ([IO.File]::ReadAllText($snap))
 if($cfg.folder -ne $root){throw 'Downloads location changed. Turn auto mode off and enable it again.'}
 foreach($r in $cfg.files){$baseline[$r.name]=$r.stamp}
}
function Plan($auto){
 $reserved=@{};$now=[DateTime]::UtcNow
 foreach($f in Files){
  $key=$f.Name;$sig=Stamp $f
  if($auto){
   if($baseline.ContainsKey($key)){continue}
   if($pending[$key].sig -ne $sig){$pending[$key]=@{sig=$sig;since=$now};continue}
   if(($now-$pending[$key].since).TotalSeconds -lt $delay){continue}
  }
  if(-not (Unlocked $f)){continue}
  $cat=$types[$f.Extension]
  $dir=Join-Path $root $cat
  if((Test-Path -LiteralPath $dir) -and -not (Safe-Directory $dir)){continue}
  $dst=Join-Path $dir $key;$i=1
  while($reserved[$dst] -or (Test-Path -LiteralPath $dst)){
   $i++;$dst=Join-Path $dir ("{0} ({1}){2}" -f [IO.Path]::GetFileNameWithoutExtension($key),$i,$f.Extension)
  }
  $reserved[$dst]=$true
  [pscustomobject]@{name=$key;cat=$cat;dest=[IO.Path]::GetFileName($dst);stamp=$sig}
 }
}
function Record($id,$op,$r){
 $line=ConvertTo-Json -Compress -InputObject @{batch=$id;action=$op;item=$r}
 [IO.File]::AppendAllText($log,$line+[Environment]::NewLine)
}
function Transfer($id,$r,$reverse){
 $cat=$types[[IO.Path]::GetExtension($r.name)]
 if(!$cat -or $cat -cne $r.cat){throw 'Invalid category'}
 foreach($n in @($r.name,$r.dest)){
  if(!$n -or $n -ne [IO.Path]::GetFileName($n) -or $n -match '[:/\\]|[ .]$'){throw 'Invalid name'}
 }
 $stem=[regex]::Escape([IO.Path]::GetFileNameWithoutExtension($r.name))
 $end=[regex]::Escape([IO.Path]::GetExtension($r.name))
 if($r.dest -notmatch ('^'+$stem+'( \([0-9]+\))?'+$end+'$')){throw 'Unexpected destination'}
 if(-not (Safe-Directory $root)){throw 'Folder unavailable'}
 $dir=Join-Path $root $cat
 if(!$reverse){[void][IO.Directory]::CreateDirectory($dir)}
 if(-not (Safe-Directory $dir)){throw 'Linked or missing category folder'}
 $src=Join-Path $root $r.name;$dst=Join-Path $dir $r.dest
 if($reverse){$src,$dst=$dst,$src}
 $f=[IO.FileInfo]$src
 if(!(Eligible $f) -or (Stamp $f) -ne $r.stamp -or !(Unlocked $f)){throw 'File missing, changed or busy'}
 if(Test-Path -LiteralPath $dst){throw 'Destination occupied'}
 if(!$reverse){Record $id 'planned' $r}
 [IO.File]::Move($src,$dst)
 if($reverse){Record $id 'undo' $r}else{Record $id 'moved' $r}
 Write-Host "  $src -> $dst" -ForegroundColor Green
}
function Apply-List($rows){
 $id=[guid]::NewGuid().ToString()
 foreach($r in $rows){
  try{Transfer $id $r $false;$pending.Remove($r.name)}
  catch{Write-Warning "$($r.name): $_"}
 }
 return $id
}
function Undo-Last($confirm){
 if(!(Test-Path -LiteralPath $log)){Write-Host 'No history yet.';return}
 $active=[ordered]@{}
 foreach($line in [IO.File]::ReadLines($log)){
  $entry=ConvertFrom-Json -InputObject $line
  $key=$entry.batch+'|'+$entry.item.name
  if($entry.action -eq 'moved'){$active[$key]=$entry}
  if($entry.action -eq 'undo'){$active.Remove($key)}
 }
 if(!$active.Count){Write-Host 'Nothing to restore.';return}
 $last=@($active.Values)[-1].batch
 $rows=@($active.Values|Where-Object {$_.batch -eq $last})
 foreach($e in $rows){Write-Host "Restore $($e.item.cat)\$($e.item.dest) -> $($e.item.name)"}
 if($confirm -and (Read-Host 'Type UNDO to restore') -ne 'UNDO'){return}
 foreach($e in $rows){try{Transfer $last $e.item $true}catch{Write-Warning "$_"}}
}
function Watch($rounds=0) {
 if(!(Test-Path -LiteralPath $flag)){return}
 $session=[IO.File]::ReadAllText($flag)
 $handle=[IO.File]::Open((Join-Path $homeDir 'watch.lock'),'OpenOrCreate','ReadWrite','None')
 try{
  Load-Baseline
  Write-Host "Watching $root - minimize this window. Use option 3 to turn off."
  while((Test-Path -LiteralPath $flag) -and [IO.File]::ReadAllText($flag) -eq $session){
   $rows=@(Plan $true)
   if($rows.Count -and (Test-Path -LiteralPath $flag) -and [IO.File]::ReadAllText($flag) -eq $session){[void](Apply-List $rows)}
   if($rounds -gt 0){$rounds--;if($rounds -eq 0){break}}
   Start-Sleep -Seconds 5
  }
 }finally{$handle.Dispose()}
}
function Init-Paths {
 [void][IO.Directory]::CreateDirectory($homeDir)
 if(!(Safe-Directory $homeDir)){throw 'Invalid settings location'}
 $script:log=Join-Path $homeDir 'moves.jsonl'
 $script:snap=Join-Path $homeDir 'baseline.json'
 $script:flag=Join-Path $homeDir 'enabled.txt'
}
function Direct-Sort {
 $rows=@(Plan $false)
 if(!$rows.Count){Write-Host 'No eligible downloads.';return}
 [void](Apply-List $rows)
}
function Self-Test {
 $base=Join-Path ([IO.Path]::GetTempPath()) ('OrganizerTest-'+[guid]::NewGuid())
 $script:root=Join-Path $base 'Downloads & Files'
 $script:homeDir=Join-Path $base 'Settings'
 [void][IO.Directory]::CreateDirectory($root);Init-Paths
 try{
  [IO.File]::WriteAllText((Join-Path $root 'old.pdf'),'old')
  Snapshot;Load-Baseline
  [IO.File]::WriteAllText((Join-Path $root 'test.crdownload'),'unfinished')
  [IO.File]::WriteAllText((Join-Path $root 'file.bat'),'ignored')
  $new=Join-Path $root 'A [1] & B.PDF'
  [IO.File]::WriteAllText($new,'new')
  if(@(Plan $true).Count){throw 'Premature move'}
  $delay=0
  [IO.File]::AppendAllText($new,'more')
  if(@(Plan $true).Count){throw 'Changed file moved'}
  $stream=[IO.File]::Open($new,'Open','ReadWrite','None')
  try{if(@(Plan $true).Count){throw 'Busy file moved'}}finally{$stream.Dispose()}
  $doc=Join-Path $root 'Documents'
  [void][IO.Directory]::CreateDirectory($doc)
  [IO.File]::WriteAllText((Join-Path $doc 'A [1] & B.PDF'),'keep')
  $rows=@(Plan $true)
  if($rows.Count -ne 1 -or $rows[0].dest -ne 'A [1] & B (2).PDF'){throw "Collision or baseline error: $($rows.Count) $($rows[0].dest) delay=$delay"}
  [void](Apply-List $rows)
  if([IO.File]::Exists($new)){throw 'Move failed'}
  Undo-Last $false
  if([IO.File]::ReadAllText($new) -ne 'newmore'){throw 'Restore failed'}
  if(@(Plan $false).Count -ne 2){throw 'Manual plan failed'}
  Snapshot;Load-Baseline
  if(@(Plan $true).Count){throw 'Baseline refresh failed'}
  Direct-Sort
  if([IO.File]::Exists($new) -or !(Test-Path -LiteralPath (Join-Path $doc 'old.pdf'))){throw 'Direct move failed'}
  if([IO.File]::ReadAllText((Join-Path $doc 'A [1] & B.PDF')) -ne 'keep'){throw 'Overwrite detected'}
  Direct-Sort
  Undo-Last $false
  if(!(Test-Path -LiteralPath $new) -or !(Test-Path -LiteralPath (Join-Path $root 'old.pdf'))){throw 'Direct undo failed'}
  Write-Host 'PASS: no prompts, direct sort, repeated run, no overwrite, undo'
  $delay=30
  [IO.File]::WriteAllText($flag,'isolated-test')
  [IO.File]::WriteAllText((Join-Path $root 'new.mp4'),'video test data')
  $clock=[Diagnostics.Stopwatch]::StartNew()
  Watch 8
  if($clock.Elapsed.TotalSeconds -lt 30 -or !(Test-Path -LiteralPath (Join-Path $root 'Videos\new.mp4'))){throw 'Automatic timer failed'}
  if(!(Test-Path -LiteralPath (Join-Path $root 'old.pdf'))){throw 'Existing file moved'}
  Write-Host 'PASS: live watcher moved new.mp4 and preserved existing files'
  Write-Host 'PASS: baseline, temporary files, changed and locked files, duplicate names, move, undo, manual preview'
 }finally{[IO.Directory]::Delete($base,$true)}
}
try{
 if($env:DO_MODE -eq 'selftest'){Self-Test;exit 0}
 $key='HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'
 $value=(Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue).'{374DE290-123F-4565-9164-39C4925E467B}'
 if(!$value){$value=Join-Path $env:USERPROFILE 'Downloads'}
 $root=[IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($value)).TrimEnd('\')
 if($root.Length -lt 4 -or $root.StartsWith('\\') -or $root -eq $env:USERPROFILE -or !(Safe-Directory $root)){throw 'Choose an existing local Downloads folder in Windows.'}
 $homeDir=Join-Path $env:LOCALAPPDATA 'DownloadsOrganizer3'
 Init-Paths
 if($env:DO_MODE -eq 'direct'){Direct-Sort;exit 0}
 $link=Join-Path ([Environment]::GetFolderPath('Startup')) 'Downloads Organizer 3.lnk'
 if($env:DO_MODE -eq 'watch'){Watch;exit 0}
 $enabled=Test-Path -LiteralPath $flag
 $running=$false
 if($enabled){
  try{$probe=[IO.File]::Open((Join-Path $homeDir 'watch.lock'),'OpenOrCreate','ReadWrite','None');$probe.Dispose()}catch{$running=$true}
 }
 Write-Host 'DOWNLOADS ORGANIZER  3.1' -ForegroundColor Cyan
 Write-Host "$root   |   Auto enabled: $enabled   |   Running: $running"
 Write-Host '1  Organize existing downloads once (preview)'
 Write-Host '2  Enable automatic sorting of NEW downloads at sign-in'
 Write-Host '3  Stop auto sorting and remove sign-in shortcut'
 Write-Host '4  Undo last batch (turn off auto first)'
 Write-Host '5  Open history folder'
 Write-Host '0  Exit'
 switch(Read-Host 'Choose'){
  '1'{
   if($enabled){throw 'Use option 3 before a manual batch.'}
   $rows=@(Plan $false)
   foreach($r in $rows){Write-Host "$($r.name) -> $($r.cat)\$($r.dest)"}
   if(!$rows.Count){Write-Host 'No eligible files.'}
   elseif((Read-Host "Move $($rows.Count) files? Type MOVE") -eq 'MOVE'){[void](Apply-List $rows)}
  }
  '2'{
   if($running){Write-Host 'Watcher already running.';return}
   Write-Host 'This adds a shortcut to your Windows Startup folder. Keep this BAT in a permanent trusted folder.'
   Write-Host 'Only new supported filenames will move. Existing files stay in place.'
   if((Read-Host 'Type START to enable and launch minimized') -ne 'START'){return}
   $shell=New-Object -ComObject WScript.Shell
   $shortcut=$shell.CreateShortcut($link)
   if((Test-Path -LiteralPath $link) -and $shortcut.Description -ne 'Downloads Organizer 3 - user enabled'){throw 'Another startup shortcut uses this name.'}
   if(!$enabled){Snapshot}
   $shortcut.Description='Downloads Organizer 3 - user enabled'
   $shortcut.TargetPath=$env:DO_SCRIPT;$shortcut.Arguments='watch';$shortcut.WindowStyle=7
   $shortcut.WorkingDirectory=Join-Path $env:SystemRoot 'System32'
   $shortcut.Save()
   if(!$enabled){[IO.File]::WriteAllText($flag,[guid]::NewGuid().ToString())}
   Start-Process -FilePath $link
   Write-Host 'Auto mode enabled. Leave the minimized watcher open.'
  }
  '3'{
   if($enabled){[IO.File]::Delete($flag)}
   if(Test-Path -LiteralPath $link){
    $shell=New-Object -ComObject WScript.Shell
    if($shell.CreateShortcut($link).Description -eq 'Downloads Organizer 3 - user enabled'){[IO.File]::Delete($link)}
   }
   Write-Host 'Disabled. Allow 5 seconds for the watcher to stop.'
  }
  '4'{if($enabled){throw 'Use option 3 first.'};Undo-Last $true}
  '5'{Start-Process -FilePath $homeDir}
 }
}catch{Write-Host "Error: $_" -ForegroundColor Red; Write-Host $_.ScriptStackTrace;exit 1}
