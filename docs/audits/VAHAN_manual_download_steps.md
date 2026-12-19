# VAHAN manual download steps (Parivahan Analytics, CAPTCHA required)

Date: 30 Oct 2026. Page: https://analytics.parivahan.gov.in/analytics/vahanpublicreport?lang=en

**Why manual.** One automated page load on 30 Oct 2026 returned HTTP 200. The page contains CAPTCHA fields (`captchaImage`, `CaptchaValue`, "CAPTCHA:"), so automated queries are not attempted.

**What the page offers.** These filter labels were read from the page HTML:
- State, District, RTO
- Year Type (Calendar or Financial Year; "Last 1 Year"; "1 Month Flexible")
- Category Group, Sub-Category, Class
- Fuel, EV Type (ELECTRIC(BOV), PURE EV, PLUG-IN HYBRID EV, STRONG HYBRID EV)
- Status, Active Type, Owner Type
- Transport / Non-Transport
- "Fitness Valid as On Date?"
- Maker, Emission

The labels are Verified. The exact behaviour of each control (which axis options exist, export format) is **Unknown** until it is used in a browser. Correct these steps where the page differs, and note the differences in the file log below.

**Terms.** The Parivahan Copyright Policy (parivahan.gov.in/content/website-policies, read 30 Oct 2026) allows reproducing content only "after taking proper permission" from the Web Information Manager (wim[dot]rth[at]nic[dot]in). Keep downloads in `data/raw/vahan/`, which git ignores. Request permission before publishing any raw extract.

## A. Active-fleet snapshot (stock): Karnataka, by RTO × vehicle class × owner type

Do this pull only if the page offers a status or "as on date" view. Otherwise record "not available" in the log.

1. Open the page in a normal browser.
2. Set **State** = Karnataka.
3. Set **RTO** = one office at a time, starting with KA1. There are 68 offices (KA1–KA71 plus KA99; KA57 is the STU and autorickshaw office).
4. Set **Status** / **Active Type** = the option meaning active or valid registrations. Write down its exact wording.
5. Set **Fuel / EV Type** = ELECTRIC(BOV) and PURE EV.
6. Set the rows to **Class** and the columns to **Owner Type**, or the nearest available layout. Write down what you chose.
7. If "Fitness Valid as On Date?" is offered, record whether it is ticked and the date. Use one rule for all offices.
8. Type the CAPTCHA and press the search or refresh button.
9. Export (Excel or CSV) and save as `data/raw/vahan/analytics_ka_active_<RTO>_<YYYY-MM-DD>.<ext>`. The date is the download date. Example: `analytics_ka_active_KA01_2026-10-31.xlsx`, with RTO codes zero-padded to two digits.
10. Repeat for each office: **68 downloads**.

## B. Hybrids and 2020–2021 (Phase B; only if you decide to pull them)

The old dashboard (no CAPTCHA) can do these with `src/evinfra/validation/fetch_vahan_allfuel_phase_a.py`, extended with a fuel filter after your decision:

- **Hybrids 2022–2026:** PLUG-IN HYBRID EV + STRONG HYBRID EV, office × year, Y = Vehicle Class, X = Month. That is 68 × 5 = **340 exports** (about 1,300 HTTP requests, ~50 min at 2 s spacing).
- **2020–2021:** all-fuel and battery-EV, office × year. That is 68 × 2 × 2 = **272 exports** (about 1,050 requests, ~40 min). Offices that opened on VAHAN-4 after 2020 return partial years; check the start date in the office list.

Manual alternative on Analytics: the same filters as section A, with **Status** set to "all" and **Year Type** = Calendar Year. Save as `data/raw/vahan/analytics_ka_<fuelgroup>_<RTO>_<YYYY>.<ext>`.

## C. District filter (to evaluate before using)

The Analytics page has a **District** filter. Whether it means the owner's address district or the registering office's district is **Unknown**. Before using it for any district demand figure:
- Pull one district.
- Compare it with the sum of that district's offices in `configs/ka_rto_district_crosswalk.csv` (from S35).
- Record the result.

## File log (fill in for each file)

| File | Filters exactly as set | Download time (IST) | Notes |
| --- | --- | --- | --- |
