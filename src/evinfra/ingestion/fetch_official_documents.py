"""Download official documents unchanged into data/raw/ with a sidecar manifest.

Each document in DOCUMENTS has a register ID, a URL and a local file name. The file is
saved byte-for-byte and never overwritten; a re-download must be byte-identical or the
script stops. The manifest records the URL, final URL, HTTP status, content type,
Last-Modified, size, SHA-256 and retrieval time.

Uses only the standard library. Run from the repository root:
    python src/evinfra/ingestion/fetch_official_documents.py [ID ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "raw"
USER_AGENT = "evinfra/0.1 (EV infrastructure research prototype)"
KT = "https://transport.karnataka.gov.in"
KGIS = "https://kgis.ksrsac.in/kgismaps2/rest/services"

# Karnataka State monthly statements (S25), keyed by the 'AS ON' month printed in the file.
# The file published as 'KAR AUG 2026' prints 'AS ON 31-08-2026' but repeats the September
# 2026 figures; it is kept as published (see register S25).
S25_STATEMENTS = {
    "2023-04": f"{KT}/storage/pdf-files/apr%2023%20kar%20data%20new1.pdf",
    "2023-05": f"{KT}/storage/pdf-files/MAY%2023%20KAR%20DATA.pdf",
    "2023-06": f"{KT}/storage/pdf-files/JUN%2023%20KAR%20DATA.pdf",
    "2023-07": f"{KT}/storage/pdf-files/JULYKAR23.pdf",
    "2023-08": f"{KT}/storage/pdf-files/AUGKAR23.pdf",
    "2023-09": f"{KT}/storage/pdf-files/SEPKAR23.pdf",
    "2023-10": f"{KT}/storage/pdf-files/OCTKAR23.pdf",
    "2023-11": f"{KT}/storage/pdf-files/NOVKAR23.pdf",
    "2023-12": f"{KT}/storage/pdf-files/deckar23.pdf",
    "2024-01": f"{KT}/storage/pdf-files/JANKAR2024.pdf",
    "2024-02": f"{KT}/storage/pdf-files/VEHKAR2024.pdf",
    "2024-03": f"{KT}/storage/pdf-files/MARKARDATA.pdf",
    "2024-04": f"{KT}/storage/pdf-files/APRILKARDATA.pdf",
    "2024-05": f"{KT}/storage/pdf-files/may24kardata.pdf",
    "2024-06": f"{KT}/storage/pdf-files/KARJUN24.pdf",
    "2024-07": f"{KT}/storage/pdf-files/JULYKAR24.pdf",
    "2024-08": f"{KT}/storage/pdf-files/AUGKAR2024.pdf",
    "2024-09": f"{KT}/storage/pdf-files/sepkar24.pdf",
    "2024-10": f"{KT}/storage/pdf-files/KAROCT24.pdf",
    "2024-11": f"{KT}/storage/pdf-files/KARNOV24.pdf",
    "2024-12": f"{KT}/storage/pdf-files/DECKAR24.pdf",
    "2025-01": f"{KT}/storage/pdf-files/KARJAN25.pdf",
    "2025-02": f"{KT}/storage/pdf-files/KARFEB25.pdf",
    "2025-03": f"{KT}/storage/pdf-files/KARMAR25.pdf",
    "2025-04": f"{KT}/uploads/media_to_upload1757142005.pdf",
    "2025-05": f"{KT}/uploads/media_to_upload1757142098.pdf",
    "2025-06": f"{KT}/uploads/media_to_upload1757142173.pdf",
    "2025-07": f"{KT}/uploads/media_to_upload1757142333.pdf",
    "2025-08": f"{KT}/uploads/media_to_upload1757142424.pdf",
    "2025-09": f"{KT}/uploads/media_to_upload1770021624.pdf",
    "2025-10": f"{KT}/uploads/media_to_upload1770023874.pdf",
    "2025-11": f"{KT}/uploads/media_to_upload1770023947.pdf",
    "2025-12": f"{KT}/uploads/media_to_upload1770024233.pdf",
    "2026-01": f"{KT}/uploads/KAR%20JAN%202026_1779690274.pdf",
    "2026-02": f"{KT}/uploads/KAR%20FEB%202026_1779691311.pdf",
    "2026-03": f"{KT}/uploads/KAR%20MAR%202026_1779692199.pdf",
    "2026-04": f"{KT}/uploads/KAR%20APR%202026_1779693400.pdf",
    "2026-05": f"{KT}/uploads/KAR%20MAY%202026_1782132604.pdf",
    "2026-06": f"{KT}/uploads/KAR%20June%202026_1783928001.pdf",
    "2026-07": f"{KT}/uploads/KAR%20July%202026_1792134229.pdf",
    "2026-08": f"{KT}/uploads/KAR%20AUG%202026_1792135291.pdf",
    "2026-09": f"{KT}/uploads/KAR%20SEP%202026_1792135895.pdf",
}

# (register ID, key, URL, local file name)
DOCUMENTS = [
    (
        "S30",
        "kt_annual_report_2021_22_en",
        f"{KT}/storage/pdf-files/annual%20report%202022-202-397.pdf",
        "S30_ka_transport_annual_report_2021-22_english.pdf",
    ),
    *(
        (
            "S25",
            f"kt_statement_kar_{month}",
            url,
            f"S25_ka_transport_monthly_statement_KAR_{month}.pdf",
        )
        for month, url in S25_STATEMENTS.items()
    ),
    (
        "S15",
        "bee_copyright_policy",
        "https://www.beeindia.gov.in/show_content.php?lang=1&level=1&ls_id=379&lid=232",
        "S15_bee_website_copyright_policy_2026-10-26.html",
    ),
    (
        "S33",
        "mop_evci_guidelines_2024",
        "https://beeindia.gov.in/WriteReadData/L45218/2841453721548450.pdf",
        "S33_mop_evci_guidelines_2024-09-17.pdf",
    ),
    (
        "S34",
        "mhi_pm_edrive_ev_pcs_guidelines",
        (
            "https://pmedrive.heavyindustries.gov.in/docs/policy_document/"
            "EV%20PCS%20operational%20guidelines_F.pdf"
        ),
        "S34_mhi_pm_edrive_ev_pcs_operational_guidelines_2025-09-26.pdf",
    ),
    (
        "S34",
        "mhi_pm_edrive_ev_pcs_faq",
        (
            "https://pmedrive.heavyindustries.gov.in/docs/policy_document/"
            "FAQs-Operational%20Guidelines%20for%20EV%20PCS%20under%20PM%20E-DRIVE.pdf"
        ),
        "S34_mhi_pm_edrive_ev_pcs_faq.pdf",
    ),
    # Geography, access, planning, siting and grid evidence (acquired 2026-12-09)
    (
        "S54",
        "kt_rto_arto_office_directory",
        f"{KT}/12/regional-and-assistant-regional-transport-officers/en",
        "S54_ka_transport_rto_arto_office_directory_2026-12-09.html",
    ),
    (
        "S55",
        "invest_karnataka_clean_mobility_policy_press_release",
        "https://investkarnataka.co.in/wp-content/uploads/2025/03/Government-of-Karnataka-Unveils-Clean-Mobility-Policy.pdf",
        "S55_invest_karnataka_clean_mobility_policy_2025-30_press_release.pdf",
    ),
    (
        "S58",
        "ka_budget_speech_2026_27_en",
        "https://finance.karnataka.gov.in/uploads/Eng%20Final%20BS%202026-27_1772786310.pdf",
        "S58_ka_budget_speech_2026-27_english.pdf",
    ),
    (
        "S59",
        "kptcl_annual_report_2024_25",
        "https://kptcl.karnataka.gov.in/uploads/media_to_upload1768298445.pdf",
        "S59_kptcl_annual_report_2024-25.pdf",
    ),
    (
        "S60",
        "escom_common_sr_2025_26_vol6",
        "https://cescmysore.karnataka.gov.in/uploads/ESCOM%20SR-2025-26%20wef%20%2001_1776750249.pdf",
        "S60_escom_common_sr_2025-26_vol6_wef_2026-03-01.pdf",
    ),
    (
        "S60",
        "escom_common_sr_2025_26_adoption_om",
        "https://cescmysore.karnataka.gov.in/uploads/Adoption%20OM%20-%20ESCOM%20SR-2025-26%20wef%2001_1776750214.pdf",
        "S60_escom_common_sr_2025-26_adoption_om.pdf",
    ),
    (
        "S61",
        "bmtc_depot_directory",
        "https://mybmtc.karnataka.gov.in/40/depots/en",
        "S61_bmtc_depot_directory_2026-12-09.html",
    ),
    # Timing evidence: connection deadlines (S62), policy-break gazettes (S63), programme progress (S64); acquired 2026-12-09
    (
        "S62",
        "mop_roc_amendment_rules_2024_gsr125e",
        "https://egazette.gov.in/WriteReadData/2024/252303.pdf",
        "S62_mop_electricity_rights_of_consumers_amendment_rules_2024_gsr125e.pdf",
    ),
    (
        "S62",
        "mop_roc_amendment_rules_2026_draft",
        "https://www.powermin.gov.in/static/uploads/2026/11/91cbea9d2d77a3f233f8cfce17c3329a.pdf",
        "S62_mop_electricity_rights_of_consumers_amendment_rules_2026_draft.pdf",
    ),
    (
        "S62",
        "kerc_sop_regulations_2022",
        "https://kerc.karnataka.gov.in/uploads/media_to_upload1720004194.pdf",
        "S62_kerc_rights_of_consumers_sop_regulations_2022.pdf",
    ),
    (
        "S62",
        "kerc_draft_electricity_supply_regulations_2026",
        "https://kerc.karnataka.gov.in/uploads/12121787573621.pdf",
        "S62_kerc_draft_electricity_supply_regulations_2026.pdf",
    ),
    (
        "S62",
        "kerc_regulations_index",
        "https://kerc.karnataka.gov.in/27/regulations/en",
        "S62_kerc_regulations_index_2026-12-09.html",
    ),
    (
        "S63",
        "fame2_extension_so2526e_2021",
        "https://egazette.gov.in/WriteReadData/2021/227870.pdf",
        "S63_mhi_fame2_extension_so2526e_2021-06-25.pdf",
    ),
    (
        "S63",
        "fame2_e2w_incentive_cut_so2235e_2023",
        "https://egazette.gov.in/WriteReadData/2023/245971.pdf",
        "S63_mhi_fame2_e2w_incentive_so2235e_2023-05-19.pdf",
    ),
    (
        "S63",
        "emps_2024_so1334e",
        "https://egazette.gov.in/WriteReadData/2024/252967.pdf",
        "S63_mhi_emps_2024_so1334e_2024-03-13.pdf",
    ),
    (
        "S63",
        "emps_2024_extension_so3009e",
        "https://egazette.gov.in/WriteReadData/2024/255800.pdf",
        "S63_mhi_emps_2024_extension_so3009e_2024-07-26.pdf",
    ),
    (
        "S64",
        "pib_fame2_omc_evpcs_sanction_2023_03_28",
        "https://pib.gov.in/PressReleasePage.aspx?PRID=1911394",
        "S64_pib_mhi_fame2_omc_7432_evpcs_sanction_2023-03-28.html",
    ),    # K-GIS (KSRSAC) ArcGIS REST layers for land/amenity screening (E2); queried 2026-12-09, terms not stated on the service
    ("S67", "kgis_services_directory", f"{KGIS}?f=json", "S67_kgis_rest_services_directory_2026-12-09.json"),
    ("S67", "kgis_govt_land_layer_metadata", f"{KGIS}/Govt_Land/Govt_Land_Details/MapServer/0?f=json", "S67_kgis_govt_land_layer_metadata_2026-12-09.json"),
    ("S67", "kgis_govt_land_count", f"{KGIS}/Govt_Land/Govt_Land_Details/MapServer/0/query?where=1%3D1&returnCountOnly=true&f=json", "S67_kgis_govt_land_count_2026-12-09.json"),
    ("S67", "kgis_kiadb_industrial_areas", f"{KGIS}/KIADB/KIADB/MapServer/0/query?where=1%3D1&outFields=objectid,industrycode,industryname,kgisdistrictcode&outSR=4326&f=geojson", "S67_kgis_kiadb_industrial_areas_2026-12-09.geojson"),
    ("S67", "kgis_flood_vulnerable_locations", f"{KGIS}/Flooding/Flooding/MapServer/0/query?where=1%3D1&outFields=OBJECTID,WARD_NAME,WARDNO,LocationName,ZONE,KGISFVLID&outSR=4326&f=geojson", "S67_kgis_flood_vulnerable_locations_2026-12-09.geojson"),
    ("S67", "kgis_transport_depots", f"{KGIS}/Transport/Depot/MapServer/0/query?where=1%3D1&outFields=OBJECTID,DepartmentCode,Department,DepotName,Division_Eng,Location,KGISDepotID,KGISVillageID,KGISWardID&outSR=4326&f=geojson", "S67_kgis_transport_depots_2026-12-09.geojson"),
    ("S67", "kgis_bescom_escom_boundary", f"{KGIS}/Bescom/Bescom/MapServer/11/query?where=1%3D1&outFields=OBJECTID,KGISEscomID,EscomName,EscomCode&outSR=4326&f=geojson", "S67_kgis_bescom_escom_boundary_2026-12-09.geojson"),
    # K-GIS (KSRSAC) Assembly Constituency boundaries; the downloads page also carries the copyright, terms and disclaimer text
    ("S70", "kgis_assembly_constituency_boundaries", "https://kgis.ksrsac.in/kgisdocuments/PDF_KML_SHP/ACBoundary/AC_Boundary_SHP.zip", "S70_kgis_assembly_constituency_boundaries_2026-12-13.zip"),
    ("S70", "kgis_downloads_page_terms", "https://kgis.ksrsac.in/kgis/downloads.aspx", "S70_kgis_downloads_page_terms_2026-12-13.html"),
]


def fetch(url: str) -> tuple[bytes, dict]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=300) as response:
        data = response.read()
        meta = {
            "final_url": response.geturl(),
            "http_status": response.status,
            "content_type": response.headers.get("Content-Type"),
            "last_modified": response.headers.get("Last-Modified"),
        }
    return data, meta


def save(dataset_id: str, key: str, url: str, name: str, raw: Path = RAW) -> dict:
    path = raw / name
    data, meta = fetch(url)
    digest = hashlib.sha256(data).hexdigest()
    if path.exists():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{path} exists with different content; not overwritten")
        status = "unchanged"
    else:
        raw.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        status = "written"
    manifest = {
        "dataset_id": dataset_id,
        "document": key,
        "source_url": url,
        **meta,
        "retrieved_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "local_filename": f"data/raw/{name}",
        "bytes": len(data),
        "sha256": digest,
    }
    manifest_path = path.with_name(path.name + ".manifest.json")
    if status == "written" or not manifest_path.exists():
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {"file": name, "status": status, "sha256": digest, "bytes": len(data)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ids", nargs="*", help="register IDs or keys (default: all)")
    args = parser.parse_args(argv)
    chosen = [d for d in DOCUMENTS if not args.ids or d[0] in args.ids or d[1] in args.ids]
    results = [save(*d) for d in chosen]
    json.dump(results, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
