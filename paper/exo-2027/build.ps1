$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    New-Item -ItemType Directory -Path 'build' -Force | Out-Null
    for ($pass = 1; $pass -le 3; $pass++) {
        & xelatex -disable-installer -no-shell-escape -interaction=nonstopmode -halt-on-error -file-line-error -output-directory=build main.tex
        if ($LASTEXITCODE -ne 0) { throw "XeLaTeX failed on pass $pass. Read build/main.log." }
    }
    Write-Host 'Built build/main.pdf. Inspect the PDF and build/main.log before review.'
} finally { Pop-Location }
