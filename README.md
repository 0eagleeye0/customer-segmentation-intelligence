# Customer Segmentation Intelligence – Website (Flask)

A small web application for Challenge 17. It lets you pick one of six trained machine-learning models, enter a new customer's details, and see the predicted segment, the probability of each segment, and the traits behind the decision. A project chatbot is available on every page.

## Quick start (Windows)

1. Install **Python 3.12** (3.12.10 is the last 3.12 release with a Windows installer). Tick *Add python.exe to PATH* during setup.
2. Put the chatbot key in a file named `.env` next to `app.py` (copy `.env.example`):
   ```
   GAPGPT_API_KEY=your_key_here
   ```
   The site works without a key; only the chatbot needs it.
3. Double-click `run.bat`. The first run creates a virtual environment and installs the packages. Then open the address printed after `Running on` (for example `http://127.0.0.1:5000`).

### Manual start

```
py -3.12 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

On Linux or macOS use `python3.12 -m venv venv`, `source venv/bin/activate`, then the same `pip` and `python` commands.

Notes:
- `scikit-learn` must be exactly 1.9.1 because the `model.joblib` files were saved with that version.
- The Automobile and Vehicle Insurance models are CatBoost models, so `catboost` must be installed. It has no ready-made package for very new Python versions (such as 3.15) and will fail to build there. Use Python 3.12 or 3.13.
- If you stop the server and start it again, the printed port may differ. Always use the address shown in the terminal.
- After editing `.env`, restart the server.

## Pages

- `/` – Home: six boxes, one per model.
- `/model/<name>` – Box 1 is the **New customer** form (the six most important fields, plus "More details"). After **Predict segment**, box 2 opens with the charts for that customer and a **Model performance** tab.
- `/about` – What the project does, how to read the results, and a description of each model.
- `/dna` – **Customer DNA**: your saved prediction history. Every prediction made on any of the six models is stored in your own browser (local storage; the server stores nothing). The page shows an overview, one card per model, and one card per customer (predicted segment, probabilities, strategy, details, DNA code and profile label), with *Run again*, *Delete*, a model filter, *Export CSV* and *Clear history*.
- **Recommended strategy** – after each prediction, box 2 suggests how to treat customers of the predicted segment. The texts are written from the segment profiles and findings (see `STRATEGIES` in `registry.py`); they are starting points, not model output. Borderline customers get an extra note.
- **Profit calculator** – under the form on the four two-class models (SUV, Auto Insurance, Vehicle Insurance, Telecom); not on Wholesale or Automobile. See below.
- Round button, bottom right – project chatbot (on every page).

## Project files

| File | Purpose |
|---|---|
| `app.py` | Flask routes and API: `/api/predict/<name>`, `/api/chat` |
| `predictor.py` | Loads `model.joblib`, validates the form, predicts, computes probabilities and the reasons |
| `charts.py` | Per-customer charts (matplotlib) |
| `dna.py` | DNA profile of one customer (code, typical / distinctive label), saved with every prediction |
| `population_stats.json` | Quantiles and category shares of every dataset (used for the DNA profile) |
| `build_population_stats.py` | Rebuilds `population_stats.json` from the training data |
| `profit.py` | Builds the Profit calculator curve from `test_scores.csv` |
| `make_test_scores.py` | Creates the unseen-customer scores for the calculator |
| `chatbot.py` | Project chatbot (from `ChatBotAI.py`, with the API key moved to `.env`) |
| `registry.py` | List of the six models, About-page texts, readers for saved metrics and charts |
| `form_specs.json` | Form fields of each model (built by `build_form_specs.py` from the training data) |
| `customer_intelligence/` | `datasets.py` and the training outputs (`model.joblib`, metrics, segment profiles) |
| `static/js/history.js`, `history-page.js` | Browser history store and the Customer DNA page |
| `static/js/profit.js` | Profit calculator logic and chart (also testable in Node) |
| `static/model_charts/` | Ready-made charts from `model_charts.py`, shown on the Model performance tab |
| `templates/`, `static/` | HTML, CSS and JavaScript |
| `run.bat` | One-click start on Windows |

## Profit calculator

The user types the cost of contacting one customer, the profit of one success, optionally the chance that a contact works and the size of the customer list. A slider sets the share of customers to contact, highest model score first, and the page shows customers contacted, target customers found, total cost, net profit, the comparison with contacting everyone, and a profit-versus-share chart with the best share marked.

How it is measured:
- The saved `model.joblib` files were trained on **all** customers, so they are not used here.
- `make_test_scores.py` repeats the exact split of `train.py` (including `StratifiedGroupKFold` for datasets with a `group` setting), fits the same winning model on the training part only, scores the unseen test customers, and writes `outputs/<name>/test_scores.csv` (`y_true`, `score`) and `test_scores.json`. It checks that the test accuracy equals the one in `metrics.json`.
- The site reads that file once, sends a 101-point curve to the browser, and the slider is calculated in JavaScript (`static/js/profit.js`, no libraries, inline SVG chart).
- Net profit at share k = targets found × profit × success rate − customers contacted × cost, scaled to the list size with the positive rate of the test customers. The random-contact line is shown for comparison.

Generating the score files:
```
python make_test_scores.py              # all missing files (run.bat does this automatically)
python make_test_scores.py --force      # recompute everything
```
`suv`, `auto_insurance` and `telecom` are included. `vehicle_insurance` needs CatBoost and about a few minutes, so it is created on your machine by `run.bat` (or by the command above). Until then its page says the scores are not generated yet.

The cost and profit values are entered by the user and are not in the data. The SUV test set has only 80 customers, so its page shows a noisy-curve warning (shown for any test set below 200).

## Chatbot configuration

Environment variables (set them in `.env`):

| Variable | Meaning | Default |
|---|---|---|
| `GAPGPT_API_KEY` | API key (or `GAPGPT_API_KEYS=key1,key2` for several) | none |
| `GAPGPT_MODEL` | Model name | `gpt-4o-mini` |
| `AI_BASE_URL` | API address | `https://api.gapgpt.ir/v1` |
| `FLASK_SECRET_KEY` | Secret for the session cookie | random on each start |

Never share or commit your `.env` file.

## If you retrain the models

Replace `customer_intelligence/outputs/<name>/` with the new output of `train.py`. If the columns or the data changed, run:

```
python build_form_specs.py <folder that contains customer_intelligence/data and datasets.py>
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named 'flask'` | The virtual environment is not active. Run `venv\Scripts\activate` first, or use `run.bat`. |
| `'venv\Scripts\activate' is not recognized` | You are in the wrong folder or `venv` does not exist. Open the terminal in the folder that contains `app.py`, then create it. |
| `Could not find a version that satisfies the requirement pandas>=3.0` | Your Python is too old (3.10). Use 3.12. |
| `Microsoft Visual Studio ... not found` while installing catboost | Your Python is too new (3.15). Use 3.12. |
| "Unable to connect" in the browser | Use the exact port printed in the terminal, and keep the terminal open. |
| Profit calculator says scores are not generated | Run `python make_test_scores.py` (needs `catboost` for Vehicle Insurance), or use `run.bat`. |
| Chatbot says it is not set up | Check `.env` (name, no spaces or quotes, next to `app.py`) and restart. |
