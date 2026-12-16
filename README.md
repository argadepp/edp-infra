# Mini EDP

Folder-driven Terraform deployments with GitHub Actions.

## Layout

`infrastructure.yaml` maps environment -> region -> deployment. Each deployment resolves to `infrastructure/<environment>/<subscription-id>/<region>/<deployment>/` and contains Terraform files plus `terraform.tfvars`.

## Pipeline

- Pull requests: validate inventory, Terraform formatting, initialization without a backend, and Terraform configuration. No Azure credentials are exposed to PR code.
- Push to master: validate, authenticate to Azure with GitHub OIDC, initialize the remote backend, create a saved Terraform plan, apply that exact saved plan in the protected GitHub Environment, then create an annotated deployment tag.
- The plan file is created and consumed on the same GitHub Actions runner. It is not committed to Git.

## Azure authentication (OIDC)

Create an Entra application/service principal. Add a federated credential with issuer `https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange`, and subject `repo:argadepp/edp-infra:environment:azure-deploy`.

Set GitHub repository variables:
- `AZURE_CLIENT_ID`
- `AZURE_TENANT_ID`
- `AZURE_SUBSCRIPTION_ID`

The deploy job exports these as Terraform's `ARM_CLIENT_ID`, `ARM_TENANT_ID`, and `ARM_SUBSCRIPTION_ID`, together with `ARM_USE_OIDC=true` and `ARM_USE_AZUREAD=true`. The Terraform backend and AzureRM provider explicitly enable OIDC and disable Azure CLI authentication. No client secret is required.

Create GitHub Environment `azure-deploy` and configure required reviewers. The federated credential subject must match that exact environment name.

## Azure permissions

Grant the workflow identity `Storage Blob Data Contributor` on the state container. Grant only the Azure resource permissions required by the Terraform configuration at the narrowest practical scope. If Terraform creates a resource group, the identity needs permission to create resource groups at the subscription scope; otherwise pre-create the group and scope deployment permissions to it.

## Terraform remote state

Create the Azure Storage account and blob container before running the workflow. The backend values in each `backend.tf` must match the real state storage account, resource group, and container. The current sample backend uses `common-tf-state`, `commontfstate`, and `terraform-tf-state`; replace these if your actual names differ.

Use a unique backend key for each deployment. Enable blob versioning and soft delete, restrict access and networking, and grant the workflow identity data-plane access. Azure Blob Storage provides state locking. State is stored remotely, not in Git or on the ephemeral runner. Never commit state files, saved plan files, credentials, or secrets. State and plan files can contain sensitive values.

## First run

Replace the sample subscription value in `infrastructure.yaml` and the matching folder path, and verify `subscription_id` in `terraform.tfvars`. Review the backend values and sample CIDRs/names before deployment. The example creates a resource group, VNet, and two subnets. This scaffold has not been verified against an Azure subscription.
