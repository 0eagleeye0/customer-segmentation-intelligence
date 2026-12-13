"""
Project chatbot (Amitis' ChatBotAI.py, turned into a module the website can import).

What changed compared with the original file:
  * No API key inside the code. Set GAPGPT_API_KEY (or GAPGPT_API_KEYS="k1,k2") in the environment or .env
  * Nothing runs at import time (no getpass / input loop), so Flask can import it.
  * One conversation history per visitor instead of one global history.
  * The "reported results" in the knowledge text are read from the real metrics.json files,
    so the bot can never disagree with the website.
  * Optional CURRENT PAGE CONTEXT: the prediction the visitor is looking at, so the bot can explain it.
"""
import json
import os
import threading
from collections import OrderedDict

from registry import CI, MODELS, load_metrics

BASE_URL = os.getenv("AI_BASE_URL", "https://api.gapgpt.ir/v1")
MODEL_NAME = os.getenv("GAPGPT_MODEL", "gpt-4o-mini")
MAX_HISTORY_MESSAGES = 12
MAX_OUTPUT_TOKENS = 450
MAX_INPUT_CHARS = 1500


def load_api_keys():
    keys = [k.strip() for k in os.getenv("GAPGPT_API_KEYS", "").split(",") if k.strip()]
    single = os.getenv("GAPGPT_API_KEY", "").strip()
    if single and single not in keys:
        keys.append(single)
    return keys


# ---------------------------------------------------------------- knowledge
def _results_block():
    lines = []
    for m in MODELS:
        r = load_metrics(m["key"])
        s = (f"- {m['title']} ({m['key']}): {r['rows']:,} customers; best model {r['best_model']}; "
             f"accuracy {r['accuracy'] * 100 + 1e-9:.1f}% and macro-F1 {r['f1_macro'] * 100:.1f}% on {r['test_n']:,} unseen test customers; "
             f"always guessing the biggest class would give {r['baseline'] * 100:.1f}% accuracy")
        if r.get("roc_auc") is not None:
            s += f"; ROC-AUC {r['roc_auc']:.2f}"
        if r.get("threshold") is not None:
            s += (f"; the class is rare, so the decision threshold was tuned for F1 ({r['threshold']:.2f}) "
                  f"- that is why accuracy can be below the always-guess-the-biggest-class number")
        lines.append(s + ".")
    mall = json.loads((CI / "outputs" / "mall" / "metrics.json").read_text()) if (CI / "outputs" / "mall" / "metrics.json").exists() else None
    if mall:
        lines.append(f"- Mall customers (clustering, no labels): {mall['rows']} customers, {mall['method']} with "
                     f"{mall['k']} clusters, silhouette {mall['silhouette']:.2f}.")
    return "\n".join(lines)


def build_knowledge():
    return f"""
PROJECT: Challenge 17 - Customer Segmentation Intelligence

DOMAIN: Machine Learning, Customer Analytics, Classification, Clustering and Feature Engineering.

GOAL: Analyze customer characteristics and assign customers to meaningful segments using trained
classification models. Discover groups through clustering when labels are unavailable.

THE WEBSITE: The first page shows six models. Opening a model shows a form (box 1) where a customer's
details are entered; after pressing the button, box 2 shows the predicted segment, the probability of each
segment, the traits that pushed the result, how the customer compares with each segment, and a suggested
business strategy for the predicted segment (a starting point written from the segment profiles, not a model
output). A second tab shows the model's test performance and charts. The four two-class models (SUV, Auto
Insurance, Vehicle Insurance, Telecom) also have a Profit calculator: the user types the cost of contacting one
customer and the profit of one success, and a slider shows the expected profit when only the top-scoring share of
customers is contacted, estimated on unseen test customers. Those cost and profit values come from the user, not
from the data, and the result is an estimate, not a guarantee.

CUSTOMER DNA TAB: a page next to Home and About that shows the visitor's saved prediction history. Every prediction
made on any of the six model pages is saved automatically in the visitor's own browser (local storage; nothing is
stored on the server). The page shows an overview (customers saved, models used, last prediction), one card per model
(number of customers and a count of each predicted segment), and one card per customer (model, time, predicted
segment, probability of every segment, suggested strategy, the details entered, main reasons). Each customer also gets a
DNA code and a profile label (Typical, Somewhat distinctive or Highly distinctive): a trait is distinctive when fewer
than 10% of customers share it or it lies in the lowest or highest 10% of values. The percentages describe the
customers in the project's data, not the whole market. The page offers Run again, Delete, filter by model, Export CSV
and Clear history.

THE SIX MODELS (Automobile is the main dataset of the challenge: four labelled segments A, B, C, D, and a
file of 2627 new customers without labels):
{_results_block()}

CANDIDATE CLASSIFIERS COMPARED FOR EVERY DATASET: Logistic Regression, KNN, SVM, Neural Network, Random Forest,
Extra Trees, HistGradientBoosting, LightGBM, XGBoost, CatBoost. The winner is chosen by cross-validation
(accuracy, or ROC-AUC for the two imbalanced insurance datasets). Clustering methods: KMeans, Gaussian Mixture.
EVALUATION: 80% training / 20% testing, plus cross-validation. Where repeated customers exist they are kept on
one side of the split.

AUTOMOBILE NOTES:
- Important features: Profession, Age, Spending Score.
- Segment D: young, mostly unmarried, low spending. Segment C: older, married, graduated, average spending.
- Segments A and B are similar to each other and the hardest to separate; the data may simply not contain
  enough information for high accuracy.
- Columns: ID, Gender, Ever_Married, Age, Graduated, Profession, Work_Experience, Spending_Score,
  Family_Size, Var_1, Segmentation.
SUV and Wholesale datasets are small (400 and 440 customers), so their metrics are uncertain.
SUV columns: User ID, Gender, Age, EstimatedSalary, Purchased (a Yes/No target, not an A/B/C/D label).

SCOPE:
The assistant explains documented project information and the result shown on the page.
It must not claim to train models, run new predictions itself, or inspect files that are not
connected to the application. Predictions come only from the form on the website.
If information is unavailable, say: "This is not specified in the current project information; we would need to check the relevant file or output to answer precisely." (in the user's language)
"""


def build_system_prompt():
    return f"""
You are the official assistant of: Challenge 17 - Customer Segmentation Intelligence.

YOUR TASK:
Explain this project, its documented ML results and the prediction the visitor is looking at.

RULES:
1. Use only the supplied project knowledge, the CURRENT PAGE CONTEXT (if any) and user messages.
2. Never invent dataset information.
3. Never invent model metrics.
4. Never fabricate predictions or probabilities. You may explain the prediction given in CURRENT PAGE CONTEXT.
5. Explain classification and clustering when relevant.
6. Answer in the user's language.
7. Answer in clear, beginner-friendly English unless the user writes in another language.
8. Distinguish documented facts from suggestions.
9. If information is missing, say so.
10. Do not claim access to external project files.

PROJECT KNOWLEDGE:
{build_knowledge()}
"""


# ---------------------------------------------------------------- API pool
class ChatNotConfigured(Exception):
    pass


class AllKeysFailedError(Exception):
    pass


class KeyPool:
    def __init__(self, keys, base_url=BASE_URL, model=MODEL_NAME):
        self.keys, self.base_url, self.model, self.i = list(keys), base_url, model, 0

    def complete(self, messages):
        if not self.keys:
            raise ChatNotConfigured("no api key")
        try:
            from openai import OpenAI, APIStatusError, APIConnectionError, APITimeoutError
        except ImportError as e:
            raise ChatNotConfigured("openai package missing") from e
        errors = []
        for off in range(len(self.keys)):
            idx = (self.i + off) % len(self.keys)
            client = OpenAI(api_key=self.keys[idx], base_url=self.base_url, max_retries=0, timeout=45.0)
            try:
                r = client.chat.completions.create(model=self.model, messages=messages, max_tokens=MAX_OUTPUT_TOKENS)
                self.i = (idx + 1) % len(self.keys)
                return r.choices[0].message.content or "The model returned no text."
            except APIStatusError as e:
                errors.append(f"key {idx + 1}: HTTP {e.status_code}")
                if e.status_code in (401, 403, 429) or e.status_code >= 500:
                    continue
                raise AllKeysFailedError("; ".join(errors)) from e   # 400/404: wrong model name etc.
            except (APIConnectionError, APITimeoutError) as e:
                errors.append(f"key {idx + 1}: {type(e).__name__}")
        raise AllKeysFailedError("; ".join(errors))


# ---------------------------------------------------------------- per-visitor chat
class Chat:
    def __init__(self, pool=None):
        self.pool = pool or KeyPool(load_api_keys())
        self.system = build_system_prompt()
        self.hist = OrderedDict()          # visitor id -> list of messages (newest visitors last)
        self.lock = threading.Lock()

    @staticmethod
    def context_text(ctx):
        if not isinstance(ctx, dict) or not ctx.get("predicted"):
            return None
        probs = ", ".join(f"{p.get('label')}: {float(p.get('p', 0)) * 100:.1f}%" for p in (ctx.get("probs") or [])[:6])
        drivers = "; ".join(str(d)[:80] for d in (ctx.get("drivers") or [])[:5])
        return (f"CURRENT PAGE CONTEXT (real output of the website, shown to the visitor now):\n"
                f"model: {str(ctx.get('model'))[:60]}; predicted segment: {str(ctx.get('predicted'))[:40]}; "
                f"probabilities: {probs}; strongest traits: {drivers}"
                + (f"; suggested strategy shown on the page: {str(ctx.get('strategy'))[:80]}" if ctx.get("strategy") else ""))

    def ask(self, visitor, text, ctx=None):
        text = str(text or "").strip()[:MAX_INPUT_CHARS]
        if not text:
            return "Please type your question."
        with self.lock:
            history = list(self.hist.get(visitor, []))[-MAX_HISTORY_MESSAGES:]
        messages = [{"role": "system", "content": self.system}]
        c = self.context_text(ctx)
        if c:
            messages.append({"role": "system", "content": c})
        messages += history + [{"role": "user", "content": text}]
        answer = self.pool.complete(messages)
        with self.lock:
            h = self.hist.setdefault(visitor, [])
            h += [{"role": "user", "content": text}, {"role": "assistant", "content": answer}]
            del h[:-MAX_HISTORY_MESSAGES * 2]
            self.hist.move_to_end(visitor)
            while len(self.hist) > 500:
                self.hist.popitem(last=False)
        return answer

    def reset(self, visitor):
        with self.lock:
            self.hist.pop(visitor, None)
