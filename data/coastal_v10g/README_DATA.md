# COASTAL-V1.0G data

- `archive/`: bundled, validated provider snapshots with source metadata and checksums. These are dated scientific data, not live observations of today's conditions.
- `latest/`: created by the updater. Validated newer snapshots take precedence over the archive. Failed acquisition preserves prior data.
- `salinity_template.csv`: format for authorized user-supplied practical salinity (not observations bundled with this package).
- `refresh_status.json` inside each snapshot directory reports acquisition results. The failed SMAP date-validation check is deliberately not replaced with synthetic salinity.

The regional and global grids overlap; never add their counts to estimate ocean coverage. Coordinates represent point samples, not full-resolution assimilated fields. Dates and source type are displayed in the app. Historical SST and WOA normals are not refreshed on every run.
