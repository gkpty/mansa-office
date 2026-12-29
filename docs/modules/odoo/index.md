# Odoo modules

Mansa's own Odoo modules live in the **torus-odoo** repository (`gkpty/torus-odoo`), one folder per module. Odoo.sh builds every branch of that repository, so a module reaches staging or production by being pushed to the matching branch.

| Module | What it does | Page |
| --- | --- | --- |
| `l10n_pa_digifact` | Panamanian electronic invoices (factura fiscal) through Digifact | [Factura electrónica (Digifact)](l10n_pa_digifact.md) |
| `mansa_projects` | Remodel projects, vendor calendar, CRM rules and showroom transfers, replacing the manual setup in odoo-config | [Mansa Projects module](mansa_projects.md) |
| `mansa_projects_whatsapp` | Opportunities from WhatsApp messages. Installs itself with `mansa_projects` when the WhatsApp app is present | [Mansa Projects module](mansa_projects.md#whatsapp) |

## Branches

| Branch | Odoo.sh stage | Database |
| --- | --- | --- |
| `master` | Production | The live database |
| `staging` | Staging | A copy of production, made when the branch is built |
| Any other branch | Development | A fresh database with demo data |

A new staging branch has a new URL and database name. Update `ODOO_URL` and `ODOO_DATABASE` in `service/.env` and create a new API key there. See [Platform](../../platform.md).

## Installing a module

1. Merge the module into the branch: a pull request to `staging` first, then from `staging` to `master`.
2. Odoo.sh builds the branch. A module that is new to the database is not installed automatically. In Odoo, turn on developer mode, then go to **Apps → Update Apps List**. Search for the module (remove the "Apps" filter) and click **Activate**.
3. From the Odoo.sh shell of a build, the same install is:

   ```bash
   odoo-bin -d <database> -i <module> --stop-after-init
   ```

## Updating a module

Raise the module's `version` in `__manifest__.py` (for example `19.0.1.0.0` to `19.0.1.1.0`) in the same pull request as the change. When Odoo.sh builds a branch, it updates every installed module whose version went up. Without a version bump, the new Python code runs, but new fields, views and data are not loaded until someone upgrades the module by hand: **Apps**, open the module, then **Upgrade**.

## Tests

Every pull request runs the tests of both modules on a throwaway Odoo 19 Community and PostgreSQL (`.github/workflows/tests.yml`). To run them on your machine with Docker:

```bash
docker run -d --name odoo-pg -e POSTGRES_USER=odoo -e POSTGRES_PASSWORD=odoo -e POSTGRES_DB=postgres postgres:16
docker run --rm --link odoo-pg:db -v ~/Desktop/torus-odoo:/mnt/extra-addons odoo:19 \
  odoo --db_host=db --db_user=odoo --db_password=odoo \
       --addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons \
       -d test_modules -i l10n_pa_digifact,mansa_projects \
       --test-tags /l10n_pa_digifact,/mansa_projects --stop-after-init --log-level=test
```

The last line of the log reads `0 failed, 0 error(s) of N tests` when everything passes. The test run uses Odoo Community, so code that needs an Enterprise app (Field Service, Sign, WhatsApp, the Gantt start dates) is checked on staging instead.
