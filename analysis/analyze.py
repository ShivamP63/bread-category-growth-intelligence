"""Answer three business questions, each with a measure of uncertainty.

1. Did store brands gain share, and was it a real shift or a change in mix?
2. Which promotions lift unit sales for each brand type?
3. Do shoppers move between national and store brands during the year?
"""
import json
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports"
DRAWS = 2000
SEED = 2017
NATIONAL, PRIVATE, GREY = "#1F4E79", "#D9822B", "#8A8F98"


def interval(draws) -> list[float]:
    """95% bootstrap interval."""
    return [float(x) for x in np.percentile(draws, [2.5, 97.5])]


def share_change(con, rng) -> dict:
    """Store-brand dollar share, Q1 to Q4, resampling whole households."""
    d = con.sql("""
        select household_id, period, segment,
               sum(sales) as total, sum(sales) filter (brand_type = 'Private') as private
        from fct_bread_sales join dim_product using (product_id) join dim_week using (week)
        where is_full_week and period in ('Q1', 'Q4') group by all
    """).df().fillna(0)
    segments = sorted(d.segment.unique())
    homes = {h: i for i, h in enumerate(sorted(d.household_id.unique()))}
    # Array axes: household, period, segment, (total, private).
    cube = np.zeros((len(homes), 2, len(segments), 2))
    cube[d.household_id.map(homes), (d.period == "Q4").astype(int),
         d.segment.map({s: i for i, s in enumerate(segments)})] = d[["total", "private"]]

    def measure(weights):
        t = np.tensordot(weights, cube, axes=(0, 0))
        mix = t[:, :, 0] / t[:, :, 0].sum(axis=1, keepdims=True)
        share = t[:, :, 1] / t[:, :, 0]
        total = (mix * share).sum(axis=1)
        within = ((share[1] - share[0]) * mix.mean(axis=0)).sum()
        mixed = ((mix[1] - mix[0]) * share.mean(axis=0)).sum()
        return np.r_[total, total[1] - total[0], within, mixed, share[1] - share[0]]

    n = len(homes)
    point = measure(np.ones(n))
    draws = np.array([measure(rng.multinomial(n, np.full(n, 1 / n))) for _ in range(DRAWS)])
    names = ["q1_share", "q4_share", "change", "within_segment", "segment_mix", *segments]
    return {k: {"value": float(point[i]), "ci95": interval(draws[:, i])} for i, k in enumerate(names)}


def promo_lift(con, rng, strata: str) -> list[dict]:
    """Unit-sales rate in promoted weeks divided by the rate in unpromoted weeks.

    Each product is compared only with itself, in the same store (and quarter),
    then the comparisons are pooled with Mantel-Haenszel weights. Whole products
    are resampled, because weeks of the same product are not independent.
    """
    rows = []
    for promo in ["Flyer only", "Display only", "Flyer and display"]:
        d = con.sql(f"""
            with s as (
                select brand_type, product_id, {strata},
                    sum(units) filter (promo_type = '{promo}') as a,
                    count(*) filter (promo_type = '{promo}') as t1,
                    sum(units) filter (promo_type = 'No promotion') as b,
                    count(*) filter (promo_type = 'No promotion') as t0
                from fct_promo_panel group by all
            )
            select brand_type, product_id,
                sum(a * t0 / (t0 + t1)) as num, sum(b * t1 / (t0 + t1)) as den,
                sum(t1) as weeks, sum(a) as units
            from s where t1 > 0 and t0 > 0 group by all order by all
        """).df()
        for brand, g in d.groupby("brand_type"):
            num, den = g.num.to_numpy(), g.den.to_numpy()
            picks = rng.integers(0, len(g), (DRAWS, len(g)))
            draws = num[picks].sum(axis=1) / den[picks].sum(axis=1)
            rows.append({
                "brand_type": brand, "promo_type": promo,
                "lift_ratio": float(num.sum() / den.sum()), "ci95": interval(draws),
                "products": len(g), "promoted_weeks": int(g.weeks.sum()), "units": int(g.units.sum()),
            })
    return rows


def switching(con, rng) -> dict:
    """Compare each household's store-brand share in weeks 2-26 and 27-52."""
    d = con.sql("""
        select household_id,
            sum(sales) filter (week <= 26) as t1, sum(sales) filter (week > 26) as t2,
            coalesce(sum(sales) filter (week <= 26 and brand_type = 'Private'), 0) as p1,
            coalesce(sum(sales) filter (week > 26 and brand_type = 'Private'), 0) as p2,
            count(distinct basket_id) filter (week <= 26) as b1,
            count(distinct basket_id) filter (week > 26) as b2
        from fct_bread_sales join dim_product using (product_id) join dim_week using (week)
        where is_full_week group by all having b1 >= 3 and b2 >= 3
        order by household_id  -- A fixed order keeps the resampling identical on every machine.
    """).df()
    order = ["Mostly national", "Mixed", "Mostly store brand"]
    label = lambda s: pd.cut(s, [-1, 0.3, 0.7, 2], labels=order, right=False)
    d["first"], d["second"] = label(d.p1 / d.t1), label(d.p2 / d.t2)
    counts = pd.crosstab(d["first"], d["second"]).reindex(index=order, columns=order)
    to_private = int(counts.loc["Mostly national", "Mostly store brand"])
    to_national = int(counts.loc["Mostly store brand", "Mostly national"])
    delta = (d.p2 / d.t2 - d.p1 / d.t1).to_numpy()
    draws = delta[rng.integers(0, len(d), (DRAWS, len(d)))].mean(axis=1)
    return {
        "households": len(d),
        "counts": counts.to_dict("index"),
        "stayed_rate": {k: float(counts.loc[k, k] / counts.loc[k].sum()) for k in order},
        "national_to_store_brand": to_private, "store_brand_to_national": to_national,
        "mean_change": {"value": float(delta.mean()), "ci95": interval(draws)},
    }


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=12)
    ax.spines[["top", "right"]].set_visible(False)


def charts(con, results) -> None:
    w = con.sql("""
        select week, sum(sales) filter (brand_type = 'Private') / sum(sales) as share
        from fct_bread_sales join dim_product using (product_id) join dim_week using (week)
        where is_full_week group by all order by week
    """).df()
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(w.week, w.share * 100, color=GREY, lw=1, alpha=0.7, label="Weekly")
    ax.plot(w.week, w.share.rolling(5, center=True).mean() * 100, color=PRIVATE, lw=2.5, label="5-week average")
    ax.set(xlabel="Week of 2017", ylabel="Store-brand dollar share (%)", ylim=(20, 50))
    ax.legend(frameon=False, loc="lower right")
    style(ax, "Store-brand share rose until mid-year, then eased")
    fig.tight_layout(); fig.savefig(OUT / "share_trend.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 3.8))
    for i, promo in enumerate(["Flyer only", "Display only", "Flyer and display"]):
        for brand, color, shift in (("National", NATIONAL, 0.14), ("Private", PRIVATE, -0.14)):
            r = next(x for x in results["promo_lift"] if x["promo_type"] == promo and x["brand_type"] == brand)
            lo, hi = r["ci95"]
            ax.plot([lo, hi], [i + shift] * 2, color=color, lw=2.5, solid_capstyle="round")
            ax.plot(r["lift_ratio"], i + shift, "o", color=color, ms=8,
                    label={"National": "National brands", "Private": "Store brands"}[brand] if i == 0 else None)
            ax.text(hi + 0.04, i + shift, f"{r['lift_ratio']:.2f}x", va="center", color=color, fontsize=9)
    ax.axvline(1, color=GREY, lw=1, ls="--")
    ax.set_yticks(range(3), ["Flyer only", "Display only", "Flyer and display"])
    ax.set_xlim(0.9, 5)
    ax.set_xlabel("Unit sales compared with the same product, store and quarter without promotion")
    ax.legend(frameon=False, loc="lower right")
    style(ax, "Promotion lift by type, with 95% intervals")
    fig.tight_layout(); fig.savefig(OUT / "promo_lift.png", dpi=150); plt.close(fig)


def main() -> None:
    con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)
    results = {
        "share_change": share_change(con, np.random.default_rng(SEED)),
        "promo_lift": promo_lift(con, np.random.default_rng(SEED), "store_id, period"),
        "promo_lift_without_quarter": promo_lift(con, np.random.default_rng(SEED), "store_id"),
        "switching": switching(con, np.random.default_rng(SEED)),
        "promo_discount": con.sql("""
            select f.brand_type, f.promo_type,
                sum(s.store_discount) / sum(s.list_sales) as discount_rate, sum(s.sales) as sales
            from fct_bread_sales s join fct_promo_panel f using (product_id, store_id, week)
            group by all order by all""").df().to_dict("records"),
    }
    OUT.mkdir(exist_ok=True)
    results = json.loads(json.dumps(results), parse_float=lambda x: round(float(x), 6))
    (OUT / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    charts(con, results)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
