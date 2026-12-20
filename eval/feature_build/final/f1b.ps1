$c = Get-Command claude
"type=$($c.CommandType) name=$($c.Name)"
"mentions luke channel: " + ($c.Definition -match 'luke\.mcp\.json')
$v = claude --version
"version=[$v] exit=$LASTEXITCODE"
