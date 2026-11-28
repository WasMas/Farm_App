# Prepare the Fieldbook demo

Run once before presenting. Use PowerShell from the repository root and start Docker Desktop in Linux container mode. Allow time for several GB of downloads on the first build, especially PyTorch and Elastic. The full demo uses a single local node with four CPUs and 8 GiB of RAM. [Live demo](README.md)

## 1. Check the tools

```powershell
docker version
minikube version
kubectl version --client
helm version
terraform version
flutter --version
wsl -d Ubuntu -- ansible-playbook --version
```

Docker should show both Client and Server. Use the project's Flutter SDK (3.50.0 was used here). Ansible runs inside WSL Ubuntu and calls the Windows kubectl through WSL interop. If WinGet installed Helm or Terraform but PowerShell cannot find them, add the WinGet links folder to this session.

```powershell
$env:Path += ";$env:LOCALAPPDATA\Microsoft\WinGet\Links"
```

For a fresh Windows machine, install Docker Desktop, Minikube, kubectl, Helm and Terraform with their Windows installers or WinGet. Install Ubuntu with `wsl --install -d Ubuntu`. Inside Ubuntu run `sudo apt update` and `sudo apt install ansible-core`. Flutter setup is in the [project setup guide](../SETUP.md).

## 2. Start the cluster and its HTTP router

```powershell
minikube start -p fieldbook-demo --driver=docker --container-runtime=containerd --cpus=4 --memory=8192 --keep-context
kubectl config use-context fieldbook-demo
minikube -p fieldbook-demo addons enable traefik
kubectl -n kube-system wait --for=condition=Available deployment/traefik --timeout=15m
kubectl get nodes
kubectl get ingressclass
```

Minikube creates a Kubernetes node inside Docker. Traefik is the controller that reads Ingress rules and forwards browser requests. Look for a `Ready` node and the `traefik` IngressClass.

On a slow first image download, the add-on command can time out while the pod continues starting. Wait for the deployment to become available and rerun `minikube -p fieldbook-demo addons enable traefik` to record it as enabled.

## 3. Give Fieldbook its own space and disks

```powershell
terraform -chdir=devops/terraform init
terraform -chdir=devops/terraform plan '-out=demo.tfplan'
terraform -chdir=devops/terraform apply demo.tfplan
terraform -chdir=devops/terraform plan
kubectl -n fieldbook get pvc
```

Read the first plan before applying it. On a fresh cluster it adds three resources, a namespace named `fieldbook` and claims named `postgres` and `media`. The default Minikube storage provisioner creates a directory on the node for each claim. Django writes uploads to `media`, which Nginx mounts read-only. Terraform records what it owns in local state. The second plan should say **No changes**. Keep the state file on this computer. [Terraform configuration](terraform/main.tf)

## 4. Configure credentials

```powershell
wsl -d Ubuntu -- ansible-playbook -i localhost, devops/ansible/credentials.yml
wsl -d Ubuntu -- ansible-playbook -i localhost, devops/ansible/credentials.yml
kubectl -n fieldbook describe secret app-credentials
```

Ansible checks for the Secret, then generates a Django signing key, a database password and an initial presenter password if the Secret is absent. Expect `changed=1` the first time and `changed=0` the second. The last command shows key names and byte counts. Preserve this Secret alongside the database. [Playbook](ansible/credentials.yml)

## 5. Package the app

```powershell
docker build -t fieldbook-api:demo-v1 backend
Push-Location frontend
flutter pub get --enforce-lockfile
flutter build web --release --no-web-resources-cdn --dart-define=API_BASE_URL=/api/
Pop-Location
docker build -t fieldbook-web:demo-v1 frontend
minikube -p fieldbook-demo image load fieldbook-api:demo-v1
minikube -p fieldbook-demo image load fieldbook-web:demo-v1
minikube -p fieldbook-demo image ls | Select-String fieldbook
```

The API image runs Django with Gunicorn. The web image serves the compiled Flutter files with Nginx. The browser resolves `/api/` on the same address it used to open Fieldbook. Loading both images makes your local build available to the cluster without publishing it. For a changed build, give it a fresh tag and update the corresponding chart value. [API image](../backend/Dockerfile) · [Web image](../frontend/Dockerfile)

## 6. Install the app and its observers

```powershell
helm lint devops/chart
helm template fieldbook devops/chart
helm upgrade --install fieldbook devops/chart -n fieldbook --wait --timeout 10m
kubectl -n fieldbook logs deployment/api -c migrate
kubectl apply -k devops/metrics
kubectl apply -k devops/logs
kubectl -n fieldbook get pods -w
```

Helm fills the chart's templates with its values and records the installed release. The API's init container creates the tables and the presenter account before Django serves requests. The two `-k` commands use kubectl's built-in Kustomize to install the monitoring services and mount their configuration files. Wait for every pod to show `1/1 Running`, then press Ctrl+C. The Elastic images can take several minutes. [Chart values](chart/values.yaml) · [Metrics](metrics/kustomization.yaml) · [Logs](logs/kustomization.yaml)

## When a step stalls

| Symptom | Command | What to look for |
| --- | --- | --- |
| App resources seem missing | `kubectl config current-context` | Use `fieldbook-demo` and namespace `fieldbook`. |
| Pod is Pending or pulling an image | `kubectl -n fieldbook describe pod POD_NAME` | The Events section names the missing image, mount or resource. Use the actual name from `get pods`. |
| API is waiting on initialization | `kubectl -n fieldbook logs deploy/api -c migrate` | Migrations need the PostgreSQL service and the credentials from step 4. Kubernetes retries the init container on failure. |
| Browser shows 404 or cannot connect | `kubectl -n fieldbook describe ingress fieldbook` | Use the controller port-forward and the exact host `localhost` from the demo. |
| Demo tools are slow | `kubectl -n fieldbook get events --sort-by=.lastTimestamp` | Pulling images and restarting a container have different event messages. |
