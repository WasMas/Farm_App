# Fieldbook DevOps demo

Use the prepared project in PowerShell. Keep one main terminal for commands and a separate terminal open for each dashboard, port-forward or tunnel.

## 1. Start Docker and the Fieldbook cluster

Show Docker’s Client and Server, then the Minikube node marked `Ready`.

```powershell
cd D:\Farm_App
$env:Path += ";$env:LOCALAPPDATA\Microsoft\WinGet\Links"
docker desktop start
docker version
minikube start -p fieldbook-demo
kubectl config use-context fieldbook-demo
kubectl get nodes
```

## 2. Open the Kubernetes Dashboard

In a separate terminal, open the dashboard and select **fieldbook** in the namespace dropdown.

```powershell
minikube -p fieldbook-demo dashboard
```

## 3. Show the pods, labels and owners

In **Pods**, open `web-…` and point out its Nginx container, `app=web` label, template hash, BestEffort resource class and owning ReplicaSet.

```powershell
kubectl -n fieldbook get pods
kubectl -n fieldbook get deploy,rs,pods -l app=web
```

## 4. Show configuration and credentials

Show `DB_HOST` in **Config Maps → app-config**, the key names in **Secrets → app-credentials**, and their references in `devops/chart/templates/api.yaml`.

```powershell
kubectl -n fieldbook get configmap app-config -o yaml
kubectl -n fieldbook describe secret app-credentials
```

## 5. Follow an Ingress request

Show **Ingresses → fieldbook**, start this forward in a separate terminal, then compare the [website](http://localhost:8088/) with the [Django database health check](http://localhost:8088/api/health/).

```powershell
kubectl -n kube-system port-forward svc/traefik 8088:80
```

## 6. Sign in and save a farm

Copy the presenter password privately, sign in as `presenter`, then open **Farms & fields**, save a uniquely named farm in Sfax with **4.50 ha**, and refresh.

```powershell
$encoded = kubectl -n fieldbook get secret app-credentials -o jsonpath='{.data.INITIAL_ADMIN_PASSWORD}'
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encoded)) | Set-Clipboard
```

## 7. Replace PostgreSQL and prove the farm survives

Show **Persistent Volume Claims → postgres**, compare the pod name and bound volume before and after, then refresh **Farms & fields** to find the same farm.

```powershell
kubectl -n fieldbook get pods -l app=postgres
kubectl -n fieldbook get pvc postgres
kubectl -n fieldbook rollout restart deployment/postgres
kubectl -n fieldbook rollout status deployment/postgres
kubectl -n fieldbook get pods -l app=postgres
kubectl -n fieldbook get pvc postgres
curl.exe --fail --retry 12 --retry-all-errors --retry-delay 1 http://localhost:8088/api/health/
```

## 8. Scale the website with Helm

Show `webReplicas` in `devops/chart/values.yaml`, then **Deployments → web** at `2/2`, two pod rows at `1/1` each, and two addresses behind **Services → web**.

```powershell
$beforeScale = (helm history fieldbook -n fieldbook -o json | ConvertFrom-Json)[-1].revision
helm upgrade fieldbook ./devops/chart -n fieldbook --reuse-values --set webReplicas=2 --wait
kubectl -n fieldbook get deployment web
kubectl -n fieldbook get pods -l app=web
kubectl -n fieldbook describe service web
```

## 9. Roll back to one web pod

Show the upgrade in Helm history, restore the revision saved in step 8, and verify the web Deployment returns to `1/1`.

```powershell
helm history fieldbook -n fieldbook
helm rollback fieldbook $beforeScale -n fieldbook --wait
kubectl -n fieldbook get deployment web
```

## 10. Watch a farm save in Grafana

In a separate terminal, start the forward, open the [Fieldbook dashboard](http://localhost:3000/d/fieldbook/fieldbook-api), save another farm, and watch `POST 201` increase while **API scrape up** stays at 1.

```powershell
kubectl -n fieldbook port-forward svc/grafana 3000:3000
```

## 11. Trace Django → Filebeat → Logstash → Elasticsearch → Kibana

Start the forward in a separate terminal, paste the filter into [Discover → Fieldbook API](http://localhost:5601/app/discover), and match the newest `duration_ms` to the Django log in your main terminal.

```powershell
kubectl -n fieldbook port-forward svc/kibana 5601:5601
```

```text
fieldbook.view : "farm-list" and fieldbook.method : "POST" and fieldbook.status : 201
```

```powershell
kubectl -n fieldbook logs deployment/api -c api --tail=100 | Select-String '"view": "farm-list".*"status": 201'
```

## 12. Trigger and clear a Prometheus alert

Start the forward in a separate terminal and open [Alerts](http://localhost:9090/alerts), then use the main terminal to scale to zero, wait for **Firing** (about 30 seconds), and restore one for **Inactive**.

```powershell
kubectl -n fieldbook port-forward svc/prometheus 9090:9090
```

```powershell
kubectl -n fieldbook scale deployment/api --replicas=0
```

```powershell
kubectl -n fieldbook scale deployment/api --replicas=1
kubectl -n fieldbook rollout status deployment/api
```

## 13. Show what Terraform owns

Open `devops/terraform/main.tf`, point to the namespace and the `postgres` and `media` storage claims, then show **No changes**.

```powershell
terraform -chdir=devops/terraform plan
```

## 14. Rerun Ansible without changing the credentials

Open `devops/ansible/credentials.yml`, show the check for the existing Secret, then point to `changed=0` and `failed=0` in the recap.

```powershell
wsl -d Ubuntu -- ansible-playbook -i localhost, devops/ansible/credentials.yml
```

## 15. Build the frontend image and load it into Minikube

Show `COPY build/web/` in `frontend/Dockerfile`, build from the prepared Flutter files, then point to the `Image` tag on the web pod.

```powershell
docker build -t fieldbook-web:demo-v1 ./frontend
minikube -p fieldbook-demo image load fieldbook-web:demo-v1
kubectl -n fieldbook describe pod -l app=web
```

## 16. Prove Kubernetes replaces a missing pod automatically

Note the web pod’s name, delete it, and show its replacement with a different name and `1/1` ready.

```powershell
kubectl -n fieldbook get pods -l app=web
kubectl -n fieldbook delete pod -l app=web
kubectl -n fieldbook rollout status deployment/web
kubectl -n fieldbook get pods -l app=web
```

## 17. Expose the web Service through NodePort

Show `ClusterIP` before the upgrade, then `NodePort` and the extra number beside port 80 afterward.

```powershell
kubectl -n fieldbook get service web
$beforeNodePort = (helm history fieldbook -n fieldbook -o json | ConvertFrom-Json)[-1].revision
helm upgrade fieldbook ./devops/chart -n fieldbook --reuse-values --set webServiceType=NodePort --wait
kubectl -n fieldbook get service web
```

## 18. Compare the direct web route with Ingress

Run this in a separate terminal and compare `/api/health/` on the printed URL (Flutter login or home page) with [the same path through Traefik](http://localhost:8088/api/health/) (Django health response).

```powershell
minikube -p fieldbook-demo service web -n fieldbook --url
```

## 19. Restore ClusterIP

Return to the main terminal, roll back the Service, and show `80/TCP` with the [Ingress address](http://localhost:8088/) still working.

```powershell
helm rollback fieldbook $beforeNodePort -n fieldbook --wait
kubectl -n fieldbook get service web
```

## 20. Pause the demo

Press Ctrl+C in the dashboard, port-forward and tunnel terminals, then stop Minikube to keep the saved farms for next time.

```powershell
minikube stop -p fieldbook-demo
```
