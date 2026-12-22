"""
Step 4 (preview only): static PNG charts made with Python/Matplotlib.

These are NOT the Tableau dashboard. They exist so the README shows the story
before the Tableau Public workbook is built, and so you have a reference to
check your Tableau sheets against. Every chart is stamped "Python preview".
"""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "tableau"
IMG = ROOT / "images"
IMG.mkdir(exist_ok=True)

# Categorical palette in fixed order (blue, orange, aqua, yellow); text stays grey/black.
C1, C2, C3, C4 = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "figure.dpi": 150,
})

tok = pd.read_csv(DATA / "token_supply_daily.csv", parse_dates=["date"])
chn = pd.read_csv(DATA / "supply_by_chain_daily.csv", parse_dates=["date"])
events = pd.read_csv(DATA / "events.csv", parse_dates=["date"])
B = 1e9


def finish(fig, ax, title, subtitle, name):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=INK, pad=22)
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=INK2)
    fig.text(0.99, 0.01, "Python preview, not the Tableau dashboard · Data: Coin Metrics Community",
             ha="right", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(IMG / name, facecolor="white")
    plt.close(fig)
    print("saved images/" + name)


# 1 ── total supply, stacked by coin --------------------------------------------
s = tok.pivot(index="date", columns="token", values="supply_usd").fillna(0) / B
s["Other"] = s.drop(columns=["USDT", "USDC"]).sum(axis=1)
fig, ax = plt.subplots(figsize=(9, 4.6))
ax.stackplot(s.index, s["USDT"], s["USDC"], s["Other"], colors=[C1, C2, C3],
             edgecolor="white", linewidth=0.6)
end = s.index[-1]
ax.text(end, s["USDT"].iloc[-1] / 2, " USDT", color=INK, va="center", fontsize=9)
ax.text(end, s["USDT"].iloc[-1] + s["USDC"].iloc[-1] / 2, " USDC", color=INK, va="center", fontsize=9)
ax.text(end, s[["USDT", "USDC"]].iloc[-1].sum() + s["Other"].iloc[-1] / 2 + 4, " Other 6",
        color=INK, va="center", fontsize=9)
SHORT = {"2022-05-09": "UST collapse", "2023-02-13": "BUSD minting halted",
         "2023-03-10": "SVB fails", "2025-07-18": "GENIUS Act"}
ax.set_ylim(0, 340)
for i, (_, e) in enumerate(events.iterrows()):
    y = 330 if i % 2 == 0 else 312            # stagger labels so neighbours don't collide
    ax.plot([e["date"], e["date"]], [0, y - 6], color=INK2, lw=0.8, ls=":")
    ax.text(e["date"], y, SHORT[e["date"].strftime("%Y-%m-%d")], fontsize=8,
            color=INK2, ha="center", va="center")
ax.set_ylabel("Supply, $ billions")
ax.margins(x=0)
ax.set_xlim(s.index[0], end + pd.Timedelta(days=150))
finish(fig, ax, "Stablecoin supply reached $279B",
       "Eight dollar stablecoins, daily, Jan 2020 to May 23, 2026", "01_total_supply.png")

# 2 ── USDT on Ethereum vs Tron ---------------------------------------------------
u = chn[(chn["token"] == "USDT") & chn["chain"].isin(["Ethereum", "Tron"])]
u = u.pivot(index="date", columns="chain", values="supply_usd") / B
fig, ax = plt.subplots(figsize=(9, 4.2))
for chain, col in [("Ethereum", C1), ("Tron", C2)]:
    ax.plot(u.index, u[chain], color=col, lw=2)
    ax.text(u.index[-1], u[chain].iloc[-1], f" {chain} ${u[chain].iloc[-1]:.0f}B",
            color=INK, va="center", fontsize=9)
ax.set_ylabel("USDT supply, $ billions")
ax.set_xlim(u.index[0], u.index[-1] + pd.Timedelta(days=200))
ax.set_xticks(pd.to_datetime([f"{y}-01-01" for y in range(2020, 2027)]))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
finish(fig, ax, "Ethereum moved back ahead of Tron for USDT",
       "USDT supply on each chain, daily", "02_usdt_eth_vs_tron.png")

# 3 ── who uses it: 30-day average transfers -------------------------------------
act = pd.read_csv(ROOT / "results" / "usdt_chain_activity.csv")
fig, ax = plt.subplots(figsize=(9, 3.0))
ax.barh(act["chain"], act["avg_daily_transfers"] / 1e3, color=[C1, C2], height=0.5)
for i, v in enumerate(act["avg_daily_transfers"] / 1e3):
    ax.text(v, i, f"  {v:,.0f}K a day", va="center", color=INK, fontsize=9)
ax.invert_yaxis()
ax.grid(axis="y", visible=False)
ax.set_xlabel("Average daily USDT transfers, thousands")
ax.set_xlim(0, act["avg_daily_transfers"].max() / 1e3 * 1.25)
finish(fig, ax, "Tron still carries most USDT payments",
       "Average daily USDT transfers, last 30 days to May 23, 2026", "03_usdt_transfers.png")

# 4 ── USDC chain mix, 100% stacked ----------------------------------------------
c = chn[chn["token"] == "USDC"].pivot(index="date", columns="chain", values="supply_usd").fillna(0)
c = c.loc["2021-01-01":]
c["Tron and Avalanche"] = c.get("Tron", 0) + c.get("Avalanche", 0)
share = c[["Ethereum", "Other chains", "Tron and Avalanche"]].div(
    c[["Ethereum", "Other chains", "Tron and Avalanche"]].sum(axis=1), axis=0) * 100
fig, ax = plt.subplots(figsize=(9, 4.2))
ax.stackplot(share.index, share["Ethereum"], share["Other chains"], share["Tron and Avalanche"],
             colors=[C1, C2, C3], edgecolor="white", linewidth=0.6,
             labels=["Ethereum", "Other chains", "Tron and Avalanche"])
ax.legend(loc="lower left", frameon=False, fontsize=8, ncol=3)
ax.text(share.index[-1], share["Ethereum"].iloc[-1] / 2, " Ethereum", color=INK, va="center")
ax.text(share.index[-1], share["Ethereum"].iloc[-1] + share["Other chains"].iloc[-1] / 2,
        " Other chains", color=INK, va="center")
ax.set_ylim(0, 100)
ax.set_ylabel("Share of USDC supply, %")
ax.set_xlim(share.index[0], share.index[-1] + pd.Timedelta(days=200))
finish(fig, ax, "USDC is spreading beyond Ethereum",
       "Share of USDC supply by chain. Other chains = every chain the free data doesn't break out",
       "04_usdc_chain_mix.png")

# 5 ── USDC around the SVB failure: two panels, one shared date axis -------------
w = tok[(tok["token"] == "USDC")].set_index("date").loc["2023-02-01":"2023-06-30"]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5), sharex=True,
                             gridspec_kw={"height_ratios": [1, 1.3]})
a1.plot(w.index, w["price_usd"], color=C1, lw=2)
a1.axhline(1, color=INK2, lw=0.8, ls=":")
low = w["price_usd"].idxmin()
a1.annotate(f"${w['price_usd'].min():.4f} on {low:%b %d}", (low, w["price_usd"].min()),
            xytext=(12, 0), textcoords="offset points", fontsize=9, color=INK, va="center")
a1.set_ylabel("Daily price, $")
a2.plot(w.index, w["supply_usd"] / B, color=C1, lw=2)
a2.set_ylabel("Supply, $ billions")
a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
fig.text(0.99, 0.01, "Python preview, not the Tableau dashboard · Data: Coin Metrics Community",
         ha="right", fontsize=7, color=INK2)
a1.set_title("A bank failure took a quarter off USDC supply", loc="left", fontsize=12,
             fontweight="bold", color=INK, pad=22)
a1.text(0, 1.04, "USDC daily price (top) and supply (bottom), Feb to Jun 2023",
        transform=a1.transAxes, fontsize=9, color=INK2)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(IMG / "05_usdc_svb.png", facecolor="white")
plt.close(fig)
print("saved images/05_usdc_svb.png")

# 6 ── monthly net issuance, all eight coins, last 24 months ---------------------
m = pd.read_csv(ROOT / "results" / "monthly_net_issuance.csv")
m = m.groupby("month", as_index=False)["net_change_usd"].sum().tail(24)
fig, ax = plt.subplots(figsize=(9, 3.8))
cols = [C1 if v >= 0 else C2 for v in m["net_change_usd"]]
ax.bar(m["month"], m["net_change_usd"] / B, color=cols, width=0.7)
ax.axhline(0, color=INK2, lw=0.8)
ax.set_xticks(range(0, len(m), 3))
ax.set_xticklabels(m["month"].iloc[::3])
ax.grid(axis="x", visible=False)
ax.set_ylabel("Net new supply, $ billions")
finish(fig, ax, "Growth stalled after October 2025",
       "Net change in supply of the eight coins per month (blue = growth, orange = shrink)",
       "06_monthly_net_issuance.png")
