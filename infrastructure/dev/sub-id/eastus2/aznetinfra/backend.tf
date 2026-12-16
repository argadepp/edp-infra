terraform {
  backend "azurerm" {
    # Replace these placeholders with your dedicated Terraform state storage.
    resource_group_name  = "REPLACE_STATE_RESOURCE_GROUP"
    storage_account_name = "REPLACESTATEACCOUNT"
    container_name       = "tfstate"
    key                  = "dev/sub-id/eastus2/aznetinfra.tfstate"
    use_azuread_auth     = true
  }
}
