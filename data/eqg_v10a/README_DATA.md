# EQG V1.0A — data provenance and limitations

## Earthquake reports
USGS official GeoJSON all_week summary (updated every minute):
https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_week.geojson
FDSN event API documentation https://earthquake.usgs.gov/fdsnws/event/1/
Local query: 200 km around Chikkamagaluru city reference 13.32 N, 75.77 E;
approximately past 30 days, maximum 5000, earthquake event type. USGS
summary excludes non-earthquakes and retains original USGS event IDs, magnitude
type and review status. NCS public table
https://riseq.seismo.gov.in/riseq/earthquake/recent_earthquake
is parsed by schema, including IST origin time and provider source-link.
The default table coverage/pagination is not documented. It is NOT a formal
API, guaranteed full catalogue, continuous station telemetry or early warning.
USGS and NCS records stay separate. No cross-agency merging, invented
magnitudes, predicted epicenters or official hazard/alert status inferred.
A successful empty response is retained as empty and labeled; a failed fetch
keeps last valid snapshot with retrieval and staleness labels. Time windows
end at the actual execution time. Missing magnitude excluded from threshold
views. The public page may change or be rate-limited; fallback to official
NCS link if so.

Archive sources acquired 25 Dec 2026 UTC: USGS weekly 1808 earthquake events
(14 other event-type records excluded); local FDSN returned zero; NCS public
table 3203 event reports. NCS regional example reviewed M4.0 Dakshina Kannada,
12.926 N, 75.550 E, 22 Dec 2026 01:50:21 UTC, 5 km depth; 49.87 km epicentral
distance from study reference. USGS Peru example M4.5 mb, 83 km ENE Puerto Ocopa,
24 Dec 2026 07:40:46 UTC, agency ID us7000u8ac.
Each snapshot has raw-source SHA256 plus canonical packet checksum. Raw
responses are not duplicated in release. Scheduled updates retain separate
sources. Official preparedness/alerts: https://seismo.gov.in/ and
https://earthquake.usgs.gov/earthquakes/map/ . Not a replacement for emergency
services or national early-warning systems.

## RGI 7.0 Glacier inventory
RGI 7.0 Consortium (2023), Randolph Glacier Inventory — A Dataset of Global
Glacier Outlines, Version 7, Boulder, Colorado USA, NSIDC.
https://doi.org/10.5067/F6JMOVY5NAVZ
Documentation https://rgidata.org/user_guide/
Official product https://nsidc.org/data/nsidc-0770/versions/7
Source attribute CSV from OGGM scientific mirror:
https://cluster.klima.uni-bremen.de/~oggm/rgi/RGI2000-v7.0-G-global-attributes.csv
Exact source URLs and hashes in archive/rgi_metadata.json.
Subset of all rows with first-order region 13 (75,613), 14 (37,562),
15 (18,587); 131,762 distinct glacier IDs. Includes broader High Mountain
Asia (Himalaya, Tibetan Plateau, Hindu Kush, Karakoram, Pamir, Tian Shan,
etc.), not a delineation of the Himalayan mountain range itself.
Source approximately year 2000 inventory; individual source dates vary.
RGI aims to include glaciers larger than 0.01 km2; not a guarantee that
every contemporary ice patch is included. No glacier change, new ice
or melting rates inferred. Name field may contain codes; blank names
preserved; every record has RGI ID. Area is provider whole-glacier area.
No outlines bundled, only source attribute record centroid and size.

## Geography and territorial conventions
Natural Earth 1:10m public-domain map units, disputed areas and states/provinces,
https://www.naturalearthdata.com/ ; source checksums in rgi_metadata.json.
Centroids spatially matched against original Natural Earth geometry;
explicit disputed geometry applied last. Display geometry simplified
0.035 degrees. Geo tags describe map-source administrative assignment,
not legal claims/recognition, ownership, glacier area intersecting a border,
or official state statistics. Pakistan-administered Kashmir subset =
Azad Kashmir and Gilgit-Baltistan; China-administered disputed subset =
Aksai Chin and Shaksam Valley (Natural Earth spelling); Siachen tagged
indeterminate by this source and kept separately. Indian-administered disputed
areas including Arunachal Pradesh remain in India group with source noted.
These subsets overlap country counts; do not sum together.
Bangladesh has zero entries in this RGI subset. No assumption about all
modern ice conditions. All state/UT filters retained even for zero records.
World coastline from Natural Earth (public domain).
