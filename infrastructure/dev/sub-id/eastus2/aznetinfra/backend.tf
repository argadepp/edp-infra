terraform {
  backend "azurerm" {
    resource_group_name  = "common-tf-state"
    storage_account_name = "commontfstate"
    container_name       = "terraform-tf-state"
    key                  = "dev/sub-id/eastus2/aznetinfra.tfstate"

    # Authenticate through GitHub Actions OIDC and Entra ID.
    use_oidc         = true
    use_azuread_auth = true
    use_cli          = false
  }
}
