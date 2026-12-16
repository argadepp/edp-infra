variable "subscription_id" {
  description = "Resolved target Azure subscription ID (from EDP subscription alias)"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus2"
}

variable "resource_group_name" {
  type = string
}

variable "vnet_name" {
  type = string
}

variable "address_space" {
  type = list(string)
}

variable "subnets" {
  type = map(object({
    address_prefixes = list(string)
  }))
}

variable "env" {
  description = "Environment name"
  type        = string
}
