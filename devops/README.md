# Present Fieldbook on Kubernetes

**Show one farm from start to finish.** Open Fieldbook, create a farm, replace its database pod, and read the farm back. Then show how many requests Django handled and find the individual creation event. A prepared cluster is enough to start below. For a fresh machine, follow the [first-time setup](SETUP.md).

```text
Browser → Traefik (Ingress controller) ┬─ /       → web Service → Nginx / Flutter
                                     └─ /api/   → api Service → Django → postgres Service → PostgreSQL → volume
Grafana → Prometheus → Django /metrics
Django request log → Filebeat → Logstash → Elasticsearch ← Kibana
```

Use PowerShell from the project root. Keep the same main terminal for steps 1–6 so it remembers your farm ID and login. Each port-forward needs its own terminal. It listens on your computer until you press Ctrl+C. If a viewer already opens at its listed URL, use the existing connection.

## 1. Show what is running

```powershell
$env:Path += ";$env:LOCALAPPDATA\Microsoft\WinGet\Links"
kubectl config use-context fieldbook-demo
kubectl -n fieldbook get deploy,rs,pods
kubectl -n fieldbook get svc,ingress,pvc
kubectl -n fieldbook get configmap app-config -o yaml
kubectl -n fieldbook describe secret app-credentials
```

**Say** “A pod runs a container. A Deployment tells Kubernetes how many copies to keep. Its ReplicaSet replaces missing copies. A Service gives those changing pods a stable name. Django connects to the Service named `postgres`. Its name comes from the ConfigMap and its password comes from the Secret.” Kubernetes Secret values are base64-encoded when displayed as YAML. Anyone with permission to read the Secret can recover them.

If asked who owns what, show `terraform -chdir=devops/terraform plan` and rerun the Ansible playbook from setup step 4. Terraform owns the namespace and the app's two storage claims (**No changes**). Ansible initializes the credentials (**changed=0** on rerun). Helm owns the application release. That division lets you roll back the web deployment while keeping the farm records.

## 2. Send a request through Ingress

In a second terminal, forward a local port to the **controller**. This keeps the Ingress rule in the request path.

```powershell
kubectl --context fieldbook-demo -n kube-system port-forward svc/traefik 8088:80
```

In the main terminal below, open [Fieldbook](http://localhost:8088/) and check the database through Django.

```powershell
$base = 'http://localhost:8088'
Start-Process $base
Invoke-RestMethod "$base/api/health/"
```

**Show** the sign-in screen and the health response with `status=ok`, `database=postgresql` and `app=Fieldbook`. The same host served Flutter at `/` and Django at `/api/`. The health view actually runs `SELECT 1` in PostgreSQL. Kubernetes uses that same check to decide when Django can receive traffic. [Ingress rules](chart/templates/ingress.yaml)

## 3. Create a real farm

```powershell
$encoded = kubectl -n fieldbook get secret app-credentials -o jsonpath='{.data.INITIAL_ADMIN_PASSWORD}'
$password = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($encoded))
$login = @{username='presenter'; password=$password} | ConvertTo-Json
$session = Invoke-RestMethod "$base/api/auth/login/" -Method Post -ContentType application/json -Body $login
$headers = @{Authorization="Bearer $($session.access)"}
$body = @{name='Demo Olive Grove'; location='Sfax'; total_area='4.50'} | ConvertTo-Json
$farm = Invoke-RestMethod "$base/api/farms/" -Method Post -Headers $headers -ContentType application/json -Body $body
$farm | Select-Object id,name,location,total_area
```

**Show** the numeric ID and 4.50 hectares. Django checked the login, authorized the request and stored the farm. A second run creates another farm with its own ID. To show it in Flutter, sign in as `presenter` and open **Farms & fields**. Use `Set-Clipboard -Value $password` to paste the password without projecting it. The access token lasts 15 minutes. Repeat the login and header commands if it expires.

## 4. Prove the data survives replacement

```powershell
kubectl -n fieldbook get pod -l app=postgres
kubectl -n fieldbook get pvc postgres
kubectl -n fieldbook rollout restart deployment/postgres
kubectl -n fieldbook rollout status deployment/postgres
kubectl -n fieldbook get pod -l app=postgres
kubectl -n fieldbook get pvc postgres
curl.exe --fail --retry 12 --retry-all-errors --retry-delay 1 "$base/api/health/"
Invoke-RestMethod "$base/api/farms/$($farm.id)/" -Headers $headers | Select-Object id,name,total_area
```

**Show** the new pod name, the same bound volume and the same farm ID. A PVC is the app's request for storage. A PV is the storage Kubernetes assigned. PostgreSQL reattached it when the old pod went away. This single database instance briefly goes offline during replacement. [Database manifest](chart/templates/postgres.yaml)

## 5. Scale the web service and roll back

```powershell
$revision = (helm history fieldbook -n fieldbook -o json | ConvertFrom-Json)[-1].revision
helm upgrade fieldbook devops/chart -n fieldbook --reuse-values --set webReplicas=2 --set webServiceType=NodePort --wait
kubectl -n fieldbook get pods -l app=web
kubectl -n fieldbook get svc web
kubectl -n fieldbook get endpointslices -l kubernetes.io/service-name=web -o wide
helm history fieldbook -n fieldbook
helm rollback fieldbook $revision -n fieldbook --wait
kubectl -n fieldbook get deploy/web svc/web
```

**Show** two ready web pods, their addresses behind one Service, and an allocated node port. A ClusterIP provides internal access. NodePort also opens a port on the node. Ingress chooses a Service by host and path. Helm's rollback restores the previous replica count and Service type. If asked to try NodePort, run `minikube -p fieldbook-demo service web -n fieldbook --url` **before rollback** in another terminal. Its URL serves the web files directly. Use the Ingress URL for login and API calls.

## 6. Trace the farm request in metrics and logs

In two more terminals, open the viewers.

```powershell
kubectl --context fieldbook-demo -n fieldbook port-forward svc/grafana 3000:3000
```

```powershell
kubectl --context fieldbook-demo -n fieldbook port-forward svc/kibana 5601:5601
```

In the main terminal, make one more read and look at Django's last request events.

```powershell
Invoke-RestMethod "$base/api/farms/$($farm.id)/" -Headers $headers | Select-Object id,name
kubectl -n fieldbook logs deploy/api -c api --tail=20 | Select-String api_request
```

**Grafana.** Open the [Fieldbook API dashboard](http://localhost:3000/d/fieldbook/fieldbook-api). Within two scrapes (about 10 seconds), **API scrape up** should read `1`. The request graph groups totals by method and status. A successful farm creation increments `POST 201`. Prometheus reads counters from Django every five seconds. Grafana queries Prometheus to draw the graph. Counters restart with the API process. [Scrape configuration](metrics/prometheus.yml)

To show the underlying number, forward Prometheus in another terminal. Open [Prometheus](http://localhost:9090/query), enter the expression below, and select **Execute**.

```powershell
kubectl --context fieldbook-demo -n fieldbook port-forward svc/prometheus 9090:9090
```

```promql
fieldbook_http_requests_total{method="POST",view="farm-list",status="201"}
```

If asked about alerts, open [Prometheus Alerts](http://localhost:9090/alerts). `FieldbookApiUnavailable` fires after 30 seconds of failed scrapes. To demonstrate it after showing the graph, temporarily scale the API to zero, wait for **Firing**, then restore one copy. The alert returns to **Inactive** after scraping resumes.

```powershell
kubectl -n fieldbook scale deploy/api --replicas=0
# Wait for Firing in Prometheus before running the next line.
kubectl -n fieldbook scale deploy/api --replicas=1
kubectl -n fieldbook rollout status deploy/api
```

**Kibana.** Open [Discover](http://localhost:5601/app/discover) and select the **Fieldbook API** data view. On a fresh cluster, create it with index pattern `fieldbook-api-*` and time field `@timestamp`. Paste this expression into the KQL filter, press Enter and expand a result.

```text
fieldbook.view : "farm-list" and fieldbook.method : "POST" and fieldbook.status : 201
```

**Show** the timestamp, method, view, status and duration. Filebeat reads the API container's request lines. Logstash parses their JSON. Elasticsearch indexes the fields. Kibana searches them. The counter answers “how many?” The log answers “which endpoint returned 201, and when?” If Discover is empty, refresh and widen the time window to include step 3. [Request instrumentation](../backend/core/telemetry.py) · [Logstash pipeline](logs/fieldbook.conf)

## Stop and resume

Press Ctrl+C in the port-forward terminals. Pause the cluster with `minikube stop -p fieldbook-demo`. To rehearse again, use `minikube start -p fieldbook-demo --keep-context`, wait for `kubectl --context fieldbook-demo -n fieldbook get pods` to show all pods ready and begin at step 1. Keep the profile and its volumes to retain farms, uploads and indexed logs. Prometheus history is temporary. The dashboard definition lives in [fieldbook.json](metrics/fieldbook.json).

**Rehearsal result.** On this workstation, Edge displayed **Demo Olive Grove** and the API returned farm ID `2` with `4.50` hectares after PostgreSQL moved to a new pod. The Helm upgrade produced two web endpoints and rollback restored one. Kibana Discover found the `farm-list` creation events with status `201`. The API outage alert fired and recovered. Your farm ID and request count will depend on earlier runs.

This is a single-node classroom deployment. Its observability services use internal ClusterIP addresses and local port-forwards. Elastic security is disabled for this private demo. Using it on a shared or public cluster would require authentication, TLS and access controls.
