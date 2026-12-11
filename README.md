# Tannoy

Tannoy manages Ubuntu Summit talks: it ingests CFP submissions from Discourse, schedules
them into programmes, generates speaker banners, and publishes talks back to Discourse.

The project is a Django app (`tannoy/`) packaged as a rock (`rockcraft.yaml`) and deployed
with a Juju charm (`charm/`).

```
tannoy-rock/
├── charm/          Juju charm (charmcraft.yaml, paas-config.yaml)
├── tannoy/         Django project (manage.py, events app, migrate.sh)
├── requirements.txt
└── rockcraft.yaml  Rock definition
```

## 1. Local development

### Prerequisites

- Python 3.12 or newer (3.14 is what the project is tested with)
- Git

### Set up

```bash
cd tannoy-rock/tannoy
python3 -m venv .venv
source .venv/bin/activate
pip install -r ../requirements.txt
```

### Environment file

Create `tannoy/.env` (it is git-ignored and must never be committed). Values are read at
startup by `python-dotenv`. Real environment variables take priority over the file.

```
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=["localhost","127.0.0.1"]
LOCAL=1                       # use the local SQLite database instead of PostgreSQL
DISCOURSE_URL=http://discourse-server
DISCOURSE_API_KEY=...         # an All Users API key, see "Discourse" below
DISCOURSE_API_USERNAME=...
DISCOURSE_CATEGORY=ubuntu-summit
```

Without `LOCAL`, the app uses PostgreSQL and reads `POSTGRESQL_DB_NAME`,
`POSTGRESQL_DB_USERNAME`, `POSTGRESQL_DB_PASSWORD`, `POSTGRESQL_DB_HOSTNAME` and
`POSTGRESQL_DB_PORT`.

### Database and run

```bash
cd tannoy
python manage.py migrate
python manage.py createsuperuser
python manage.py loaddata events/fixtures/placeholder_data.json   # optional sample data
python manage.py runserver
```

The site is at http://127.0.0.1:8000/ (the dashboard). Background tasks (banner generation and
Discourse publishing) need a worker in a second terminal:

```bash
python manage.py ox_worker
```

### Tests

```bash
python manage.py test events
```

### Static files and uploads

- Static files (CSS, JavaScript, images) are served by WhiteNoise. Run
  `python manage.py collectstatic --noinput` before serving with `DEBUG` off.
- Uploaded files (speaker headshots, talk banners) are written to `media/` under the project.

## 2. Discourse

- **API key:** use a Discourse API key with **All Users** scope. A key tied to one user
  returns `403` when tannoy posts as another user (the speaker).
- **Ingest:** `python manage.py ingest_discourse --dry-run` reads `[CFP Submission]`
  messages from the `ubuntu-summit-core` group inbox. Each submission needs a `Summit`
  (or `Summit code`) field matching an event code, and the primary speaker needs a
  `Fullname` and a Discourse username. Submissions that don't meet this are skipped
  with a message. Re-running updates existing talks rather than duplicating them.
- **Publishing:** talks are published as topics in `DISCOURSE_CATEGORY`, posted as the
  main speaker. Republishing updates the existing topic.

## 3. Build the rock

The rock is built from `rockcraft.yaml`. It copies the `tannoy/` project into the image
but leaves out `.env`, `db.sqlite3` and `media/`.

```bash
cd tannoy-rock
rockcraft pack
```

This produces `tannoy_<version>_amd64.rock`. Bump `version:` in `rockcraft.yaml` for each
build. Check the exclusions after packing (no `.env` in the image):

```bash
rockcraft expand-extensions     # shows the generated parts
```

Publish the rock to a registry that Juju can reach:

```bash
rockcraft.skopeo copy oci-archive:tannoy_<version>_amd64.rock docker://<registry>/tannoy:<version>
```

## 4. Build the charm

```bash
cd tannoy-rock/charm
charmcraft pack
```

This produces `tannoy_amd64.charm`. Rebuild the charm whenever `charm/charmcraft.yaml` changes,
such as the config options or the S3 bucket.

## 5. Deploy with Juju

Prerequisites: a Kubernetes model, a PostgreSQL charm to integrate with, and an S3 bucket for
uploaded files (speaker headshots and talk banners).

```bash
# Deploy the charm with the rock image
juju deploy ./charm/tannoy_$(dpkg --print-architecture).charm tannoy \
  --resource app-image=localhost:32000/tannoy:<version>

# Database
juju deploy postgresql-k8s postgresql --trust
juju integrate tannoy postgresql

# Uploaded files (any S3 provider, for example the s3-integrator charm)
juju deploy s3-integrator s3 --channel edge
juju config s3 bucket=<bucket> endpoint=<s3-endpoint> region=<region>
juju run s3/leader sync-s3-credentials access-key=<key> secret-key=<secret>
juju integrate tannoy s3
```

Check the resource name the charm expects with `juju resources tannoy`, and pass the matching name
in `--resource`.

### Configure

Set the options that are not secret. Secret values should go in a file so they don't end up in
your shell history:

```bash
juju config tannoy \
  django-debug=false \
  django-allowed-hosts=10.169.69.86 \
  url-prefix=/tannoy-tannoy \
  discourse-url=http://discourse-server \
  discourse-api-username=zemogle \
  discourse-category=ubuntu-summit

juju config tannoy --file=secrets.yaml   # contains discourse-api-key
```

`secrets.yaml`:

```yaml
tannoy:
  discourse-api-key: <All Users API key>
```

Store the Django secret key as a Juju secret, not in the config file. The secret must have a single
`value` key:

```bash
juju add-secret tannoy-secret-key value=<long random string>
juju grant-secret tannoy-secret-key tannoy
juju config tannoy app-secret-key=<secret-id-from-the-add-secret-output>
```

Set `url-prefix` only if the proxy serves the site under that path. It changes every link and
static URL. Put `DJANGO_URL_PREFIX` in the staging environment only, not in local `.env`.

### What runs automatically

- **Migrations and collectstatic:** `migrate.sh` runs on every start and upgrade.
- **Background worker:** the `ox-worker` service runs `manage.py ox_worker` next to the web app.
- **Upload storage:** uploads go to the S3 bucket from the `s3` relation. The app reads the `S3_*` environment variables that the charm sets.

### After deploying

Create an admin user (the password is printed once in the action output):

```bash
juju run tannoy/0 create-superuser username=admin email=admin@example.com
```

Load sample data into an empty staging database only. It uses fixed IDs and overwrites rows that
already exist with the same IDs:

```bash
juju ssh --container app tannoy/0
# inside the container: set the environment from the Pebble plan, then
cd /app
python3 manage.py loaddata talks_26_10
```

## 6. Upgrading

1. Make the code change, run the tests, and commit.
2. Bump `version:` in `rockcraft.yaml`, then `rockcraft pack` and publish the rock.
3. If the charm changed, `charmcraft pack` in `charm/`.
4. Refresh the deployment:

```bash
juju refresh tannoy --path ./tannoy_$(dpkg --print-architecture).charm --resource app-image=localhost:32000/tannoy:<version>
```

Migrations and collectstatic run automatically on the refreshed app.

## 7. Troubleshooting

| Symptom | Check |
| --- | --- |
| "Webserver configuration check failed" | `juju debug-log --application tannoy --replay` and look for the traceback. A missing PostgreSQL driver or an import error shows here. |
| Discourse publish returns 403 | The API key is not an All Users key, or the speaker has no Discourse username. |
| Headshots or banners fail to upload or display | The `s3` relation is missing or the bucket credentials are wrong. Check `juju status` for the `s3` relation and the `S3_*` variables in the app's Pebble plan. |
| Background tasks never finish | The `ox-worker` service is not running. Check the Pebble services for the `app` container. |
| Ingest skips submissions | The command output lists the reason for each skipped topic. |
