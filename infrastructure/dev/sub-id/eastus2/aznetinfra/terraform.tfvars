# Replace this sample value and the matching subscription field in infrastructure.yaml.
subscription_id     = "00000000-0000-0000-0000-000000000000"
location            = "eastus2"
resource_group_name = "rg-edp-dev-eastus2"
vnet_name           = "vnet-edp-dev-eastus2"
address_space       = ["10.40.0.0/16"]

subnets = {
  snet-app = {
    address_prefixes = ["10.40.1.0/24"]
  }
  snet-private = {
    address_prefixes = ["10.40.2.0/24"]
  }
}
