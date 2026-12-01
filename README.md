# Fieldbook

Fieldbook is a farm journal for owners and field workers. A planting has its own history, from the day it goes into the ground to the last harvest. The team can see what was planted, who watered it, which treatments were applied and how much the field produced.

The app is built with Flutter and Dart, backed by a Django REST Framework API and PostgreSQL. Owners manage farms, fields and plantings, and workers record activities on their assigned fields. The dashboard brings together water use, harvest totals and recent work. Farms with coordinates can also connect to Open-Meteo for local weather.

## Crop health and harvest planning

- **Check a leaf photo.** Upload a photo of an affected leaf. The backend loads a MobileNetV2 model trained on PlantVillage through Hugging Face Transformers and runs it with PyTorch. If the best match scores below 85%, Fieldbook flags the result as uncertain and suggests taking another photo. [Model on Hugging Face](https://huggingface.co/LourivalGontijo/plantvillage-mobilenetv2)
- **Estimate production and harvest timing.** Each planting gets a production range in kilograms. Once harvests have been recorded, the range runs from the total collected to 20% above it. Before the first harvest, the app uses a simple area-based estimate. The expected harvest date is a fixed 120 days after planting. Both figures are planning estimates calculated by rules. [Estimation code](backend/predictions/services.py)
- **Review the next field task.** The crop calendar and activity history suggest when to check irrigation, fertilize or review a growth stage. With Gemini configured, Fieldbook uses the soil, recent work and available weather data to put the suggestion into words. Calendar-based suggestions also work without an API key.
- **Ask a farming question.** The Gemini assistant supports follow-up questions and plant photos, so a worker can describe a symptom, attach a picture and continue the conversation. Set `GEMINI_API_KEY` in `backend/.env` to enable chat.

## Run locally

The commands below use PowerShell and assume PostgreSQL is running. The [Windows setup guide](SETUP.md) covers prerequisites and the first run.

From the repository root, install the backend dependencies and initialize the local database. The initializer prompts for the PostgreSQL password and writes the local settings to `backend/.env`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe scripts/init_local.py
.\.venv\Scripts\python.exe scripts/run_backend.py 127.0.0.1:8000
```

In a second terminal, start the Flutter web app.

```powershell
cd frontend
flutter pub get
flutter run -d edge --web-port 8080
```

Use the initial administrator account to create a farm owner, then sign in to [Fieldbook](http://127.0.0.1:8080/) as that owner. Create a farm, add a field and start a planting. Record an irrigation or harvest, then open the journal to see the totals. Administrators can manage accounts and the crop catalogue in [Django Admin](http://127.0.0.1:8000/admin/) using the initial admin credentials in `backend/.env`.

For an Android emulator, run the following from `frontend/`, replacing `<device-id>` with the ID from `flutter devices`.

```powershell
flutter run -d <device-id> --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/
```

For a physical phone on the same network, start Django on `0.0.0.0:8000`, add the computer's LAN address to `DJANGO_ALLOWED_HOSTS` and use that address in `API_BASE_URL`.

## Kubernetes deployment

The repository includes a single-node Minikube deployment. Terraform creates the Kubernetes namespace and persistent volume claims for PostgreSQL and uploaded files. Ansible initializes the application credentials. Helm deploys the Flutter web app, Django API and database, with Traefik routing web and API traffic through the same host.

Prometheus collects API metrics for Grafana dashboards and alerts. Filebeat sends request logs through Logstash to Elasticsearch so they can be searched in Kibana. The walkthrough follows a farm from its first API request through a database pod restart, then shows where to find the request in the logs.

[Set up the cluster](devops/SETUP.md) · [Run the deployment walkthrough](devops/README.md)

## Tests

Run the backend checks from the repository root.

```powershell
.\.venv\Scripts\python.exe scripts/test_backend.py
.\.venv\Scripts\python.exe backend/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe scripts/verify_live.py
```

The backend test wrapper runs discovery from `backend/`; running an unlabelled
`manage.py test` from the repository root otherwise discovers no Django tests.
The live runner creates a uniquely named PostgreSQL test database, applies the
real migrations, starts a local Django instance, runs all Flutter HTTP repository
tests, then terminates that instance and removes only its own test database.
It does not populate or erase `farm_app`. PostgreSQL must permit test DB creation.
Set `FLUTTER_ROOT` if your SDK is installed somewhere else.

```powershell
cd frontend
flutter analyze
flutter test
```

Live API tests are skipped in the ordinary widget suite and run by the separate
live runner. Provider connectivity is reported explicitly by the weather live
test. Widget tests cover phone/desktop layouts, navigation, form validation,
filtering, logout and preferences.

## Project layout

- [Backend](backend/) — Django apps for accounts, farms, crops, activities, weather, predictions, recommendations and chat.
- [Frontend](frontend/) — Flutter screens and API clients.
- [Deployment](devops/) — Terraform, Ansible, Helm, metrics and logging configuration.
- [Scripts](scripts/) — local setup, startup and test helpers.
- [Architecture notes and diagrams](docs/) — design notes and PlantUML sources.
