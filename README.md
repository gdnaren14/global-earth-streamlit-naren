# ND-V1.0A.3B
Python 3.10+, standard library only. Run python -m unittest -v.
Six standalone research modules. Point accepts timezone-aware timestamps, latitude/longitude, optional pressure in hPa and externally derived land mask boolean. IMD classification requires three-minute wind in knots. Crossing windows are candidates, not exact landfalls; no coastline dataset included. Lifetime is observed track span, not necessarily tropical-phase duration. No live IBTrACS validation or previous-release integration performed. Synthetic tests only. Not an operational warning system.
