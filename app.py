"""Customer Segmentation Intelligence - Flask website.
Run:  python app.py      then open http://127.0.0.1:5000
"""
import os
import secrets
import warnings
from pathlib import Path

from flask import Flask, abort, jsonify, redirect, render_template, request, session, url_for

warnings.filterwarnings("ignore")


def load_dotenv(path=".env"):
    """Tiny .env reader (KEY=value per line) so no extra package is needed."""
    p = Path(__file__).resolve().parent / path
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv()

import charts  # noqa: E402
import dna  # noqa: E402
import profit  # noqa: E402
import predictor  # noqa: E402
from chatbot import AllKeysFailedError, Chat, ChatNotConfigured  # noqa: E402
from registry import ABOUT, BY_KEY, MODELS, STRATEGIES, gallery, load_findings, load_metrics, metric_tiles  # noqa: E402

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(16)
chat = Chat()
app.jinja_env.filters["lab"] = predictor.shown


@app.context_processor
def inject():
    return {"models": MODELS}


@app.route("/")
def index():
    cards = []
    for m in MODELS:
        met, _ = metric_tiles(m["key"])
        cards.append({**m, "best": met["best_model"], "rows": f"{met['rows']:,}",
                      "inputs": len(predictor.SPECS[m["key"]]["fields"])})
    return render_template("index.html", cards=cards)


@app.route("/about")
def about():
    items = []
    for m in MODELS:
        met = load_metrics(m["key"])
        spec = predictor.SPECS[m["key"]]
        items.append({**m, **ABOUT[m["key"]], "best": met["best_model"], "rows": f"{met['rows']:,}",
                      "classes": met.get("classes") or [],
                      "inputs": [f["label"] for f in sorted(spec["fields"], key=lambda f: -f["importance"])]})
    return render_template("about.html", items=items)


@app.route("/model/<name>")
def model_page(name):
    if name not in BY_KEY:
        abort(404)
    met, tiles = metric_tiles(name)
    return render_template("model.html", m=BY_KEY[name], spec=predictor.SPECS[name], tiles=tiles,
                           findings=load_findings().get(name, []), gallery=gallery(name),
                           profit=profit.payload(name))


@app.get("/api/profit/<name>")
def api_profit(name):
    p = profit.payload(name)
    if p is None:
        abort(404)
    return jsonify(p)


def reading_text(res):
    P, cls, best = res["probs"], res["classes"], res["best"]
    top = sorted(zip(cls, P), key=lambda t: -t[1])
    if res["threshold"] is not None:
        return (f"Flagged as “{cls[best]}”." if best == 1 else f"Not flagged: “{cls[0]}”.") + \
               f" The score for “{cls[1]}” is {P[1] * 100:.1f}% and this model's decision threshold is {res['threshold'] * 100:.0f}%."
    return f"“{top[0][0]}” is the most likely segment ({top[0][1] * 100:.1f}%)" + \
           (f", then “{top[1][0]}” ({top[1][1] * 100:.1f}%)." if len(top) > 1 else ".")


@app.route("/dna")
def dna_home():
    """Customer DNA tab = the visitor's saved prediction history (kept in the browser, see static/js/history.js)."""
    hist_models = [{"key": m["key"], "n": m["n"], "title": m["title"], "url": url_for("model_page", name=m["key"])} for m in MODELS]
    return render_template("history.html", hist_models=hist_models)


def strategy_for(name, res):
    """Recommended strategy for the predicted segment, plus a note when the customer is borderline."""
    cls, P, best, thr = res["classes"], res["probs"], res["best"], res["threshold"]
    s = dict(STRATEGIES[name][res["predicted"]])
    note = None
    order = sorted(range(len(cls)), key=lambda i: -P[i])
    if thr is not None:
        if abs(P[1] - thr) < 0.05:
            note = (f"Borderline customer: the score ({P[1] * 100:.0f}%) is very close to the decision threshold "
                    f"({thr * 100:.0f}%). Start with a low-cost step and watch the response.")
    elif len(cls) > 2 and P[order[0]] - P[order[1]] < 0.10:
        a, b = cls[order[0]], cls[order[1]]
        alt = STRATEGIES[name][b]["title"]
        note = (f"Borderline customer: “{a}” ({P[order[0]] * 100:.0f}%) and “{b}” ({P[order[1]] * 100:.0f}%) are close. "
                f"Start with this strategy and also test the “{alt}” approach on part of this group.")
    elif len(cls) == 2 and abs(P[1] - 0.5) < 0.10:
        note = "Borderline customer: both outcomes are close to equally likely, so treat the result as a weak signal."
    drivers = [f"{f['feature']} = {f['value']}" for f in res["factors"] if f["effect"] > 0][:3]
    s.update(note=note, drivers=drivers)
    return s


@app.post("/api/predict/<name>")
def api_predict(name):
    if name not in BY_KEY:
        abort(404)
    payload = request.get_json(silent=True) or {}
    row, warns, errs = predictor.parse_inputs(name, payload.get("values") or {})
    if errs:
        return jsonify(ok=False, errors=errs), 400
    try:
        res = predictor.predict(name, row)
    except predictor.ModelUnavailable as e:
        return jsonify(ok=False, message=str(e)), 503
    table = predictor.profile_table(name, row, res)
    cmp_items = predictor.numeric_compare(name, row, res)
    P, cls, best = res["probs"], res["classes"], res["best"]
    reading = reading_text(res)
    strat = strategy_for(name, res)
    d = dna.build(name, row, res)
    inputs = [{"label": f["label"], "value": predictor.shown(row[f["name"]])}
              for f in sorted(predictor.SPECS[name]["fields"], key=lambda f: -f["importance"])]
    u = d["uniqueness"]
    return jsonify(ok=True, inputs=inputs,
                   dna={"code": d["code"], "label": u["label"], "flagged": u["flagged"], "of": u["of"], "distinctive": u["distinctive"]}, predicted=res["predicted"], best=best, reading=reading, warnings=warns, strategy=strat,
                   classes=cls, probs=P, factors=res["factors"], table=table,
                   charts={"probs": charts.probabilities(res), "factors": charts.factors(res),
                           "compare": charts.compare(cmp_items, cls)},
                   context={"model": BY_KEY[name]["title"], "predicted": res["predicted"],
                            "probs": [{"label": c, "p": p} for c, p in zip(cls, P)],
                            "drivers": [f"{f['feature']}={f['value']} ({f['effect'] * 100:+.1f} pts)" for f in res["factors"][:5]],
                            "strategy": strat["title"]})


def visitor_id():
    if "vid" not in session:
        session["vid"] = secrets.token_hex(8)
    return session["vid"]


@app.post("/api/chat")
def api_chat():
    d = request.get_json(silent=True) or {}
    try:
        return jsonify(ok=True, answer=chat.ask(visitor_id(), d.get("message"), d.get("context")))
    except ChatNotConfigured:
        return jsonify(ok=False, answer="The chatbot is not set up yet: put your key in GAPGPT_API_KEY (in the .env file), make sure the openai package is installed, then restart the server."), 503
    except AllKeysFailedError:
        return jsonify(ok=False, answer="Could not reach the chat service. Check the API key, your account and the model name, then try again."), 502


@app.post("/api/chat/reset")
def api_chat_reset():
    chat.reset(visitor_id())
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5000, threaded=True)
