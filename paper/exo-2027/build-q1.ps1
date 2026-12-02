$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $q1Engine = Get-Command xelatex -ErrorAction Stop
    New-Item -ItemType Directory -Path 'build' -Force | Out-Null
    for ($q1Pass = 1; $q1Pass -le 2; $q1Pass++) {
        & $q1Engine.Source -no-shell-escape -synctex=1 -interaction=nonstopmode -halt-on-error -file-line-error -output-directory=build q1-main.tex
        if ($LASTEXITCODE -ne 0) {
            throw "XeLaTeX failed on pass $q1Pass. Read build/q1-main.log."
        }
    }
    Write-Host 'Built build/q1-main.pdf.'
} finally {
    Pop-Location
}
