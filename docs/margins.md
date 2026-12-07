# Margin levels for NYMEX NY Harbor ULSD (HO) futures

Owner: Rohit Kakumani. These are the inputs to `INITIAL_PUBLISHED` and `MAINTENANCE_PUBLISHED` in
`src/scenarios/run.py`. All levels are in U.S. dollars per contract (42,000 gallons), front month.

## Levels used

| Year / quarter | Hedge date | Maintenance ($/contract) | Initial ($/contract) | How the initial level was obtained | Source |
|---|---|---|---|---|---|
| 2008, all quarters | n/a | 10,000 | 13,500 | stated by the source | [3] |
| 2020 Q1 | 2019-12-31 | not found | 6,596.71 | assumption, see below | none |
| 2020 Q2 | 2020-03-31 | not found | 3,291.85 | assumption, see below | none |
| 2020 Q3 | 2020-06-30 | not found | 3,831.82 | assumption, see below | none |
| 2020 Q4 | 2020-09-30 | 4,500 | 4,950 | 1.10 x maintenance | [2] |
| 2022 Q1 | 2021-12-31 | 5,950 | 6,545 | 1.10 x maintenance | [2] |
| 2022 Q2 | 2022-03-31 | 17,000 | 18,700 | 1.10 x maintenance | [2] |
| 2022 Q3 | 2022-06-30 | 14,000 | 15,400 | 1.10 x maintenance | [2] |
| 2022 Q4 | 2022-09-30 | 12,250 | 13,475 | 1.10 x maintenance | [2] |
| 2026, all quarters | n/a | 11,106.00 | 12,216.60 | stated by the source | [1] |

For 2020 Q4 and 2022 the level is the one in force on the quarter's hedge date (the last trading day
before the quarter), so a hedge decision never uses a margin level published after it.

## Sources

[1] RHB Investment Bank, "Initial & Maintenance Margins for Futures", Foreign section, row "Heating Oil
Futures" (NYMEX, code HO). Effective date shown on the page: 3 December 2026.
https://www.rhbinvest.com/futures/margin-requirements/index.html
Retrieved 2026-12-06. This is a broker's schedule. The page does not say whether the levels are the
exchange minimum or the broker's own requirement.

[2] CME Group, "Minimum Performance Bond Requirements", NY HARBOR ULSD FUT, product code HO-01,
daily records from 2020-09-30 to 2023-10-19.
https://www.cmegroup.com/clearing/risk-management/files/HO-2020-to-2023-10-19.pdf
Retrieved 2026-12-06. The file has one margin column. It does not label the level as initial or
maintenance, or as a hedger or speculator rate. We treat it as the maintenance level.

[3] NYMEX press release, "NYMEX to Change Margins for Heating Oil Related Futures Contracts", June 2008.
https://www.cmegroup.com/media-room/press-releases/2008/6/09/nymex-to-change-marginsforheatingoilrelatedfuturescontracts
Retrieval date: TO FILL IN (Rohit). Effective date of the change: TO FILL IN (Rohit).
Customer class and contract month that the 13,500 and 10,000 refer to: TO FILL IN (Rohit).

## Front-month level changes in source [2]

Date each new level first appears, and the level in $/contract:

| Date | Level | Date | Level | Date | Level |
|---|---|---|---|---|---|
| 2020-09-30 | 4,500 | 2022-02-07 | 7,000 | 2022-08-12 | 13,000 |
| 2020-10-07 | 4,000 | 2022-02-23 | 7,700 | 2022-09-23 | 12,250 |
| 2021-03-05 | 4,400 | 2022-03-02 | 9,000 | 2022-11-04 | 12,900 |
| 2021-03-22 | 5,125 | 2022-03-04 | 11,250 | 2022-12-07 | 11,500 |
| 2021-07-21 | 5,550 | 2022-03-07 | 13,000 | 2023-03-03 | 9,000 |
| 2021-11-19 | 5,150 | 2022-03-09 | 15,500 | 2023-03-24 | 7,900 |
| 2021-11-30 | 5,950 | 2022-03-11 | 17,000 | 2023-05-19 | 7,400 |
| 2022-01-20 | 6,250 | 2022-04-12 | 15,750 | 2023-08-11 | 7,800 |
| 2022-01-31 | 6,550 | 2022-06-02 | 14,000 | 2023-09-29 | 8,600 |

## Assumptions

1. **Initial margin is 1.10 times maintenance where the source gives one level only** (2020 Q4 and 2022).
   The factor is the ratio in source [1]: 12,216.60 / 11,106.00 = 1.10. Source [2] does not state it.
2. **No published level was found for 2020 Q1 to Q3.** Source [2] starts on 2020-09-30. For these quarters
   the initial margin is the 2026 initial margin as a share of contract value, applied to the quoted
   front-month price on the hedge date. The share is 12,216.60 / (3.7557 $/gal x 42,000 gal) = 7.74%,
   using the `ho` price on 2026-12-01, the last day of the sample.
3. **2008 and 2026 use one level for the whole year.** The 2008 level comes from a June 2008 notice and the
   2026 level took effect on 3 December 2026, so earlier quarters of those years may have had other levels.
4. **Hedger and speculator rates are not distinguished** in any of the three sources as we read them.

The table produced by `python -m src.scenarios.run` labels every row with one of: `published initial`,
`1.10 x published maintenance`, `assumed share of contract value`.
