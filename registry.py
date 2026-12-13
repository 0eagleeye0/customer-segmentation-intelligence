"""The six models shown on the first page, plus helpers that read their saved results."""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
CI = BASE / "customer_intelligence"

MODELS = [
    dict(key="automobile", n=1, title="Automobile Segments", tag="Challenge 17 · main model",
         task="4 segments · A B C D",
         blurb="Which of the four customer segments a new automotive customer belongs to."),
    dict(key="suv", n=2, title="SUV Purchase", tag="Automotive",
         task="Buys SUV · Yes / No",
         blurb="Is this customer likely to buy an SUV, based on age, salary and gender?"),
    dict(key="auto_insurance", n=3, title="Auto Insurance Offer", tag="Insurance",
         task="Responds · Yes / No",
         blurb="Will this insurance customer respond to a renewal offer?"),
    dict(key="vehicle_insurance", n=4, title="Vehicle Insurance Interest", tag="Insurance",
         task="Interested · Yes / No",
         blurb="Is this driver likely to be interested in a vehicle insurance policy?"),
    dict(key="wholesale", n=5, title="Wholesale Channel", tag="B2B",
         task="Horeca vs Retail",
         blurb="Is this wholesale client a hotel/restaurant/café business or a retailer, judging by yearly spending?"),
    dict(key="telecom", n=6, title="Telecom Churn", tag="Telecom",
         task="Loyal vs Churn",
         blurb="Will this telecom customer stay or leave?"),
]
BY_KEY = {m["key"]: m for m in MODELS}


def load_metrics(key):
    return json.loads((CI / "outputs" / key / "metrics.json").read_text(encoding="utf-8"))


def pct(v):
    return None if v is None else f"{v * 100 + 1e-9:.1f}%"


def metric_tiles(key):
    """Small facts shown on the performance tab and on the first-page cards."""
    m = load_metrics(key)
    tiles = [("Best model", m["best_model"]), ("Accuracy", pct(m["accuracy"])),
             ("F1 (macro)", pct(m["f1_macro"]))]
    if m.get("roc_auc") is not None:
        tiles.append(("ROC-AUC", f"{m['roc_auc']:.2f}"))
    tiles.append(("Majority-class guess", pct(m["baseline"])))
    tiles.append(("Test customers", f"{m['test_n']:,}"))
    return m, tiles


def load_findings():
    """findings.txt -> {dataset: [sentence, ...]}"""
    out, cur = {}, None
    p = BASE / "data" / "findings.txt"
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        h = re.match(r"^==\s*(\S+)", line)
        if h:
            cur = h.group(1)
            out[cur] = []
        elif cur and line.strip().startswith("- "):
            out[cur].append(line.strip()[2:])
    return out


def gallery(key):
    """Real charts made by model_charts.py for this model."""
    folder = BASE / "static" / "model_charts" / key
    items = []
    for f in sorted(folder.glob("*.png")):
        cap = re.sub(r"^\d+_", "", f.stem).replace("_", " ").capitalize()
        items.append({"file": f"model_charts/{key}/{f.name}", "caption": cap})
    return items


# Longer descriptions used on the About page
ABOUT = {
    "automobile": dict(
        what="Places a new automotive customer into one of four existing customer segments (A, B, C, D).",
        data="A labelled customer file from an automotive company that is entering new markets. Its customers were already sorted into four segments.",
        note="The letters A to D have no meaning by themselves. The meaning comes from the segment profile table: for example, segment D is mostly young, unmarried and low-spending. Segments A and B overlap the most, so the probabilities matter more than the single label."),
    "suv": dict(
        what="Estimates whether a customer is likely to buy an SUV.",
        data="A small customer file with age, salary and gender, and whether each person bought an SUV.",
        note="Because the file is small, treat this model as a clear demonstration of the method rather than a production tool."),
    "auto_insurance": dict(
        what="Estimates whether an auto-insurance customer will respond to an offer.",
        data="Customer records from an auto-insurance business: policy details, income, vehicle and customer value, with a yes/no response.",
        note="Responders are the minority, so the model uses a tuned decision threshold. A customer can be flagged even when the probability is below 50%."),
    "vehicle_insurance": dict(
        what="Estimates whether a driver is interested in a vehicle-insurance policy.",
        data="A large file of drivers (hundreds of thousands) with age, vehicle details, premium and policy history, with a yes/no interest label.",
        note="Interested customers are rare, so a tuned decision threshold is used and the probability bar shows where that threshold sits."),
    "wholesale": dict(
        what="Tells whether a wholesale client is a Horeca business (hotel, restaurant, café) or a retailer.",
        data="Yearly spending of wholesale clients on product categories such as fresh, milk, grocery, frozen, detergents and delicatessen.",
        note="The file is small, but the two groups spend very differently, which makes this the easiest model to interpret."),
    "telecom": dict(
        what="Estimates whether a telecom customer will stay loyal or leave (churn).",
        data="Telecom customers with their contract, services, billing method, tenure and monthly charges.",
        note="Tenure and contract type are the strongest signals: new customers on month-to-month contracts leave the most."),
}


# ---------------------------------------------------------------- Profit calculator wording
PROFIT_MODELS = ["suv", "auto_insurance", "vehicle_insurance", "telecom"]
PROFIT = {
    "suv": dict(positive="Buys SUV", target="customers who would buy an SUV",
                cost="Cost of contacting one customer", cost_hint="e.g. a call, brochure or test-drive invitation",
                gain="Profit from one SUV sale", rate="Chance a contacted buyer really buys (%)",
                found="Buyers reached"),
    "auto_insurance": dict(positive="Responds", target="customers who would respond to the offer",
                           cost="Cost of contacting one customer", cost_hint="e.g. a mailing, call or agent visit",
                           gain="Profit from one customer who accepts the offer", rate="Chance a responder accepts after contact (%)",
                           found="Responders reached"),
    "vehicle_insurance": dict(positive="Interested", target="customers who are interested in a policy",
                              cost="Cost of contacting one customer", cost_hint="e.g. a sales call or quote email",
                              gain="Profit from one policy sold", rate="Chance an interested customer buys after contact (%)",
                              found="Interested customers reached"),
    "telecom": dict(positive="Churn", target="customers who would leave",
                    cost="Cost of one retention offer", cost_hint="e.g. a discount, a call or a gift",
                    gain="Profit from keeping one customer who would have left", rate="Chance the offer keeps a customer who would leave (%)",
                    found="Would-be leavers reached"),
}

# ---------------------------------------------------------------- Recommended strategies
# Starting points written from the segment profiles and findings of this project (not model output).
STRATEGIES = {
    "automobile": {
        "A": dict(title="Value-for-money core",
                  summary="Mid-age, mostly graduated and low-spending: they compare prices and reward clear value.",
                  actions=["Lead with transparent pricing and well-equipped mid-range models.",
                           "Offer trade-in and loyalty deals instead of deep one-off discounts.",
                           "Test small campaigns first and scale the ones that get a response."],
                  evidence="Segment A: median age 41, 63% graduated, 69% low spending score, mixed professions."),
        "B": dict(title="Family-minded, upgrade path",
                  summary="Married, graduated and mostly low-to-average spending. Close to both A and C, so nurture them.",
                  actions=["Promote family, comfort and safety features.",
                           "Show an upgrade path: a sensible base model with optional packages.",
                           "Use service reminders and test drives to move them toward higher-value choices."],
                  evidence="Segment B: median age 46, 74% married, 72% graduated, 48% low spending score."),
        "C": dict(title="Established households, premium family",
                  summary="The oldest and most settled group, with larger families and average spending.",
                  actions=["Offer spacious, comfortable models and extended warranty or service plans.",
                           "Use trade-up financing for existing owners.",
                           "Contact them through trusted channels: dealer visits, referrals and personal follow-up."],
                  evidence="Segment C: median age 49, 80% married, 82% graduated, average spending is the most common (46%), family size 3."),
        "D": dict(title="Young and budget-conscious",
                  summary="The youngest group: mostly unmarried, low spending, often in healthcare jobs.",
                  actions=["Show affordable compact or entry models with a low monthly cost.",
                           "Offer low-deposit financing, leasing or flexible plans.",
                           "Reach them digitally: social media, online configurators and quick online booking."],
                  evidence="Segment D: median age 29, 73% unmarried, 87% low spending score, 44% healthcare."),
    },
    "suv": {
        "Buys SUV": dict(title="Priority SUV prospect",
                         summary="This customer looks like the people who bought an SUV.",
                         actions=["Invite them for a test drive soon.",
                                  "Highlight space, safety and financing options.",
                                  "Follow up within a week while interest is high."],
                         evidence="In the data, buyers have a median age of 47 and salary of 90,000; non-buyers 34 and 61,000."),
        "No purchase": dict(title="Low priority for SUV offers",
                            summary="This customer looks like those who did not buy an SUV.",
                            actions=["Keep them in low-cost, general communication.",
                                     "Promote other body types or entry models if that fits their budget.",
                                     "Review again when their age or income profile changes."],
                            evidence="In the data, buying is rare under age 28 (3%) and for salaries of 52k-70k (6%)."),
    },
    "auto_insurance": {
        "Responds": dict(title="Include in the offer campaign",
                         summary="This customer resembles those who responded to a renewal offer.",
                         actions=["Send the offer through a personal channel, such as a call or agent contact.",
                                  "Use the offer type that performs best (see the evidence below).",
                                  "Follow up once if there is no answer."],
                         evidence="In the data, Offer2 had the highest response (23%) and Offer4 none; suburban customers responded more (17%) than urban (9%)."),
        "No response": dict(title="Keep outreach cheap",
                            summary="This customer resembles those who ignored the offer.",
                            actions=["Use only low-cost mass channels such as email or SMS.",
                                     "Do not spend agent time on them for this campaign.",
                                     "Re-test with a different offer type before increasing effort."],
                            evidence="Only about 14% of all customers in the data responded, so targeting saves most of the budget."),
    },
    "vehicle_insurance": {
        "Interested": dict(title="Priority for a policy quote",
                           summary="This driver resembles those who were interested in a vehicle-insurance policy.",
                           actions=["Offer a personalised quote by call or online.",
                                    "Lead with cover that fits their vehicle age and damage history.",
                                    "Make switching or buying easy: short forms and a clear price."],
                           evidence="In the data, customers who were not previously insured (23%) and have past vehicle damage (24%) are far more interested than the rest."),
        "Not interested": dict(title="Do not spend outreach budget now",
                               summary="This driver resembles those who were not interested.",
                               actions=["Keep them in passive channels such as newsletters.",
                                        "Re-check when their vehicle, damage history or insurance status changes.",
                                        "Focus calls and quotes on higher-scoring customers."],
                               evidence="In the data, customers who were already insured showed almost no interest (0%)."),
    },
    "wholesale": {
        "Horeca": dict(title="Hospitality supplier approach",
                       summary="Spending looks like a hotel, restaurant or café: more fresh and frozen food, less household goods.",
                       actions=["Build the offer around fresh and frozen products.",
                                "Promise frequent, reliable deliveries and bulk packs.",
                                "Assign an account manager for repeat ordering."],
                       evidence="Median spending: Fresh 9,582 (Retail 5,994) and Frozen 2,058 (Retail 1,081)."),
        "Retail": dict(title="Retail partner approach",
                       summary="Spending looks like a shop: far more grocery, milk and household goods.",
                       actions=["Offer grocery, dairy and household ranges in shelf-ready packs.",
                                "Use volume promotions and seasonal bundles.",
                                "Support them with pricing guidance and regular stock reviews."],
                       evidence="Median spending: Grocery 12,390 (Horeca 2,684), Milk 7,812 (2,157), Detergents and paper 5,615 (386)."),
    },
    "telecom": {
        "Churn": dict(title="Retention priority",
                      summary="This customer looks like those who left.",
                      actions=["Contact them personally before the contract or trial period ends.",
                               "Offer a discount for moving from a monthly to a longer contract.",
                               "Add support or security services that make the plan stickier."],
                      evidence="In the data, churn is highest in the first months (55% for tenure 0-4); 89% of churners had month-to-month contracts and 78% had no online security."),
        "Loyal": dict(title="Protect and grow",
                      summary="This customer looks like those who stayed.",
                      actions=["Reward loyalty with small perks rather than discounts.",
                               "Cross-sell add-on services that fit their usage.",
                               "Keep service quality high and avoid unnecessary retention spending."],
                      evidence="Loyal customers are mostly on longer contracts and have a much longer tenure than churners."),
    },
}
