# COASTAL-V1.0C datasets and terms
Natural Earth public-domain 1:10m source layers:
- https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_rivers_lake_centerlines.geojson (selected source attribute columns).
- https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_lakes.geojson (only Reservoir features, selected attributes).
Generalized reference geometry; not survey-grade, not a comprehensive dam registry. Dam name is metadata, reservoir representative point is not dam position.
Open-Meteo / Copernicus GloFAS and ERA5 model outputs: https://open-meteo.com/en/terms ; check terms for intended use; attribution required. Snapshot date and returned grid positions in each JSON.
HydroBASINS: Lehner B., Grill G. 2013 doi:10.1002/hyp.9740; download on demand after reviewing terms https://www.hydrosheds.org/products/hydrobasins. Source shapefile ZIPs not distributed.
Global Dam Watch: https://doi.org/10.6084/m9.figshare.25988293.v1 (CC BY 4.0). Fetch unavailable during release test; CSV import via explicit template available.
US Bureau of Reclamation RISE item 508 https://data.usbr.gov/catalog/2362/item/508; public data adapter tested against schema fixture but provider inaccessible at release.
NASA IMERG numerical files: https://search.earthdata.nasa.gov/ ; authorized provider file import (HDF5/NetCDF4 or normalized CSV), no credentials collected. No numerical IMERG source file bundled. Any fixture is synthetic and never presented as observation.
Lake Powell monthly 2025: 12 published date/value pairs transcribed from the US Bureau of Reclamation historical monthly table, feet, provisional and subject to revision; vertical datum not stated by that table, not comparable without verification.
https://www.usbr.gov/rsvrWater/table/HistoricTable.html?datatype=Monthly+Data&elev=1928&reservoirtype=Reservoir&siteID=919&siteName=LAKE+POWELL&startDate=15-Oct-2016
