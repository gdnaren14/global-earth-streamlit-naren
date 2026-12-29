# Data and provenance
- archive/catalogue.json: actual live-query metadata snapshot; acquisition timestamps, footprint geometry, provider source, query/retrieval time, checksum. Not image pixels or displacement.
- ground/archive/*.json: actual USGS and NCS provider catalogues. NCS public HTML table schema was validated; it is not an official documented streaming API. Agencies may report distinct solutions for the same event.
- coastlines.geojson: Natural Earth 1:110m coastline, public domain, https://www.naturalearthdata.com/. Generalized coastlines are not administrative boundaries.
- latest/: written by the update scheduler; archive fallback exists as bundled provenance.
- Each search is capped at 16 returned items per bounding box, with possible pagination; no exhaustive coverage.
- Source product rights and download restrictions remain with their respective providers. Satellite products themselves are not redistributed.
