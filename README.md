# Mini EDP

Folder-driven Terraform deployments with GitHub Actions.

## Layout

`infrastructure.yaml` maps environment -> region -> deployment. Each deployment resolves to `infrastructure/<environment>/<subscription-id>/<region>/<deployment>/` and contains Terraform files plus `terraform.tfvars`.

## Pipeline

- Pull requests: validate YAML and directory structure, run Terraform fmt/init/validate/plan. No Azure login and no apply in PRs.
- Push to master: validate, authenticate to Azure with GitHub OIDC, create a fresh plan, wait for approval in protected GitHub Environment `azure-deploy`, apply, then create an annotated deployment tag.

## Azure authentication (OIDC)

Create an Entra application/service principal. Add a federated credential with issuer `https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange`, and subject `repo:argadepp/edp-infra:environment:azure-deploy`. Assign least-privilege RBAC roles to this identity on target scopes. No client secret is required.

Set GitHub Actions repository variables: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` (the subscription used for the state backend), `TFSTATE_RESOURCE_GROUP`, `TFSTATE_STORAGE_ACCOUNT`, and `TFSTATE_CONTAINER`. Create GitHub Environment `azure-deploy` and require reviewers.

## Terraform remote state

Create an Azure Storage account and blob container (e.g. `tfstate`) before running the workflow. Enable blob versioning and soft delete; restrict access and networking. Grant the workflow identity `Storage Blob Data Contributor` at the container scope (or narrower practical scope) so it can read, lock and write state. Use a unique backend key for each deployment, such as `dev/sub-id/eastus2/aznetinfra.tfstate`.

Terraform backend values in each `backend.tf` are placeholders and must be replaced with the real state storage account and resource group. State is stored in Azure Blob Storage, not in the Git repository or ephemeral runner. Never commit state, plan files, credentials, or secrets. State can contain sensitive values.

## First run

Replace `sub-id` with the real subscription ID in the YAML and path; update the example tfvars and backend placeholders. The included example creates a resource group, VNet and two subnets, so review its CIDRs and naming before deployment. This scaffold has not been run against an Azure subscription.
