# Mini EDP

Folder-driven Terraform deployments with GitHub Actions and Azure OIDC.

## Inventory and subscription aliases

`infrastructure.yaml` is the source of truth for subscription aliases. Map each short alias to its real Azure subscription UUID once, then reference the alias in deployment metadata:

```yaml
subscriptions:
  d0001: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
  d0002: "yyyyyyyy-yyyy-yyyy-yyyy-yyyyyyyyyyyy"

infrastructure:
  dev:
    eastus2:
      aznetinfra:
        cloudVenue: azure
        cloudVenueEnv: dev
        subscription: d0001
        tfaction: apply
```

The folder layout is `infrastructure/<environment>/<subscription-alias>/<region>/<deployment>/`. The engine resolves the alias to the real subscription UUID and passes it to the AzureRM provider as `TF_VAR_subscription_id`. `ARM_SUBSCRIPTION_ID` remains the subscription that hosts the shared Terraform state backend. The same OIDC service principal must have the required permissions in every target subscription.

To add a subscription, add a unique alias under `subscriptions`, create the matching folder tree, and grant the GitHub Actions service principal the required Azure RBAC roles in that subscription.

## Pipeline

- Pull requests validate inventory, Terraform formatting, initialization without a backend, and Terraform configuration. No Azure credentials are exposed to PR code.
- Push to master runs validation and Terraform plan, then uploads the saved plans as a short-lived workflow artifact.
- The workflow pauses at the `terraform-apply-approval` GitHub Environment. A required reviewer can approve or reject the deployment.
- After approval, the apply job downloads and applies the exact saved plans. A deployment tag is created only after all applies succeed.
- Plan files are not committed to Git. They can contain sensitive values; artifact access is limited to the workflow and retention is one day.

## GitHub Environments

Configure these repository environments:

1. `azure-deploy`: used by plan/apply jobs for the existing OIDC federated credential subject `repo:argadepp/edp-infra:environment:azure-deploy`. Do not add required reviewers here, otherwise the workflow will pause before planning as well.
2. `terraform-apply-approval`: add required reviewers here. This is the explicit approval/rejection gate between plan and apply. No Azure credentials are exposed in this job.

Keep the existing repository variables:
- `AZURE_CLIENT_ID`
- `AZURE_TENANT_ID`
- `AZURE_SUBSCRIPTION_ID` (subscription containing the shared Terraform state)

## Azure authentication and permissions

Use an Entra application/service principal with GitHub OIDC; no client secret is required. The federated credential must use issuer `https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange`, and subject `repo:argadepp/edp-infra:environment:azure-deploy`.

Grant the workflow identity `Storage Blob Data Contributor` on the state container. Grant target-resource permissions in every mapped subscription at the narrowest practical scope. If Terraform creates a resource group, the identity needs permission to create resource groups at subscription scope; otherwise pre-create the group and scope deployment permissions to it.

## Terraform remote state

Create the Azure Storage account and blob container before running the workflow. The backend values in each `backend.tf` must match the real state storage account, resource group, and container. The sample backend currently uses `common-tf-state`, `commontfstate`, and `terraform-tf-state`; verify these against your actual setup.

Use a unique backend key for each deployment and include the subscription alias in the key. Enable blob versioning and soft delete, restrict access and networking, and grant the workflow identity data-plane access. Azure Blob Storage provides state locking. Never commit state files, saved plan files, credentials, or secrets.

## First run

Verify the subscription UUID in the `subscriptions` mapping, backend values, resource names, and CIDRs before deployment. The sample creates a resource group, VNet, and two subnets.
