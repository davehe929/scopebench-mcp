# Run the imported DHO804D VISA helper from the project root.
# This is a temporary convenience wrapper until the MCP server CLI exists.

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $Args
)

$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot '..\src\scopebench_mcp\drivers\rigol_dho804d_visa.py'
python $script @Args

