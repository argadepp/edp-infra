terraform {
  backend "azurerm" {
    resource_group_name  = "common-tf-state"
    storage_account_name = "commontfstate"
    container_name       = "terraform-tf-state"
    key                  = "dev/sub-id/eastus2/aznetinfra.tfstate"

    # Preserve the existing state key during the alias rollout. Do not change
    # this until an explicit terraform state migration has been performed.
    use_oidc         = true
    use_azuread_auth = true
  }
}
