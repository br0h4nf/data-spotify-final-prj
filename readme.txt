SPOTIFY TRACK ANALYTICS — CS/STAT 3654
Bradley Fisher [BE] / Srinathan Raghunathan [FE]

START HERE
Verified public dashboard: https://spotify-analytics-hxj3srf7nq-uc.a.run.app

The supplied dataset and proposal remain unchanged. needs.txt is the final rubric.
The project implements the full analytics pipeline, 25 static figure files,
40 interactive analysis views in 8 Dash tabs, individual report review copies,
and a group presentation. The UI uses basic Bootstrap styling.

QUICK START (this workspace)
  python app.py
  Open http://127.0.0.1:8050
The .packages folder contains workspace-local dependencies. bootstrap.py adds
that folder to Python's import path. It is not included in submission archives.

CLEAN INSTALL (Windows PowerShell, Python 3.14)
  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  .\.venv\Scripts\python.exe app.py
For a new installation, omit the workspace's .packages directory so the virtual
environment supplies the dependencies. Gunicorn is used only inside Linux Docker.

PYCHARM (required by the course)
Open this folder as a PyCharm project, choose the .venv Python interpreter, and
set the working directory to this folder. Run analysis.py, figures.py, app.py,
and documents.py using Python run configurations. Development here was executed
through a terminal; verify the final run in your required PyCharm environment.

REBUILD ALL OUTPUTS
  python analysis.py
  python figures.py
  python verify.py
  python app.py
In a second terminal (with Chrome installed and playwright available):
  python -m pip install playwright
  python browser_check.py
  python documents.py
analysis.py performs offline fitting. Dashboard callbacks never retrain models.
documents.py generates two editable Word reports, two PDFs, and a PPTX with notes.
Static plots and genuine dashboard screenshots are included in the PDFs.
Speaker notes and a demo sequence are in deliverables/presentation_notes.txt.
The PDF includes a paginated table of contents and all Python source in an appendix.

FILES AND OWNERSHIP
  analysis.py [BE]        cleaning, grouped splits, tests, models, clustering
  figures.py [FE]         required static plots and written observations
  app.py [FE]             Dash/Plotly/Bootstrap layout and callbacks
  bootstrap.py [BE]       local dependency path support
  verify.py [BE/FE]       leakage, export, endpoint, and analysis-view checks
  browser_check.py [FE]   actual browser interactions and screenshots
  documents.py [BE/FE]    reports, tables, presentation, and source appendix
  Dockerfile [FE]         production image with Gunicorn
  deploy.ps1 [FE]         Cloud Run deployment and public health check
  results/                full-precision CSVs and JSON audit metadata
  deliverables/           report PDFs/DOCX, PPTX, notes, figures, screenshots

METHODS AND POPULATIONS
Raw: 114,000 rows. Cleaned: 113,550 rows, 89,741 unique track IDs, 114 genres.
Remove 450 exact duplicate records after dropping the exported index.
Retain cross-genre labels. Missing text is not a model predictor.
Seed: 3654 throughout. 80/20 group-random development/test split by track_id.
Training uses 16,000 development IDs (20,261 rows) for practical KNN/CV costs.
Held-out test: 22,687 rows / 17,949 IDs. No track-ID leakage.
Three-fold GroupKFold refits preprocessing inside each fold. No test-set tuning.
Artists can overlap: 5,428 names are shared between training and held-out test.
Genre models exclude popularity, names, artist_count, IDs, and target leakage.
Regression uses popularity as a separate continuous outcome.
Exploratory PCA uses all unique tracks; supervised PCA/LDA use training only.
Clustering fits 20,000 unique tracks and assigns all unique tracks. Silhouette
uses a fixed 1,500-track sample. K-means picks maximum silhouette; GMM picks BIC.
Cross-genre cluster composition divides each song's weight across its labels.
There are no timestamps: ACF is inapplicable. CSV order is not a time series.
Normality tests approved: Shapiro–Wilk, D'Agostino–Pearson, Anderson–Darling.
IQR-filtered training is a sensitivity variant; the test set remains unchanged.
Statistical results describe associations, not causal effects.

DASHBOARD
Empty genre selection means all genres. Descriptive views respect genre,
popularity, duration, and explicit filters. Numerical/categorical selectors
control feature plots. Models are fixed offline results; use the Analysis view,
Classifier, genre, and Clustering method selectors to inspect them.
Confusion submatrices omit errors to hidden genres; clear genres to see all.
Each analysis displays an observation, a table, and a CSV download.
Displayed floats use two decimals; small p-values show <0.01, not exact zero.
Downloads preserve numerical precision. Large previews are explicitly capped.

GCP DEPLOYMENT
Project: cs3654-hw4-511517. Service: spotify-analytics. Region: us-central1.
The requested public deployment uses Google Cloud Run with the Dockerfile.
Authenticate using the Google Cloud CLI, then run:
  gcloud auth login
  .\deploy.ps1
If using the workspace-local SDK:
  .\.tools\google-cloud-sdk\bin\gcloud.cmd auth login
The script enables Run/Build/Artifact Registry, deploys the source, and checks
the public /health endpoint. Cloud Build and Cloud Run may require billing
and appropriate IAM roles on the project. Credentials are never packaged.
Memory: 2 GiB, 1 CPU, zero minimum instances, maximum 2, concurrency 8.
The script writes results/deployment.json only after successful health checking.
Run python documents.py afterward to insert the verified URL on report covers.
Official instructions:
  https://docs.cloud.google.com/run/docs/deploying-source-code
  https://docs.cloud.google.com/run/docs/authenticating/public

SUBMISSION REVIEW
Each student submits their own report. Both generated copies describe the shared
analysis; each author must confirm actual contributions and personalize the
individual discussion. Do not claim the assigned roles prove actual authorship.
Check any required AI/tool disclosure against course policy.
The handout says references in "API format"; confirm whether APA was intended.
Required public URL is complete only when results/deployment.json is verified.
Rehearse the 15-slide presentation with the live demo for 15–20 minutes.
Group presentation: December 8, 2026. Individual PDF/code: December 9, 2026,
11:59 PM America/New_York, via Canvas. Upload/recording are student actions.

REPRODUCIBILITY AND RESULT CONTRACT
All CSV fields have headers. No exported Python/pickle model is required to run
the dashboard. row_id joins cleaned rows, splits, predictions, and outlier flags;
track_id joins unique-track embeddings and source rows. Full contracts and the
rubric mapping are in data_dictionary.txt and rubric_checklist.txt.
Verification outputs: results/verification.json and browser_verification.json.
Environment versions, input SHA256, seed, and split counts are exported.
