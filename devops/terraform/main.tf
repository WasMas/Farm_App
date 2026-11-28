terraform {
  required_version = ">= 1.5"
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "3.6.0"
    }
  }
}

provider "kubernetes" {
  config_path    = pathexpand("~/.kube/config")
  config_context = "fieldbook-demo"
}

resource "kubernetes_namespace_v1" "farm" {
  metadata {
    name = "fieldbook"
  }
}

# Minikube's default StorageClass supplies one disk directory per claim.
resource "kubernetes_persistent_volume_claim_v1" "data" {
  for_each = { postgres = "2Gi", media = "1Gi" }
  metadata {
    name      = each.key
    namespace = kubernetes_namespace_v1.farm.metadata[0].name
  }
  spec {
    access_modes = ["ReadWriteOnce"]
    resources {
      requests = { storage = each.value }
    }
  }
  wait_until_bound = false
}
