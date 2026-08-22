param(
    [string]$BaseUrl = "http://127.0.0.1:8092",
    [switch]$IncludeCustomerService
)

$ErrorActionPreference = "Stop"
$payload = @{
    fixture_id = "qingchuan-home-appliance-v1"
    confirm_virtual = $true
    include_customer_service = [bool]$IncludeCustomerService
} | ConvertTo-Json -Compress

$result = Invoke-RestMethod `
    -Uri ($BaseUrl.TrimEnd("/") + "/v1/simulations/virtual-store/load") `
    -Method Post `
    -ContentType "application/json" `
    -Body $payload

[pscustomobject]@{
    ok = $true
    virtual = $result.virtual
    production_claim = $result.production_claim
    fixture_id = $result.fixture_id
    load_id = $result.load_id
    catalog = $result.loaded.catalog
    inventory = $result.loaded.inventory
    orders = $result.loaded.orders
    customer_service_skipped = $result.loaded.showcase.skipped -eq $true
} | ConvertTo-Json -Compress
