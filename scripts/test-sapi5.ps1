# espeak_glm: end-to-end SAPI5 test on a GitHub Actions windows runner.
# 1. enumerates installed SAPI5 voices, 2. requires the eSpeak NG voice,
# 3. synthesizes a Persian sentence (with English words) into a WAV file.
param(
    [string]$VoiceName = "eSpeak NG Persian",
    [string]$OutWav = "sapi5-test.wav"
)
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Speech
$sp = New-Object System.Speech.Synthesis.SpeechSynthesizer

Write-Host "=== Installed SAPI5 voices ==="
$found = $false
foreach ($v in $sp.GetInstalledVoices()) {
    $info = $v.VoiceInfo
    $state = $v.Enabled
    Write-Host (" - name='" + $info.Name + "' culture=" + $info.Culture + " gender=" + $info.Gender + " enabled=" + $state)
    if ($info.Name -ieq $VoiceName) { $found = $true }
}

if (-not $found) {
    Write-Error ("SAPI5 voice not found: " + $VoiceName)
    exit 1
}

$sp.SelectVoice($VoiceName)
$text = "سلام! این صدای eSpeak NG روی SAPI5 است. کلمه‌های انگلیسی مثل Telegram, GitHub و Windows باید با لهجه آمریکایی خوانده شوند."

$outPath = Join-Path (Get-Location) $OutWav
$sp.SetOutputToWaveFile($outPath)
$sp.Speak($text)
$sp.SetOutputToNull()
$sp.Dispose()

$f = Get-Item $outPath
Write-Host ("WAV written: " + $f.FullName + " (" + $f.Length + " bytes)")
if ($f.Length -lt 10000) {
    Write-Error "WAV file too small - synthesis probably produced nothing"
    exit 1
}
Write-Host "SAPI5 TEST PASSED"
exit 0
