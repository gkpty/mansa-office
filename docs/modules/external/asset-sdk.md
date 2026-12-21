# Asset SDK

`asset-sdk` is Mansa's Python package for product assets: Google Drive and Sheets helpers, product-photo processing, and the pipeline steps behind the `asset` command-line tool. It lives in the **asset-pipeline** repository (`gkpty/asset-pipeline`, folder `packages/sdk`), next to the CLI, the API and the web app that use it.

| | |
| --- | --- |
| Package | `asset-sdk` 0.2.0, imported as `asset_sdk` |
| Python | 3.12 or later |
| Repository | `gkpty/asset-pipeline` (private), `packages/sdk` |
| Full docs | `docs/` in that repository (`make docs` serves them) |
| Releases | Git tags `sdk-v<version>` |

## How the office uses it

The office and the SDK share one Drive layout, `products/<supplier>/<sku>/photos`. Pablo files product photos into it, and the asset pipeline reads from it. See Pablo's [photo stage](../../agents/purchasing/guide.md).

The service does not import the SDK yet. Pablo's photo optimiser (`files/images.py`, `optimise_photo`) does the same job as `asset_sdk.images.optimize`. Once the SDK can be installed from an index, the service should depend on it and drop its own copy.

## Install

Today the package is installed from the private repository at a version tag:

```bash
# base: Drive, Sheets, catalog helpers, image functions
uv add "asset-sdk @ git+https://github.com/gkpty/asset-pipeline.git@sdk-v0.2.0#subdirectory=packages/sdk"

# with extras
uv add "asset-sdk[bg-removal,ai] @ git+https://github.com/gkpty/asset-pipeline.git@sdk-v0.2.0#subdirectory=packages/sdk"
```

After it is on PyPI (next section), it becomes `uv add mansa-asset-sdk` or `pip install mansa-asset-sdk`.

The base install covers Drive, Sheets, the catalog helpers and the image functions. Anything that pulls in a large model or a paid API is an extra:

| Extra | Adds | Needed for |
| --- | --- | --- |
| `bg-removal` | rembg, onnxruntime | Removing photo backgrounds |
| `refine` | scikit-image | Colour and tone matching to a reference shot |
| `ai` | anthropic, openai, google-genai, httpx | AI photo generation and sheet autocomplete |
| `video` | replicate, imageio-ffmpeg, httpx | AI product videos |
| `models` | trimesh, pycollada, fast-simplification | 3D model optimisation |
| `barcodes` | python-barcode | Code 128 labels |
| `pdf` | pypdf | Assembly-instruction PDFs |
| `all` | everything above | The CLI and the API |

## Modules

| Module | What it holds |
| --- | --- |
| `asset_sdk.google` | `auth` (service account or OAuth), `drive` (folders, uploads, moves), `sheets` (read and write rows) |
| `asset_sdk.images` | `optimize` (resize, JPEG/WebP export, colour profiles), `transform` (framing, crops, thumbnails) |
| `asset_sdk.catalog` | SKU sources and ordering: reading the product sheet into SKUs, parents and parts |
| `asset_sdk.stages` | The pipeline steps the CLI runs: `drive`, `photos`, `lifestyle`, `sheet`, `video`, `models` |
| `asset_sdk.config` | Settings read from a TOML file: sheet column names, Drive layout, per-category overrides |

```python
from asset_sdk.google import auth, drive, sheets
from asset_sdk.images.optimize import optimize_image, save_jpeg

auth.use_service_account("/run/secrets/google-sa.json")
rows = sheets.read_rows(sheet_id, "Products")
folders = drive.list_folders(category_folder_id)
```

The public API is everything in the SDK's reference docs. Names that start with an underscore may change in any release.

## Publishing to PyPI

PyPI is public. Once a version is uploaded, anyone can download it, and that version number can never be reused, even if the release is deleted. The steps below make the package public while the repository can stay private. None of them has been done yet.

### 1. Decide what goes public

- **License.** The repository has no license, so nobody may legally reuse the code. Add a `LICENSE` file at `packages/sdk/LICENSE`. MIT is the simplest choice; Apache-2.0 adds a patent grant. Also add `license = "MIT"` and `license-files = ["LICENSE"]` to `pyproject.toml`.
- **Name.** `asset-sdk` is free on PyPI but generic, and easy to confuse. Publish as **`mansa-asset-sdk`** (also free when checked on Dec 21, 2026) and keep the import name `asset_sdk`, so no code changes. Changing the name means changing `name` in `pyproject.toml` and the self-reference in the `all` extra (`mansa-asset-sdk[bg-removal,...]`).
- **Contents.** A local build of the source package has 62 files: the `asset_sdk` source, the tests, the README and `pyproject.toml`. It has no data and no keys. The defaults in `config.py` name Mansa's sheet columns ("latest order", "Subcategory"), which is fine to publish, but say in the README that they are settings.
- **README.** The README is the PyPI project page. Remove "The package is private… never from PyPI", show `pip install mansa-asset-sdk`, and replace the relative link to `../../docs` with a full URL. Relative links break on PyPI, and a link to a private repository is a dead end for everyone else. If the docs stay private, put the essentials (install, extras, quick start) in the README itself.

### 2. Complete the metadata

```toml
[project]
name = "mansa-asset-sdk"
version = "0.3.0"
authors = [{ name = "Torus Digital" }]
license = "MIT"
license-files = ["LICENSE"]
keywords = ["google-drive", "google-sheets", "product-photos", "ecommerce"]
classifiers = [
    "Programming Language :: Python :: 3.12",
    "Operating System :: OS Independent",
    "Topic :: Multimedia :: Graphics",
]

[project.urls]
Documentation = "https://…"   # only if the docs are public
```

Start the PyPI history at 0.3.0, so the first public release is a clean step up from the 0.2.0 Git tag.

### 3. Set up trusted publishing (no API tokens)

1. Create accounts on [pypi.org](https://pypi.org) and [test.pypi.org](https://test.pypi.org), both with two-factor authentication.
2. On each site, go to **Your account → Publishing → Add a new pending publisher**: owner `gkpty`, repository `asset-pipeline`, workflow `publish-sdk.yml`, environment `pypi` (on TestPyPI: `testpypi`), project name `mansa-asset-sdk`.
3. In the GitHub repository, create the environments `pypi` and `testpypi` (**Settings → Environments**). For `pypi`, add yourself as a required reviewer, so each release waits for a click.

GitHub Actions then proves to PyPI which workflow is uploading. No password or token is stored anywhere.

### 4. Add the release workflow

`.github/workflows/publish-sdk.yml` in asset-pipeline:

```yaml
name: Publish asset SDK

on:
  push:
    tags: ["sdk-v*"]          # a tag publishes to PyPI
  workflow_dispatch:          # the button publishes to TestPyPI

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - name: Check the tag matches the version
        if: github.event_name == 'push'
        run: |
          version=$(grep -m1 '^version' packages/sdk/pyproject.toml | cut -d'"' -f2)
          test "sdk-v$version" = "$GITHUB_REF_NAME"
      - run: uv run --package asset-sdk pytest packages/sdk/tests
      - run: uv build packages/sdk --out-dir dist
      - run: uvx twine check dist/*
      - uses: actions/upload-artifact@v4
        with: { name: dist, path: dist }

  testpypi:
    if: github.event_name == 'workflow_dispatch'
    needs: build
    runs-on: ubuntu-latest
    environment: testpypi
    permissions: { id-token: write }
    steps:
      - uses: actions/download-artifact@v4
        with: { name: dist, path: dist }
      - uses: pypa/gh-action-pypi-publish@release/v1
        with: { repository-url: "https://test.pypi.org/legacy/" }

  pypi:
    if: github.event_name == 'push'
    needs: build
    runs-on: ubuntu-latest
    environment: pypi
    permissions: { id-token: write }
    steps:
      - uses: actions/download-artifact@v4
        with: { name: dist, path: dist }
      - uses: pypa/gh-action-pypi-publish@release/v1
```

The `uv run --package` line uses the workspace's name for the package. After the rename it is `--package mansa-asset-sdk`.

### 5. Rehearse on TestPyPI

1. Run the workflow from the **Actions** tab (the `workflow_dispatch` button). It uploads to TestPyPI.
2. In a clean folder, check that the package installs and imports:

   ```bash
   uv venv /tmp/sdk-check && source /tmp/sdk-check/bin/activate
   uv pip install --index-url https://test.pypi.org/simple/ \
       --extra-index-url https://pypi.org/simple/ "mansa-asset-sdk[pdf]"
   python -c "import asset_sdk, asset_sdk.google.drive; print(asset_sdk.__name__)"
   ```

3. Read the project page on test.pypi.org: the README, links and metadata are exactly what pypi.org will show.

### 6. Release

1. Follow the SDK's own releasing guide: bump the version, then run `make lint`, `make test` and `make docs-build`.
2. Merge to `master`, tag the merge commit and push the tag: `git tag sdk-v0.3.0 && git push origin sdk-v0.3.0`.
3. Approve the `pypi` environment when GitHub asks. The workflow uploads the release.
4. In each project that uses the SDK, replace the Git dependency with `mansa-asset-sdk>=0.3,<0.4` and update the lock file. In this repository that means adding it to `service/pyproject.toml` and switching Pablo's photo optimiser to `asset_sdk.images.optimize`.

To take back a bad release, **yank** it on PyPI (Manage → Releases → Yank). New installs then skip it, but it stays downloadable for anyone who pins that exact version. Fix it in a new version number.
