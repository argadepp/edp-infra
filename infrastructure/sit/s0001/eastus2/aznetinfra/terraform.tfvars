# subscription_id is injected by the EDP engine from the alias mapping.
location            = "eastus2"
resource_group_name = "rg-edp-sit-eastus2"
vnet_name           = "vnet-edp-sit-eastus2"
address_space       = ["10.40.0.0/16"]
env                 = "sit"
subnets = {
  snet-app = {
    address_prefixes = ["10.40.1.0/24"]
  }
  snet-private = {
    address_prefixes = ["10.40.2.0/24"]
  }
}
