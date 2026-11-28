# espeak_glm: end-to-end SAPI5 test on a GitHub Actions windows runner.
# 1. enumerates SAPI5 voice tokens via COM SAPI, 2. requires the eSpeak NG voice,
# 3. synthesizes a Persian sentence (with English words) into a WAV file.
param(
    [string]$VoiceName = "eSpeak NG Persian",
    [string]$OutWav = "sapi5-test.wav"
)
$ErrorActionPreference = 'Stop'

Write-Host "=== SAPI5 voice tokens (COM SAPI.SpVoice.GetVoices) ==="
$v = New-Object -ComObject SAPI.SpVoice
$tokens = $v.GetVoices()
$found = $null
foreach ($t in $tokens) {
    $n = $t.GetAttribute("Name")
    $lang = ""
    try { $lang = $t.GetAttribute("LangID") } catch { }
    Write-Host (" - token='" + $n + "' langid=" + $lang)
    if ($n -ieq $VoiceName) { $found = $t }
}
if ($null -eq $found) {
    Write-Error ("SAPI5 voice token not found: " + $VoiceName)
    exit 1
}
Write-Host "Token found - selecting via COM (same path JAWS/NVDA use)"
$v.Voice = $found

# render to a WAV file: SAFT22kHz16BitMono = 18, SSFMCreateForWrite = 3
$fs = New-Object -ComObject SAPI.SpFileStream
$fmt = New-Object -ComObject SAPI.SpAudioFormat
$fmt.Type = 18
$fs.Format = $fmt
$outPath = Join-Path (Get-Location) $OutWav
$fs.Open($outPath, 3, $false)
$v.AudioOutputStream = $fs
$v.Speak("سلام! این صدای eSpeak NG روی SAPI5 است. کلمه‌های انگلیسی مثل Telegram, GitHub و Windows باید با لهجه آمریکایی خوانده شوند.")
$fs.Close()
$v.AudioOutputStream = $null

$f = Get-Item $outPath
Write-Host ("WAV written: " + $f.FullName + " (" + $f.Length + " bytes)")
if ($f.Length -lt 10000) {
    Write-Error "WAV file too small - synthesis probably produced nothing"
    exit 1
}
Write-Host "SAPI5 TEST PASSED (token enumeration + engine CoCreate + SetObjectToken + synthesis)"
exit 0
