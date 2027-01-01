# CropCure AI: CNN-Based Crop Disease Diagnosis with Retrieval-Driven LLM Support

CropCure AI is an academic final-year B.Tech AIML major project designed to assist Indian farmers with leaf-level crop disease diagnosis and agronomically grounded guidance. The system integrates a PyTorch Convolutional Neural Network (CNN) for visual disease identification, a Retrieval-Augmented Generation (RAG) pipeline for domain-verified agricultural knowledge, and a multilingual interface supporting **English and all 22 scheduled Indian languages**.

---

## Key Features

1. **Computer Vision Disease Diagnosis:**
   - Evaluates leaf images across 17 distinct disease and healthy classes covering Apple, Corn (Maize), Potato, and Tomato.
   - Provides predicted disease, visual confidence percentage, and top-3 candidate predictions.

2. **Uncertainty-Aware Safe Prediction:**
   - Detects when visual confidence drops below the 50% threshold.
   - Displays a prominent advisory banner and compares top candidate alternatives to prevent premature or incorrect chemical application.

3. **Retrieval-Augmented LLM Agricultural Guidance (RAG):**
   - Retrieves verified disease descriptions, symptoms, cultural treatments, and prevention measures from `rag/crop_data.json`.
   - Uses Groq or a configured OpenAI-compatible endpoint. Confirm recommendations with a local agricultural expert.

4. **Multilingual interface and voice assistant**
   - Select a language for navigation, forms, chat replies and speech. Ask by voice or type a question. Use Listen to replay an answer.
   - Persistent language selection saved across sessions using `localStorage`.

5. **Dedicated Government Schemes Directory (`frontend/schemes.html`):**
   - Curated directory of verified central agricultural initiatives (PMFBY crop insurance, PM-KISAN, PMKSY irrigation, Kisan Credit Card, etc.) linking directly to official `.gov.in` and `.nic.in` portals.

6. **Nearby Agricultural Input Dealers (`frontend/shops.html`):**
   - Search utility for certified seeds, fertilizers, approved pesticides, and farm equipment by town or postal PIN code via verified Google Maps and OpenStreetMap queries.
   - Search by town or PIN without granting device location permission.
   - Under **Nearby shops → Become a supplier**, sign in by email or Google and save a fertilizer shop. One shop belongs to each account. Reopen it from **My account** to edit it.
   - Publishing is optional. Checking the box shares the shop name, address, town, state, PIN and business phone. Uncheck it and save to hide the listing. Search the exact town, state or PIN under All shops or Fertilizers. Listings are self-reported. Verify the dealer’s licence before buying.

7. **Agriculture Expert Support (`frontend/experts.html`):**
   - National Kisan Call Centre hotline (**1800-180-1551**, 6:00 AM – 10:00 PM, 22 languages).
   - Direct search for district Krishi Vigyan Kendras (KVKs) and State Agriculture Departments.
   - Interactive Consultation Summary Generator with one-click clipboard copying for sharing diagnostic context with agronomists.

8. **Dedicated Technical Model Performance Section (`frontend/performance.html`):**
   - Segregated technical view for researchers and project evaluators displaying overall accuracy, top-3 accuracy, macro/weighted metrics, per-class performance tables, and confusion matrix.

---

## Supported Crops and Disease Classes (17 Classes)

| Crop | Supported Classes |
|---|---|
| **Apple** | Apple Scab, Apple Rust, Apple (Healthy) |
| **Corn (Maize)** | Corn Gray Leaf Spot, Corn Leaf Blight, Corn Leaf Rust |
| **Potato** | Potato Early Blight, Potato Late Blight, Potato Leaf Blight, Potato Leafroll Virus, Potato (Healthy) |
| **Tomato** | Tomato Bacterial Spot, Tomato Early Blight, Tomato Late Blight, Tomato Leaf Mold, Tomato Septoria Leaf Spot, Tomato (Healthy) |

---

## System Architecture

```
[ Farmer Web UI (HTML5 / Vanilla CSS / ES6 JS) ]
      │                               ▲
      │ (Multipart / JSON HTTP)       │ (Localized JSON Response)
      ▼                               │
[ Flask Backend API (backend/app.py) ]
      ├──> [ CNN Inference Engine (inference/cnn_inference.py) ]
      │         └── PyTorch Model Weights (models/best_model.pth)
      │
      ├──> [ RAG Knowledge Retriever (rag/retriever.py) ]
      │         └── Verified Knowledge Base (rag/crop_data.json)
      │
      └──> [ Grounded LLM Service (rag/llm_service.py) ]
                └── Groq API Server-Side Call (GROQ_API_KEY from .env)
```

---

## Model Evaluation & Performance (Source of Truth)

Metrics evaluated on the holdout unified test split of **1,903 test images** (`results/cnn_evaluation/test_metrics.json`):

- **Overall Test Accuracy:** 84.92% (1,616 / 1,903 correct)
- **Top-3 Accuracy:** 94.38%
- **Macro Average:** Precision = 0.6114, Recall = 0.6025, F1-Score = 0.5896
- **Weighted Average:** Precision = 0.8562, Recall = 0.8492, F1-Score = 0.8492
- Detailed per-class breakdowns and confusion matrix are available on the Model Performance page (`frontend/performance.html`) or in `results/cnn_evaluation/`.

---

## Setup

Use Python 3.10–3.12. For Windows, extract the entire project, stop any previous server on port 5000, then double-click **Start-CropCure.cmd**. It installs the web dependencies in a local virtual environment if needed, starts Flask and opens [localhost:5000](http://localhost:5000/). Keep its window open. The first run and sign-in require internet access.

For the full machine learning dependencies, run these commands in the project root. Activate the virtual environment using the command for your platform.

```sh
python -m venv .venv
# macOS or Linux
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
```

The repository includes the built Neon Auth client in `frontend/account.bundle.js`. Only developers changing `client/account.js` or its dependencies need Node.js 20 or newer. Run `npm ci` and `npm run build`, then commit the updated bundle with the source.

### Local sign-in

Open the Flask site at [localhost:5000](http://localhost:5000/). Opening an HTML file directly or using a static server such as Live Server skips the Flask API. Select **Sign in** and choose **Create account** for a new email address or **Continue with Google**. If you previously ran an older copy, restart Flask and refresh with Ctrl+F5.

When there is no `.env` next to `app.py`, **Start-CropCure.cmd** uses CropCure's public development Neon Auth service. These are real accounts. The launcher ignores any unrelated database and auth settings inherited from Windows for this process only. It does not edit your files or system settings. Supplier storage still needs the matching `DATABASE_URL`.

For an independent project, create `.env` next to `app.py` and set its own `NEON_AUTH_BASE_URL`, `DATABASE_URL` and optional `NEON_AUTH_JWKS_URL` before signing up. Restart the server after changing settings. On localhost, the built-in sign-in address can also be used with CropCure's own direct or pooled database connection. Hosted sites require an explicit Auth URL.

If the sign-in window asks for `NEON_AUTH_BASE_URL`, stop the old server, restart from the extracted folder, then check [the local sign-in configuration](http://localhost:5000/api/auth/config). It should show the public HTTPS Auth URL ending in `/auth`. For the original CropCure project, the setting is

```dotenv
NEON_AUTH_BASE_URL=https://ep-tiny-water-brh8u2o1.neonauth.c-6.ap-southeast-1.aws.neon.tech/neondb/auth
```

### Configure Neon

1. Enable managed Neon Auth (Better Auth) on the Neon branch that stores shops. Enable email/password and Google. Development can use shared Google credentials. For production, configure your own Google OAuth app, trusted HTTPS origin, SMTP and email verification. Set the OAuth redirect URI to the Auth base URL followed by `/callback/google`.
2. Copy `.env.example` to `.env` only if you do not already have one. Set `DATABASE_URL` to the Neon connection string for that database, including TLS options. Set `NEON_AUTH_BASE_URL` to the branch Auth URL including the database and `/auth` path. Optionally set `NEON_AUTH_JWKS_URL` from the Neon console. Never put a database password, Google secret or model API key in frontend files.
3. Run `python -m flask --app backend.app suppliers init` once for a new branch. This creates the table in `backend/schema.sql`. The SQL endpoint uses HTTPS and parameterized queries. Flask verifies the signature, issuer, audience and expiration of each Neon access token before using its subject as the owner. An issued token remains usable until it expires.

### Configure the assistant

Set `GROQ_API_KEY` and optionally `GROQ_MODEL` on the server. Alternatively, set `LLM_CHAT_URL` to a complete OpenAI-compatible chat completions URL, plus `LLM_API_KEY` and `LLM_MODEL`. Set `LLM_TIMEOUT_SECONDS` for slower local inference. Use a dedicated key for each provider. The app does not store chat transcripts or audio in Neon. Questions and diagnosis context are sent to the configured model.

The English retriever uses MiniLM and FAISS, with a keyword fallback if model packages are unavailable. For other languages the assistant receives the compact crop knowledge base or matching image candidate records. The default prompt requests the selected language and script. Output quality depends on the model.

For a generator that mixes languages, install `bhashantar==0.1.1` and set `INDICTRANS_MODEL_DIR` to a local copy of [IndicTrans2 en-indic dist-200M in CTranslate2 format](https://huggingface.co/zaidwhys/indictrans2-en-indic-dist-200M-ct2-int8). In this mode the model answers in English and the translator renders the answer in the selected language before display and playback. The translation model is optional and excluded from the download.

### Run locally

```sh
python app.py
```

Visit [http://localhost:5000](http://localhost:5000) in a browser. Use the Flask origin for pages, language files and API calls. For image diagnosis, provide the existing trained checkpoint at `models/best_model.pth`. The account, supplier and text chat features work independently of the image checkpoint.

### Compact mobile layout

At widths up to 960 CSS pixels, the menu button opens all eight navigation links. The language selector stays in the header. On phones up to 540 pixels wide, tap the person icon to sign in or manage your account. Open **Nearby shops** and select **Become a supplier** to register a fertilizer shop.

Tap a notice heading to read the full guidance. After choosing a leaf image, the upload area shrinks to keep the preview and analysis button together. In landscape on short screens, the assistant places the voice controls beside the conversation. Wide performance tables scroll inside their own cards.

### Languages and speech

The language list lives in `frontend/languages.json` and translations in `frontend/locales/`. New translations were generated with AI4Bharat IndicTrans2 (Gala et al., TMLR 2023) and need fluent-speaker review. Some source records, technical metrics and external sites remain in their original language.

- Voice input uses browser speech recognition on localhost or HTTPS with microphone permission. The browser may process audio remotely. The recognized question is submitted automatically. If recognition is unavailable, type the question.
- Playback prefers a matching browser voice. The local eSpeak NG fallback supports Assamese, Bengali, English, Gujarati, Hindi, Kannada, Konkani, Malayalam, Marathi, Nepali, Odia, Punjabi, Sindhi, Tamil, Telugu and Urdu. Bodo, Dogri, Kashmiri, Maithili, Manipuri, Sanskrit and Santali require matching device voices. With no available voice, the text remains readable.
- The fallback sends the reply text to Flask, generates a temporary WAV in memory and serves it without caching. Use Stop to cancel. Language changes stop active playback.

---

## Running Tests

Run the feature suite without external credentials or the CNN checkpoint.

```sh
python -m pip install pytest
python -m pytest -q backend/test_features.py
```

The original integration and frontend flow suites also need the training project’s omitted test images, CNN checkpoint and configured model access.
```powershell
python backend/test_integration.py
```

Run the end-to-end frontend data flow simulation:
```powershell
python backend/test_frontend_flow.py
```

Verify JavaScript syntax:
```powershell
node -c frontend/script.js
node -c frontend/translations.js
```

---

## Files Excluded from Version Control (`.gitignore`)

The following files are strictly excluded from the Git repository:
- `.env` (contains sensitive API keys).
- `.venv/`, `venv/` (Python virtual environment directories).
- `models/*.pth` (large binary model weights).
- `datasets/`, `data/` (raw training/test image sets).
- `rag/faiss_index.bin` (locally generated vector cache).
- `*.log`, `__pycache__/`, `.pytest_cache/` (runtime logs and compiled bytecode).

The structured domain knowledge bases (`rag/crop_data.json` and `rag/government_schemes.json`) are lightweight and tracked in the repository.

---

## Limitations and Agronomic Notice

1. **Preliminary Machine Assessment:** CNN predictions are visual estimates based on training distributions. Real-world field conditions (shadows, background foliage, multiple co-occurring pathogens) can reduce confidence.
2. **Mandatory Expert Confirmation:** Diagnoses with confidence below 50% must be treated as provisional. Farmers should verify symptoms against candidate descriptions or consult a local Krishi Vigyan Kendra (KVK) scientist before taking action.
3. **No Automated Chemical Prescriptions:** CropCure AI does not automatically prescribe chemical dosages or spray schedules. Farmers must seek physical confirmation from local agricultural officers before purchasing or applying synthetic fungicides or pesticides.
4. **Helpline Operating Hours:** The national Kisan Call Centre (**1800-180-1551**) operates from 6:00 AM to 10:00 PM; farmers should verify regional language staffing through official channels.

---

## Academic Disclaimer
This project was developed as a final-year B.Tech Major Project in Artificial Intelligence & Machine Learning (AIML). It is intended for educational, research, and advisory support purposes.
