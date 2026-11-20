Set-Location $PSScriptRoot

$arguments = @(
    "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--name", "lb",
    "--paths", "src",
    "--add-data", "src/ledbetter/templates;ledbetter/templates",
    "--add-data", "src/ledbetter/schema.sql;.",
    "--add-data", "src/ledbetter/demo;ledbetter/demo",
    "--add-data", "vendor/llm_wrapper.py;.",
    "--collect-submodules", "uvicorn",
    "--collect-submodules", "sqlglot",
    "--hidden-import", "ledbetter.start",
    # pyshacl imports owlrl, which reads its own distribution metadata at import
    # time; without these the frozen build raises PackageNotFoundError whenever
    # a shape is validated (/guardrails, lb validate).
    "--copy-metadata", "owlrl",
    "--copy-metadata", "pyshacl",
    "--copy-metadata", "rdflib",
    "lb_entry.py"
)

# Bundle the product docs so /docs works in the frozen executable.
Get-ChildItem -Path $PSScriptRoot -Filter *.md | ForEach-Object {
    $arguments += @("--add-data", "$($_.FullName);docs")
}

& py -3.12 @arguments 2>&1 | Write-Host
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit $LASTEXITCODE" }
Write-Host "built dist/lb/lb.exe"
