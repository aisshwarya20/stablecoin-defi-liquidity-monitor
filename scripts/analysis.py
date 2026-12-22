"""
Step 3: the analysis.

Reads the clean tables in data/tableau/ and computes every number quoted in
the README, so each finding can be traced back to code. Writes:

  results/key_numbers.json        every headline number, machine-readable
  results/findings.md             the findings in plain English, generated from those numbers
  results/monthly_net_issuance.csv  net mint/burn per token per month (also handy in Tableau)
  results/usdt_chain_activity.csv   30-day averages behind the Ethereum vs Tron comparison
"""
import json
import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "tableau"
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

tok = pd.read_csv(DATA / "token_supply_daily.csv", parse_dates=["date"])
chn = pd.read_csv(DATA / "supply_by_chain_daily.csv", parse_dates=["date"])

END = tok["date"].max()
YEAR_AGO = END - pd.DateOffset(years=1)
B = 1e9
k = {"data_end": END.date().isoformat(), "year_ago": YEAR_AGO.date().isoformat()}

supply = tok.pivot(index="date", columns="token", values="supply_usd")


def at(series, day):
    """Value on `day`, or the last value before it."""
    return float(series.loc[:day].dropna().iloc[-1])


# ---------------------------------------------------------------- 1. growth
total = supply.sum(axis=1)
k["total_supply_now_b"] = round(total.loc[END] / B, 1)
k["total_supply_year_ago_b"] = round(total.loc[YEAR_AGO] / B, 1)
k["total_growth_pct"] = round((total.loc[END] / total.loc[YEAR_AGO] - 1) * 100, 1)
k["total_added_b"] = round((total.loc[END] - total.loc[YEAR_AGO]) / B, 1)
for t in ["USDT", "USDC"]:
    k[f"{t}_now_b"] = round(supply.loc[END, t] / B, 1)
    k[f"{t}_growth_pct"] = round((supply.loc[END, t] / supply.loc[YEAR_AGO, t] - 1) * 100, 1)
share_now = supply.loc[END] / total.loc[END]
share_then = supply.loc[YEAR_AGO] / total.loc[YEAR_AGO]
k["usdt_plus_usdc_share_now_pct"] = round((share_now["USDT"] + share_now["USDC"]) * 100, 1)
k["USDT_share_now_pct"] = round(share_now["USDT"] * 100, 1)
k["USDT_share_year_ago_pct"] = round(share_then["USDT"] * 100, 1)

# monthly net issuance (month-end supply minus previous month-end)
month_end = supply.resample("ME").last()
monthly = month_end.diff().stack().rename("net_change_usd").reset_index()
monthly.columns = ["month", "token", "net_change_usd"]
monthly["month"] = monthly["month"].dt.to_period("M").astype(str)
monthly.to_csv(RES / "monthly_net_issuance.csv", index=False)
tot_month = month_end.sum(axis=1).diff()
k["biggest_month_total"] = tot_month.idxmax().strftime("%Y-%m")
k["biggest_month_total_added_b"] = round(tot_month.max() / B, 1)

# growth stalled after October 2025?
OCT = pd.Timestamp("2025-10-31")
k["total_supply_2025_10_31_b"] = round(total.loc[OCT] / B, 1)
k["total_growth_since_oct_b"] = round((total.loc[END] - total.loc[OCT]) / B, 1)
k["total_growth_since_oct_pct"] = round((total.loc[END] / total.loc[OCT] - 1) * 100, 1)
k["total_growth_yearago_to_oct_b"] = round((total.loc[OCT] - total.loc[YEAR_AGO]) / B, 1)
k["total_peak_b"] = round(total.max() / B, 1)
k["total_peak_date"] = total.idxmax().date().isoformat()
for t in ["USDT", "USDC", "USDe"]:
    k[f"{t}_change_since_oct_b"] = round((supply.loc[END, t] - supply.loc[OCT, t]) / B, 1)
usde = supply["USDe"].dropna()
k["usde_peak_b"] = round(usde.max() / B, 1)
k["usde_peak_date"] = usde.idxmax().date().isoformat()
k["usde_now_b"] = round(usde.loc[END] / B, 1)
k["usde_drop_from_peak_pct"] = round((usde.loc[END] / usde.max() - 1) * 100, 1)

# ---------------------------------------------------------------- 2. USDT: Ethereum vs Tron
u = chn[chn["token"] == "USDT"].pivot(index="date", columns="chain",
                                      values=["supply_usd", "transfers", "active_addresses"])
eth_s, trx_s = u[("supply_usd", "Ethereum")], u[("supply_usd", "Tron")]
diff = (eth_s - trx_s).dropna()
lead = diff > 0
flips = diff[lead.ne(lead.shift())].index[1:]
k["usdt_eth_overtook_tron_last"] = flips[-1].date().isoformat()
k["usdt_eth_supply_now_b"] = round(eth_s.loc[END] / B, 1)
k["usdt_trx_supply_now_b"] = round(trx_s.loc[END] / B, 1)

win = slice(END - pd.Timedelta(days=29), END)   # last 30 days
act = pd.DataFrame({
    "chain": ["Ethereum", "Tron"],
    "avg_supply_usd": [eth_s.loc[win].mean(), trx_s.loc[win].mean()],
    "avg_daily_transfers": [u[("transfers", "Ethereum")].loc[win].mean(),
                            u[("transfers", "Tron")].loc[win].mean()],
    "avg_daily_active_addresses": [u[("active_addresses", "Ethereum")].loc[win].mean(),
                                   u[("active_addresses", "Tron")].loc[win].mean()],
})
act["transfers_per_1b_supply"] = act["avg_daily_transfers"] / (act["avg_supply_usd"] / B)
act.to_csv(RES / "usdt_chain_activity.csv", index=False)
e, t_ = act.iloc[0], act.iloc[1]
k["usdt_tron_transfers_multiple"] = round(t_["avg_daily_transfers"] / e["avg_daily_transfers"], 1)
k["usdt_tron_addresses_multiple"] = round(t_["avg_daily_active_addresses"] / e["avg_daily_active_addresses"], 1)
k["usdt_eth_avg_daily_transfers_k"] = round(e["avg_daily_transfers"] / 1e3)
k["usdt_trx_avg_daily_transfers_k"] = round(t_["avg_daily_transfers"] / 1e3)

# ---------------------------------------------------------------- 3. USDC leaving Ethereum
c = chn[chn["token"] == "USDC"].pivot(index="date", columns="chain", values="supply_usd")
c_share_other = c["Other chains"] / c.sum(axis=1)
for label, day in [("2022", pd.Timestamp("2022-05-23")), ("2024", pd.Timestamp("2024-05-23")),
                   ("now", END)]:
    k[f"usdc_other_chains_share_{label}_pct"] = round(at(c_share_other, day) * 100, 1)
k["usdc_other_chains_peak_pct"] = round(c_share_other.max() * 100, 1)
k["usdc_other_chains_peak_date"] = c_share_other.idxmax().date().isoformat()
# data caveat: one-day jump in "Other chains" that looks like a coverage change
jump = c["Other chains"].diff()
k["usdc_other_biggest_one_day_drop_b"] = round(jump.min() / B, 1)
k["usdc_other_biggest_one_day_drop_date"] = jump.idxmin().date().isoformat()
k["usdc_eth_share_now_pct"] = round(c.loc[END, "Ethereum"] / c.loc[END].sum() * 100, 1)

# ---------------------------------------------------------------- 4. USDC and SVB
usdc_p = tok[tok["token"] == "USDC"].set_index("date")["price_usd"]
svb = usdc_p.loc["2023-03-01":"2023-03-31"]
k["usdc_svb_low_price"] = round(float(svb.min()), 4)
k["usdc_svb_low_date"] = svb.idxmin().date().isoformat()
pre = supply.loc["2023-03-09", "USDC"]
k["usdc_pre_svb_supply_b"] = round(pre / B, 1)
k["usdc_2023_04_30_supply_b"] = round(supply.loc["2023-04-30", "USDC"] / B, 1)
k["usdc_drop_by_apr30_pct"] = round((supply.loc["2023-04-30", "USDC"] / pre - 1) * 100, 1)
low_after = supply["USDC"].loc["2023-03-09":"2024-12-31"]
k["usdc_trough_b"] = round(low_after.min() / B, 1)
k["usdc_trough_date"] = low_after.idxmin().date().isoformat()
back = supply["USDC"].loc["2023-03-10":]
k["usdc_back_above_pre_svb"] = back[back >= pre].index[0].date().isoformat()

# ---------------------------------------------------------------- 5. BUSD wind-down
busd = supply["BUSD"]
k["busd_2023_02_12_b"] = round(busd.loc["2023-02-12"] / B, 1)
k["busd_2023_12_31_b"] = round(busd.loc["2023-12-31"] / B, 2)
k["busd_drop_2023_pct"] = round((busd.loc["2023-12-31"] / busd.loc["2023-02-12"] - 1) * 100, 1)

# ---------------------------------------------------------------- 6. peg stability, last 12 months
last12 = tok[tok["date"] > YEAR_AGO]
peg = last12.groupby("token")["peg_deviation_bps"].agg(
    days="size",
    within_25bps=lambda s: (s.abs() <= 25).mean() * 100,
    worst_bps=lambda s: s.loc[s.abs().idxmax()])
peg = peg.round(1)
peg.to_csv(RES / "peg_last_12_months.csv")
k["peg_last12"] = peg.to_dict(orient="index")

(RES / "key_numbers.json").write_text(json.dumps(k, indent=2))

# ---------------------------------------------------------------- findings in words
def money(x):
    """Signed dollars in billions, for example +$7.2B or -$5.1B."""
    return f"{'+' if x >= 0 else '-'}${abs(x)}B"


f = f"""# Findings (data to {k['data_end']})

Generated by `scripts/analysis.py`. Every number below comes from `results/key_numbers.json`.

1. **Stablecoin supply grew {k['total_growth_pct']}% in a year.** The eight coins tracked here went
   from ${k['total_supply_year_ago_b']}B on {k['year_ago']} to ${k['total_supply_now_b']}B on {k['data_end']}
   (${k['total_added_b']}B added). USDT grew {k['USDT_growth_pct']}% and USDC {k['USDC_growth_pct']}%.
   USDT and USDC together hold {k['usdt_plus_usdc_share_now_pct']}% of the total.

2. **Almost all of that growth came before November 2025.** Supply rose ${k['total_growth_yearago_to_oct_b']}B
   between {k['year_ago']} and 2025-10-31, then only ${k['total_growth_since_oct_b']}B
   ({k['total_growth_since_oct_pct']}%) from there to {k['data_end']}: USDT
   {money(k['USDT_change_since_oct_b'])}, USDe {money(k['USDe_change_since_oct_b'])}, USDC {money(k['USDC_change_since_oct_b'])}. The all-time high so far was
   ${k['total_peak_b']}B on {k['total_peak_date']}. USDe, the synthetic dollar, shrank
   {abs(k['usde_drop_from_peak_pct'])}% from its ${k['usde_peak_b']}B peak on {k['usde_peak_date']} to ${k['usde_now_b']}B.

3. **Ethereum holds more USDT than Tron, but Tron does the payments.** Ethereum last moved ahead
   on {k['usdt_eth_overtook_tron_last']} and now holds ${k['usdt_eth_supply_now_b']}B against Tron's
   ${k['usdt_trx_supply_now_b']}B. Over the last 30 days Tron still carried {k['usdt_tron_transfers_multiple']}x
   as many USDT transfers ({k['usdt_trx_avg_daily_transfers_k']:,}K a day against {k['usdt_eth_avg_daily_transfers_k']:,}K)
   from {k['usdt_tron_addresses_multiple']}x as many active addresses.

4. **USDC is spreading beyond Ethereum.** Chains that the free data doesn't break out
   (everything except Ethereum, Tron and Avalanche, which for USDC includes Solana, Base and Arbitrum) held {k['usdc_other_chains_share_2022_pct']}% of USDC in May 2022 and
   {k['usdc_other_chains_share_2024_pct']}% in May 2024, peaked at {k['usdc_other_chains_peak_pct']}% on
   {k['usdc_other_chains_peak_date']}, and stood at {k['usdc_other_chains_share_now_pct']}% on {k['data_end']}.

5. **A bank failure cut USDC supply by over a quarter.** USDC's daily closing price fell to
   ${k['usdc_svb_low_price']} on {k['usdc_svb_low_date']} after Silicon Valley Bank failed. Supply fell from
   ${k['usdc_pre_svb_supply_b']}B on 2023-03-09 to ${k['usdc_2023_04_30_supply_b']}B by 2023-04-30
   ({k['usdc_drop_by_apr30_pct']}%), bottomed at ${k['usdc_trough_b']}B on {k['usdc_trough_date']}, and only
   passed its pre-SVB level again on {k['usdc_back_above_pre_svb']}.

Data caveat: "Other chains" for USDC fell ${abs(k['usdc_other_biggest_one_day_drop_b'])}B in one day on
{k['usdc_other_biggest_one_day_drop_date']}. That looks like a change in which chains Coin Metrics counts,
not real redemptions, so the share series has a visible step there.

6. **Regulation can switch a stablecoin off.** BUSD supply went from ${k['busd_2023_02_12_b']}B the day
   before Paxos was ordered to stop minting to ${k['busd_2023_12_31_b']}B at the end of 2023
   ({k['busd_drop_2023_pct']}%).
"""
(RES / "findings.md").write_text(f)
print(json.dumps(k, indent=1))
