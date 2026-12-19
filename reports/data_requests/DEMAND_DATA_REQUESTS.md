# Data requests for the demand parameters that remain assumptions or Bengaluru-only

Drafted 2026-12-07 for the Karnataka EV infrastructure prediction engine. None of the data below has been received. Each request names the parameter it would replace, the exact fields, and the route. Send only after the project owner approves the wording and the sender.

## 1. Karnataka Transport Department: active fleet and owner type (A3, A4, A5)

- **To:** Commissioner for Transport and Road Safety, Government of Karnataka (Shanthinagar, Bengaluru). The State Transport Department administers VAHAN data for Karnataka (NIC State Unit).
- **Route:** formal letter, or an RTI application under the RTI Act 2005 to the Public Information Officer, Transport Department.
- **Fields (battery-EV only, fuel = ELECTRIC(BOV) or PURE EV), one row per RTO × vehicle class × month, January 2015 to latest:**
  1. new registrations;
  2. deregistrations and cancellations (scrapped, transferred out of state, NOC issued);
  3. vehicles "registered and kept for use" (the Annual Report's active-stock concept);
  4. owner type (individual, firm/company, government, other);
  5. transport / non-transport category.
- **Also:** an RTO-to-district crosswalk with office jurisdictions (the missing `ka_rto_district_crosswalk.csv`).
- **Format:** CSV or XLSX. Aggregates only, no personal data.
- **Replaces:**
  - `energy.fleet_basis` (registered stock, no retirement) with active stock;
  - the browser retirement scenario (`demand.retirement`) with observed survival;
  - the company-car vs private-car split (A4 / A5).

## 2. BESCOM and the other ESCOMs (MESCOM, HESCOM, GESCOM, CESC): metered charging energy (A11, A12)

- **To:** the Managing Director of each ESCOM; BESCOM EV cell (the state nodal agency for EV charging infrastructure).
- **Route:** formal letter, citing the EV-charging tariff category in the KERC tariff order, or an RTI application to each ESCOM PIO.
- **Fields, by month and subdivision, January 2022 to latest:**
  1. number of connections and kWh billed under the EV public charging station tariff category;
  2. number of residential connections with a sanctioned EV charging load (where recorded) and their kWh, if separately metered;
  3. the location (latitude/longitude or subdivision) of every EV public charging station connection, with its sanctioned load (kW).
- **Replaces:**
  - the stated-location public share (S38 survey) with metered public energy;
  - the listed-capacity assumptions (B-series) with sanctioned load.

## 3. Charge point operators in Karnataka: session data (A9, A10, A11, B14)

- **To:** operators listed in S15/S16 BEE data for Karnataka, for example BESCOM, Tata Power EZ Charge, ChargeZone, Statiq, Jio-bp pulse, Zeon, Ather Grid and the OMC (IOCL, BPCL, HPCL) stations.
- **Route:** a data-sharing request under a non-disclosure agreement, aggregated to station × month. OCPI 2.2 `sessions` / `cdrs` exports where available.
- **Fields:** for each station and month:
  - sessions and kWh delivered, by connector type;
  - vehicle category where identified (2W / 3W / car);
  - uptime (hours available);
  - failed sessions.
- **Replaces:** the utilisation and availability assumptions, and the public share by segment, using observed public kWh against the fleet.

## 4. Fleet operators: daily distance and energy per km (A9, A10)

- **To:**
  - e-cab fleets (corporate employee transport and ride-hailing);
  - e-auto fleets and swapping operators;
  - bike-taxi and delivery fleets operating in Karnataka.
- **Route:** an aggregated telematics request under a non-disclosure agreement.
- **Fields:** per vehicle model and month:
  - fleet size;
  - mean and percentile daily km;
  - kWh drawn from the grid per km (including charger losses);
  - share of energy from depot / company hub, public stations and swapping.
- **Replaces:**
  - the certified kWh/km, which has no real-world uplift sourced (the high bound keeps the previous assumption);
  - the Bengaluru survey km/day for commercial segments (commercial respondents numbered about 100 in total).

## 5. DULT (Directorate of Urban Land Transport, Karnataka): travel surveys (A9)

- **To:** Commissioner, DULT.
- **Route:** formal letter for the household travel survey behind the Bengaluru Comprehensive Mobility Plan, and any surveys for other Karnataka cities.
- **Fields:** anonymised trip records with mode, trip length and trips per day, and household vehicle ownership.
- **Replaces:**
  - daily km for private two-wheelers and cars outside the EV-owner survey;
  - an extension of the estimates beyond Bengaluru.

## 6. Housing and home-charging access (A12)

- **To:** Karnataka RERA and the Bruhat Bengaluru Mahanagara Palike (BBMP).
- **Route:** formal letter, plus the published Census 2011 houselisting tables (HH series), which are public.
- **Fields:** the share of households in multi-unit buildings with assigned parking, and the number of apartment complexes with EV-ready or shared charging.
- **Replaces:** the home-charging-blocked scenario range (Δ).
