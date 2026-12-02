$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $zhEngine = Get-Command xelatex -ErrorAction Stop
    New-Item -ItemType Directory -Path 'build' -Force | Out-Null
    for ($zhPass = 1; $zhPass -le 2; $zhPass++) {
        & $zhEngine.Source -no-shell-escape -synctex=1 -interaction=nonstopmode -halt-on-error -file-line-error -output-directory=build q1-energy-zh.tex
        if ($LASTEXITCODE -ne 0) { throw "XeLaTeX failed on pass $zhPass. Read build/q1-energy-zh.log." }
    }
    Write-Host 'Built build/q1-energy-zh.pdf.'
} finally { Pop-Location }
