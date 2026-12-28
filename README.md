# Liquidity Is King
Use Python 3.12. Extract this folder, open a terminal in it and run

    python -m pip install -r requirements.txt
    python -m streamlit run app.py

For Streamlit Community Cloud, put the extracted files at the root of a private GitHub repository, including .streamlit and .github. Select app.py as the entry point. No credentials required by default. If FRED CSV access fails, optionally set FRED_API_KEY in Streamlit secrets and separately in GitHub Actions secrets. Yahoo supplies MOVE and an alternate S&P history. Yahoo can throttle requests. Review data provider licensing before redistributing data or publishing a public app.

## Schedule
The dashboard queries data on open (one-hour cache), refreshes hourly in an active session and has a manual refresh. For unattended reports enable GitHub Actions on the default branch. Run Daily liquidity report manually once to check setup. Scheduled for weekdays 23:30 UTC (5:30 pm CST or 6:30 pm CDT), including holidays. Runs may be delayed. Download daily.csv under the run's artifacts (30 days). Missing or stale data flags the run as failed while retaining available results. No email or trade actions. The dashboard queries feeds independently.

## Interpretation
Review funding spreads, repo, credit and volatility daily, then confirm weekly reserves and liquidity after H.4.1. The weekly TGA series can differ from the daily Treasury statement. Compare dates before drawing conclusions. No automatic Treasury forecast updates. Edit the scenario defaults and period in app.py after refunding announcements.
Thresholds are subjective and uncalibrated. Edit rules in monitor.py to change them, keeping row order aligned with build(). High risk for the buffer means a small buffer. Repeated repo demand is more informative than an isolated spike. These series are correlated. Avoid treating counts as a probability. Dollar figures are billions. Percent changes in the SMA distance row are percentage points in the delta column. Yahoo quotes may be provisional. Run python -m unittest to test calculations.

## Version 2 • Liquidity Stress Index
Use the complete v2 files including requirements.txt. The score adds each indicator's contribution (0, half or full weight for Normal, Watch or High). Weights in monitor.py add to 100. All ten ratings are required. Stale or missing inputs leave a gap. Changes are point differences against exactly 7 and 30 calendar days ago. The peak is the highest available score over the last 90 calendar dates including today. The history export and daily workflow include history.csv. The Treasury scenario does not affect the index.

Bands start at 0 Comfortable, 20 Stable, 40 Elevated risk, 60 Liquidity squeeze, 75 Severe liquidity stress and 90 Crisis conditions. These labels are heuristics. The S&P overlay uses a separate right axis and is partially related to the score through the 5% trend weight. Historical scores use current revised data carried forward from observation dates within freshness limits. Release lags and revisions mean this is unsuitable for point-in-time trading backtests.
