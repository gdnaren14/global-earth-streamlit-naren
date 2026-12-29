"""Global Earth Digital Twin — grouped, automatic Streamlit navigation."""

from collections import Counter
from pathlib import Path
import re
import streamlit as st

st.set_page_config(
    page_title="Global Earth Digital Twin",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE = Path(__file__).resolve().parent
PAGES = BASE / "pages"

GLO_GROUP = "Glacial Lake Observatory (GLO)"
PRECURSOR_GROUP = "Natural Calamity Precursor & Warning Monitoring"
EQSAT_GROUP = "Earthquake Satellite & GNSS Monitoring"
LIVE_EQ_GROUP = "Live Earthquake Event Monitoring"
GLACIER_GROUP = "Himalayan & High Mountain Asia Glacier Inventory"
GLACIER_LIVE_GROUP = "Global & Himalayan Glacier Monitoring"
SEISMIC_GROUP = "Earthquake & Seismic Monitoring"
COASTAL_GROUP = "Coastline & Coastal Monitoring"
COASTAL_IDS = set(range(370, 608))
INDIA_S_GROUP = "Indian Coastal States & Island Territories"
OCEAN_R_GROUP = "Indian Ocean Dynamic Weather & Circulation"
OCEAN_Q_GROUP = "Indian Ocean, Bay of Bengal & Arabian Sea"
CRYO_Q_GROUP = "Mountain Cryosphere & Snow Monitoring"

# ---------------------------------------------
# Scientific application groups
# ---------------------------------------------

GROUP_ORDER = [
    GLO_GROUP,
    PRECURSOR_GROUP,
    LIVE_EQ_GROUP,
    EQSAT_GROUP,
    GLACIER_LIVE_GROUP,
    GLACIER_GROUP,
    INDIA_S_GROUP,
    OCEAN_R_GROUP,
    OCEAN_Q_GROUP,
    CRYO_Q_GROUP,
    COASTAL_GROUP,
    SEISMIC_GROUP,
    "Scientific Applications",
    "Live Weather & Atmosphere",
    "Rainfall, Monsoon & Hydrology",
    "Cyclones, Storms & Landfall",
    "Ocean & Marine",
    "Air Quality & Atmospheric Composition",
    "Forecasts & Historical Timelines",
    "Satellite & Earth Observation",
    "Geophysics & Natural Hazards",
    "Google Earth Pro",
    "Space Radiation",
    "NASA RadLab",
    "NASA OMNI Space Weather",
    "Other Scientific Applications",
]

EXPECTED = (
    "966_GLO_Himalayan_River_Network.py",
    "967_GLO_River_Reach_Topology.py",
    "968_GLO_Glacier_Lake_Terrain_Connectivity.py",
    "969_GLO_Local_DSM_Catchment.py",
    "970_GLO_SWOT_Relative_Storage.py",
    "971_GLO_Historical_GLOF_Hydrograph.py",
    "972_GLO_Hypothetical_Release_Hydrograph.py",
    "973_GLO_Conceptual_River_Flow_Routing.py",
    "974_GLO_Synthetic_Terrain_Water_Connectivity.py",
    "975_GLO_Mapped_Infrastructure_River_Proximity.py",
    "976_GLO_Hydrological_Gauge_Import.py",
    "977_GLO_SWOT_RiverSP_Discharge_Import.py",
    "978_GLO_GloFAS_Modeled_River_Discharge.py",
    "979_GLO_Historical_Multi_Hazard_Association.py",
    "980_GLO_Integrated_Himalayan_Hydrology.py",

    "936_Sentinel_1_SAR_Water_Boundary_Monitoring.py",
    "937_Sentinel_2_Optical_Water_Boundary_Monitoring.py",
    "938_Landsat_Historical_Lake_Expansion.py",
    "939_Multi_Sensor_Lake_Area_Comparison.py",
    "940_Glacier_Terminus_Movement.py",
    "941_Glacier_Surface_Velocity.py",
    "942_GLO_Glacier_Elevation_Change.py",
    "943_Glacier_Mass_Balance_Observations.py",
    "944_Satellite_Snow_Cover_Timeline.py",
    "945_NASA_GPM_IMERG_Rainfall_Pixels.py",
    "946_Regional_Temperature_Anomalies.py",
    "947_Seismic_Events_Near_Glaciers.py",
    "948_Field_Station_Hydrological_Integration.py",
    "949_Observation_Uncertainty_Research.py",
    "950_Integrated_Himalayan_Multi_Sensor_Observatory.py",
    "951_GLO_Automated_Lake_Area_Review.py",
    "952_GLO_Water_Level_Trend_Review.py",
    "953_GLO_Moraine_DSM_Geometry.py",
    "954_GLO_Historical_Expansion_Series.py",
    "955_GLO_Glacier_LOS_Deformation_Import.py",
    "956_GLO_Avalanche_Terrain_Band_Research.py",
    "957_GLO_NASA_COOLR_Landslide_Reports.py",
    "958_GLO_Glacier_Ice_Velocity_Anomalies.py",
    "959_GLO_Rainfall_Exceedance_Review.py",
    "960_GLO_Temperature_Index_Snowmelt.py",
    "961_GLO_Downstream_Reach_Connectivity.py",
    "962_GLO_Historical_Event_Proximity.py",
    "963_GLO_Multi_Sensor_Review_Queue.py",
    "964_GLO_Official_Advisory_Review.py",
    "965_GLO_Integrated_Glacier_Observatory.py",

    "921_Glacial_Lake_Water_Level_Monitoring.py",
    "922_NASA_SWOT_Lake_Altimetry.py",
    "923_ICESat_2_Elevation_Monitoring.py",
    "924_Lake_Volume_Estimation.py",
    "925_Moraine_Dam_Terrain_Analysis.py",
    "926_Glacier_Lake_Connectivity.py",
    "927_Himalayan_Snowmelt_Monitoring.py",
    "928_Rainfall_and_Glacier_Lake_Correlation.py",
    "929_Upstream_Catchment_Analysis.py",
    "930_Downstream_River_Network_Mapping.py",
    "931_Historical_GLOF_Event_Database.py",
    "932_Hypothetical_Dam_Breach_Simulation.py",
    "933_Downstream_Exposure_Research.py",
    "934_Multi_Satellite_Observation_Dashboard.py",
    "935_Integrated_Himalayan_Hydrology_Observatory.py",

    "906_Nepal_Glacial_Lake_Surveillance.py",
    "907_Ladakh_Glacial_Lake_Monitoring.py",
    "908_Jammu_Kashmir_Glacial_Lakes.py",
    "909_Himachal_Pradesh_Glacial_Lakes.py",
    "910_Uttarakhand_Glacial_Lakes.py",
    "911_Sikkim_Glacial_Lakes.py",
    "912_Arunachal_Pradesh_Glacial_Lakes.py",
    "913_Tibet_Glacial_Lake_Monitoring.py",
    "914_Bhutan_Glacial_Lake_Monitoring.py",
    "915_Karakoram_Glacial_Lake_Monitoring.py",
    "916_Hindu_Kush_Glacial_Lake_Monitoring.py",
    "917_Multi_Region_Sentinel_Acquisition_Scheduler.py",
    "918_Regional_Lake_Change_Comparison.py",
    "919_Transboundary_Glacial_Lake_Dashboard.py",
    "920_Integrated_Himalayan_Google_Earth_Observatory.py",

    "891_Automated_Sentinel_1_SAR_Imagery_Processing.py",
    "892_Sentinel_2_NDWI_Water_Detection.py",
    "893_MNDWI_Lake_Boundary_Extraction.py",
    "894_Cloud_Snow_and_Ice_Masking.py",
    "895_Recent_Satellite_Lake_Area_Measurement.py",
    "896_Historical_Shoreline_Comparison.py",
    "897_Lake_Expansion_Rate_Monitoring.py",
    "898_Glacier_Terminus_Retreat_Analysis.py",
    "899_Moraine_Dam_Terrain_Assessment.py",
    "900_Rainfall_and_Snowmelt_Correlation.py",
    "901_Avalanche_and_Landslide_Observations.py",
    "902_Downstream_River_Network_Analysis.py",
    "903_Settlement_and_Infrastructure_Proximity.py",
    "904_Integrated_Scientific_Monitoring_Dashboard.py",
    "905_Dynamic_Google_Earth_Surveillance_Overlays.py",

    "876_Complete_Sentinel_1_Lake_Inventory.py",
    "877_Complete_Sentinel_2_Lake_Inventory.py",
    "878_Multi_Sensor_Lake_Polygon_Comparison.py",
    "879_Annual_Lake_Expansion_Animation.py",
    "880_Lake_Specific_Area_Time_Series.py",
    "881_River_Basin_Lake_Statistics.py",
    "882_Lake_Elevation_Analysis.py",
    "883_SWOT_Water_Level_Integration.py",
    "884_Historical_GLOF_Catalogue.py",
    "885_Lake_Bathymetry_Visualization.py",
    "886_Downstream_Terrain_Research.py",
    "887_Sentinel_Acquisition_Catalogue.py",
    "888_Automated_Dataset_Version_Checking.py",
    "889_Google_Earth_Annual_Lake_Animation.py",
    "890_Integrated_Himalayan_Glacial_Lake_Observatory.py",

    "846_Official_Global_Disaster_Alert_Map.py",
    "847_India_IMD_Warning_Integration.py",
    "848_Karnataka_District_Rainfall_Warning_Explorer.py",
    "849_Extreme_Rainfall_Ensemble_Verification.py",
    "850_River_Flood_Forecast_Monitoring.py",
    "851_Reservoir_and_Dam_Condition_Monitoring.py",
    "852_Himalayan_Glacial_Lake_Monitoring.py",
    "853_Satellite_Based_Landslide_Observations.py",
    "854_Earthquake_Early_Warning_Systems_Integration.py",
    "855_Tsunami_Bulletin_Monitoring.py",
    "856_Indian_Ocean_Cyclone_Warning_Integration.py",
    "857_Arabian_Sea_Storm_Monitoring.py",
    "858_Bay_of_Bengal_Storm_Monitoring.py",
    "859_Historical_Warning_Accuracy_Verification.py",
    "861_Official_Warning_Lifecycle_Monitoring.py",
    "862_Historical_Warning_Timeline.py",
    "863_Warning_Expiration_and_Cancellation_Tracking.py",
    "864_Karnataka_District_Geographic_Warning_Intersection.py",
    "865_Chikkamagaluru_Regional_Monitoring.py",
    "866_Hassan_and_Sakleshpur_Regional_Monitoring.py",
    "867_Western_Ghats_Extreme_Rainfall_Monitoring.py",
    "868_Landslide_Susceptibility_Analysis.py",
    "869_Himalayan_Glacial_Lake_Change_Monitoring.py",
    "870_Glacial_Lake_Outburst_Flood_Research.py",
    "871_River_Flood_Ensemble_Analysis.py",
    "872_Cyclone_Forecast_Uncertainty.py",
    "873_Tsunami_Bulletin_Timeline.py",
    "874_Scientific_Warning_Delivery_Reliability.py",
    "875_Integrated_Regional_Multi_Hazard_Dashboard.py",
    "860_Integrated_Natural_Calamity_Warning_Dashboard.py",

    "831_Global_Historical_Disaster_Catalogue.py",
    "832_Atmospheric_Anomaly_Detection.py",
    "833_Ocean_Temperature_Anomaly_Time_Series.py",
    "834_Atmospheric_Pressure_Anomaly_Monitoring.py",
    "835_Extreme_Precipitation_Probability.py",
    "836_Regional_Soil_Saturation_Monitoring.py",
    "837_Seismic_Swarm_Research.py",
    "838_GNSS_Deformation_Anomaly_Research.py",
    "839_Multi_Satellite_Observation_Correlation.py",
    "840_Historical_Disaster_Sequence_Analysis.py",
    "841_Scientific_Indicator_Threshold_Validation.py",
    "842_False_Positive_and_False_Negative_Analysis.py",
    "843_Karnataka_District_Wise_Monitoring.py",
    "844_Himalayan_Multi_Hazard_Monitoring.py",
    "845_Integrated_Precursor_Evidence_Dashboard.py",

    "806_Global_Atmospheric_Precursor_Monitoring.py",
    "807_Cyclone_Formation_Monitoring.py",
    "808_Extreme_Rainfall_Precursors.py",
    "809_Cloudburst_Research_Monitoring.py",
    "810_Global_Lightning_Monitoring.py",
    "811_Seismic_Activity_Monitoring.py",
    "812_Crustal_Deformation_Monitoring.py",
    "813_Volcanic_Unrest_Monitoring.py",
    "814_Landslide_Susceptibility.py",
    "815_Soil_Moisture_Anomalies.py",
    "816_Tsunami_Warning_Integration.py",
    "817_Storm_Surge_Monitoring.py",
    "818_Ocean_Temperature_Anomalies.py",
    "819_Himalayan_Glacier_Instability.py",
    "820_GLOF_Research_Monitoring.py",
    "821_Avalanche_Conditions.py",
    "822_River_Flood_Forecasting.py",
    "823_Reservoir_Condition_Monitoring.py",
    "824_Forest_Fire_Weather.py",
    "825_Heatwave_and_Cold_Wave.py",
    "826_Global_Drought_Monitoring.py",
    "827_Solar_Storm_Monitoring.py",
    "828_Historical_Precursor_Correlation.py",
    "829_Official_Disaster_Warning_Aggregation.py",
    "830_Integrated_Multi_Hazard_Digital_Twin.py",

    "710_Global_Glacier_Inventory.py",
    "711_Himalayan_Glacier_Inventory_Monitor.py",
    "712_Indian_Himalayan_State_Glaciers.py",
    "713_Global_Glacier_Mass_Change.py",
    "714_Himalayan_Annual_Mass_Change.py",
    "715_Glacier_Optical_Radar_Acquisitions.py",
    "716_ICESat2_Glacier_Altimetry.py",
    "717_Glacier_Snow_Cover_Acquisitions.py",
    "718_ITS_LIVE_Glacier_Velocity.py",
    "719_Glacier_Outline_and_Lake_Change.py",
    "720_Glacier_Elevation_Change.py",
    "721_Glacier_Monitoring_Data_Status.py",
    "722_Sentinel2_Glacier_Boundary_Candidates.py",
    "723_Landsat_Glacier_Retreat_Comparison.py",
    "724_Glacier_NDSI_Snow_Mapping.py",
    "725_Himalayan_Snowline_Elevation.py",
    "726_Glacier_Accumulation_Ablation_Proxy.py",
    "727_Glacier_Velocity_RGI_Mask.py",
    "728_ICESat2_ATL06_Elevation.py",
    "729_ICESat2_Glacier_Elevation_Change.py",
    "730_HMA_Glacial_Lake_Inventory.py",
    "731_Glacial_Lake_Growth_Analysis.py",
    "732_Glacial_Lake_Outburst_Research_Screening.py",
    "733_Glacier_Advanced_Data_Status.py",
    "734_Himalayan_Glacial_Lake_Satellite_Monitor.py",
    "735_Sentinel1_SAR_Lake_Mapping.py",
    "736_Sentinel2_Lake_Boundary_Candidates.py",
    "737_Glacial_Lake_Water_Level.py",
    "738_Lake_Storage_Volume_Scenario.py",
    "739_Moraine_Dammed_Lake_Evidence.py",
    "740_GLOF_Hypothetical_Hydrograph.py",
    "741_Himalayan_Local_Catchment.py",
    "742_Himalayan_Snowmelt_Runoff.py",
    "743_Himalayan_River_Discharge.py",
    "744_Hydrological_Scenario_Sensitivity.py",
    "745_Integrated_Himalayan_Cryosphere.py",
    "746_Indus_Basin_Glacier_Water_Resources.py",
    "747_Ganga_Basin_Glacier_Water_Resources.py",
    "748_Brahmaputra_Basin_Glacier_Water_Resources.py",
    "749_Sutlej_Basin_Hydrology.py",
    "750_Chenab_and_Jhelum_Basins.py",
    "751_Yamuna_Basin_Hydrology.py",
    "752_Nepal_Himalayan_River_Basins.py",
    "753_Tibetan_Plateau_Drainage.py",
    "754_Bhutan_Glacier_Fed_Rivers.py",
    "755_Himalayan_Snow_Water_Equivalent.py",
    "756_Satellite_Precipitation_and_Runoff_Integration.py",
    "757_Integrated_Himalayan_Water_Resources.py",
    "758_Global_Glacier_Mass_Balance.py",
    "759_Himalayan_Glacier_Mass_Balance_Analysis.py",
    "760_Glacier_Ice_Thickness.py",
    "761_Glacier_Ice_Volume.py",
    "762_Glacier_Surface_Elevation_Change.py",
    "763_ICESat2_Elevation_Time_Series.py",
    "764_CryoSat2_Elevation_Monitoring.py",
    "765_Glacier_Equilibrium_Line_Altitude.py",
    "766_Glacier_Accumulation_Monitor.py",
    "767_Glacier_Ablation_Monitor.py",
    "768_Glacier_Climate_Sensitivity.py",
    "769_Integrated_Glacier_Climate_Change.py",
    "770_Global_Glacier_Retreat_Monitoring.py",
    "771_Himalayan_Terminus_Displacement.py",
    "772_Sentinel2_Glacier_Boundary_Mapping.py",
    "773_Landsat_Historical_Glacier_Comparison.py",
    "774_Glacier_Snowline_Detection.py",
    "775_Debris_Covered_Glacier_Monitoring.py",
    "776_Global_Glacial_Lake_Inventory.py",
    "777_Himalayan_Glacial_Lake_Expansion.py",
    "778_Moraine_Dammed_Lake_Monitoring.py",
    "779_GLOF_Susceptibility_Research_Screening.py",
    "780_Downstream_Terrain_and_Exposure_Mapping.py",
    "781_Integrated_Glacier_and_Lake_Monitoring.py",
    "782_Glacier_Surface_Velocity_Time_Series.py",
    "783_Glacier_Acceleration_Monitoring.py",
    "784_Glacier_Surging_Research_Screening.py",
    "785_Satellite_Lake_Water_Levels.py",
    "786_Glacial_Lake_Volume_Estimation.py",
    "787_Sentinel1_Radar_Change_Analysis.py",
    "788_Glacier_Surface_Deformation_Proxies.py",
    "789_Historical_GLOF_Catalogue_Validation.py",
    "790_Landslide_Glacial_Lake_Interaction.py",
    "791_Automated_Satellite_Image_Processing.py",
    "792_Observation_Quality_and_Uncertainty.py",
    "793_Integrated_Himalayan_Cryosphere_Digital_Twin.py",

    "682_Sentinel1_Product_Discovery.py",
    "683_NISAR_Product_Discovery.py",
    "684_LiCSAR_Frame_Selection.py",
    "685_Satellite_Download_Manager.py",
    "686_Satellite_Acquisition_Scheduling.py",
    "687_Regional_Deformation_Queue.py",
    "688_Karnataka_Satellite_Monitoring.py",
    "689_Himalayan_Satellite_Monitoring.py",
    "690_Global_Deformation_Event_Archive.py",
    "691_GNSS_InSAR_Fusion.py",
    "692_Deformation_Change_Screening.py",
    "693_Satellite_Monitoring_Data_Status.py",

    "670_Persistent_Scatterer_InSAR.py",
    "671_Small_Baseline_Subset_InSAR.py",
    "672_MintPy_Time_Series.py",
    "673_LiCSAR_LiCSBAS_Integration.py",
    "674_Long_Term_LOS_Velocity.py",
    "675_Himalayan_Tectonic_Deformation.py",
    "676_Western_Ghats_Deformation.py",
    "677_Mining_Ground_Subsidence_Research.py",
    "678_Reservoir_Seismicity_Research.py",
    "679_Post_Seismic_Deformation.py",
    "680_Global_Displacement_Archive.py",
    "681_Integrated_Geodetic_Digital_Twin.py",

    "658_ESA_SNAP_Processing.py",
    "659_SAR_Image_Registration.py",
    "660_Interferogram_Coherence.py",
    "661_Topographic_Phase_Correction.py",
    "662_Interferometric_Phase_Unwrapping.py",
    "663_Atmospheric_Phase_Correction.py",
    "664_NISAR_Ionospheric_Correction.py",
    "665_Ascending_Descending_Displacement.py",
    "666_GNSS_InSAR_Comparison.py",
    "667_Three_Dimensional_Ground_Displacement.py",
    "668_Karnataka_Historical_Deformation.py",
    "669_Post_Earthquake_Satellite_Queue.py",

    "646_Earthdata_Authentication.py",
    "647_Sentinel1_Product_Acquisition.py",
    "648_NISAR_Interferogram_Acquisition.py",
    "649_InSAR_Phase_Visualization.py",
    "650_InSAR_Coherence_Quality.py",
    "651_InSAR_LOS_Displacement.py",
    "652_Bhoonidhi_Product_Integration.py",
    "653_GNSS_Station_Displacement.py",
    "654_Karnataka_Deformation_Monitoring.py",
    "655_Peru_Deformation_Monitoring.py",
    "656_Pre_Post_Optical_Comparison.py",
    "657_Google_Earth_Deformation_Overlays.py",

    "640_Earthquake_Satellite_Monitor.py",
    "641_Satellite_SAR_Catalogue.py",
    "642_Satellite_Optical_Imagery_Catalogue.py",
    "643_Satellite_InSAR_Product_Catalogue.py",
    "644_Satellite_Earthquake_Data_Status.py",
    "645_Earthquake_Satellite_GNSS_Registry.py",
    "01_Atmospheric_Circulation.py",
    "02_Astronomical_Models.py",
    "03_Earth_Rotation.py",
    "04_Earth_Orbit.py",
    "05_Solar_Radiation.py",
    "06_Lunar_Orbit.py",
    "19_Google_Earth_Pro.py",
    "21_Atmospheric_Circulation_Plotly.py",
    "22_Live_Global_Earth.py",
    "23_Live_Wind.py",
    "24_Live_Waves.py",
    "25_Live_Temperature.py",
    "29_Live_Ocean.py",
    "30_Live_Rainfall.py",
    "31_Live_Clouds.py",
    "32_Live_Pressure.py",
    "61_Global_Precipitation.py",
    "62_Accumulated_Rainfall.py",
    "74_Satellite_Global_Earth.py",
    "84_Satellite_Cyclone.py",
    "89_Satellite_Orbit.py",
    "90_Satellite_Data_Status.py",
    "107_Global_Wind_Circulation.py",
    "109_Global_Monsoon_Monitor.py",
    "113_Global_Rainfall_Monitor.py",
    "126_Global_Storm_Cyclone_Monitor.py",
    "129_Global_Satellite_Clouds_and_Water_Vapour.py",
    "136_Live_Space_Radiation.py",
    "138_Solar_Proton_Flux.py",
    "139_Solar_Electron_Flux.py",
    "144_Space_Radiation_Data_Status.py",
    "145_NASA_RadLab.py",
    "146_RadLab_ISS_Telemetry.py",
    "147_RadLab_Deep_Space.py",
    "148_RadLab_Data_Status.py",
    "149_NASA_OMNI.py",
    "150_OMNI_Solar_Wind.py",
    "151_OMNI_Magnetic_Field.py",
    "152_OMNI_Plasma.py",
    "153_OMNI_Geomagnetic_Indices.py",
    "154_OMNI_Data_Status.py",
)

# V1.0I (250–261) was not released in the cumulative V1.0L package.

EXPECTED_SEISMIC_IDS = (
    set(range(157, 250)) |
    set(range(262, 292)) |
    set(range(310, 370))
)

QUICK_IDS = (
    157, 158, 159, 160, 161,
    201, 262, 271, 272, 274,
    279, 280, 281,
    282, 283, 284, 285, 286,
    287, 288, 289, 290, 291,
    *range(310, 370)
)

SEISMIC_ASSETS = (
    "live_engine/tectonic_v10c/ui.py",
    "data/tectonic_v10c/templates/gnss.csv",
    "google_earth/tectonic_v10c/deformation_reference.kmz",
    "live_engine/tectonic_v10b/ui.py",
    "data/tectonic_v10b/templates/authorized_events.csv",
    "google_earth/tectonic_v10b/live_timeline_network.kml",
    "data/tectonic_v10a/regions.json",
    "data/tectonic_v10a/districts.json",
    "live_engine/tectonic_v10a/ui.py",
    "google_earth/tectonic_v10a/india_tectonic_atlas.kmz",
    "data/seismic/assets/PB2002_boundaries.geojson",
    "data/seismic/assets/PB2002_ATTRIBUTION.md",
    "data/seismic/assets/PB2002_LICENSE.md",
    "data/seismic/assets/intraplate_cross_section.png",
    "data/seismic/assets/south_asia_plate_boundaries.png",
    "data/seismic/assets/tectonic_context.png",
    "live_engine/seismic_v10a/ui.py",
    "live_engine/seismic_v10j/ui.py",
    "live_engine/seismic_v10k/ui.py",
    "data/seismic_v10j/fixtures/reports.json",
    "data/seismic_v10k/latest/usgs_snapshot.json",
    "live_engine/seismic_v10l/__init__.py",
    "live_engine/seismic_v10l/terrain.py",
    "live_engine/seismic_v10l/research.py",
    "live_engine/seismic_v10l/graphics.py",
    "live_engine/seismic_v10l/kml.py",
    "live_engine/seismic_v10l/ui.py",
    "data/seismic_v10l/fixtures/etopo_2022_region.csv",
    "data/seismic_v10l/fixtures/terrain_provenance.json",
    "data/seismic_v10l/fixtures/synthetic_gnss_enu.csv",
    "google_earth/seismic_v10l/terrain_overlay.kmz",
    "google_earth/seismic_v10l/regional_historical_depths.kml",
    "live_engine/seismic_mining/__init__.py",
    "live_engine/seismic_mining/records.py",
    "live_engine/seismic_mining/signals.py",
    "live_engine/seismic_mining/review.py",
    "live_engine/seismic_mining/graphics.py",
    "live_engine/seismic_mining/exports.py",
    "live_engine/seismic_mining/ui.py",
    "data/seismic_mining/fixtures/mining_activity_template.csv",
    "google_earth/seismic_mining/mining_evidence_review.kmz",
    "live_engine/seismic_mining_v10b/evidence.py",
    "live_engine/seismic_mining_v10b/response.py",
    "live_engine/seismic_mining_v10b/ui.py",
    "live_engine/seismic_mining_v10b/exports.py",
    "data/seismic_mining_v10b/fixtures/manifest_template.json",
    "data/seismic_mining_v10b/fixtures/source_report_template.json",
    "data/seismic_mining_v10b/fixtures/data_request_checklist.txt",
    "google_earth/seismic_mining_v10b/regional_evidence_overview.kmz",
)


# ---------------------------------------------
# Page identification
# ---------------------------------------------

def page_number(path):

    match = re.match(
        r"^(\d+)[_ .-]",
        path.stem
    )

    return int(match.group(1)) if match else 99999


def page_name(path):

    return re.sub(
        r"^\d+[_ .-]+",
        "",
        path.stem
    )


# ---------------------------------------------
# Category selection
# ---------------------------------------------

def category(path):

    n = page_number(path)

    s = page_name(path).lower().replace("-", "_")

    if 876 <= n <= 980:
        return GLO_GROUP
    if 806 <= n <= 875:
        return PRECURSOR_GROUP
    if 710 <= n <= 793:
        return GLACIER_LIVE_GROUP
    if 640 <= n <= 693:
        return EQSAT_GROUP
    if 620 <= n <= 622:
        return LIVE_EQ_GROUP
    if 623 <= n <= 625:
        return GLACIER_GROUP

    # Dedicated regional groups take precedence over generic coastal pages.
    if 596 <= n <= 607:
        return INDIA_S_GROUP
    if 584 <= n <= 595:
        return OCEAN_R_GROUP
    if 581 <= n <= 583:
        return OCEAN_Q_GROUP
    if 569 <= n <= 580:
        return CRYO_Q_GROUP
    # Dedicated coastal pages are registered before generic keyword categories.
    if n in COASTAL_IDS:
        return COASTAL_GROUP

    # Earthquake monitoring takes precedence.

    if 157 <= n <= 291 or 310 <= n <= 369 or any(
        x in s for x in (
            "earthquake",
            "seismic",
            "seismometer",
            "seismogram",
            "tectonic",
            "western_ghats",
            "dharwar_craton",
            "crustal_depth",
            "geological_digital_twin",
            "gnss_displacement",
            "mining_",
            "quarry_activity",
        )
    ):
        return SEISMIC_GROUP

    if "omni" in s:
        return "NASA OMNI Space Weather"

    if "radlab" in s:
        return "NASA RadLab"

    if 136 <= n <= 144 or any(
        x in s for x in (
            "space_radiation",
            "solar_proton",
            "solar_electron",
            "radiation_belt",
            "cosmic_ray",
            "south_atlantic_anomaly",
        )
    ):
        return "Space Radiation"

    if "google_earth" in s:
        return "Google Earth Pro"

    if "landfall" in s:
        return "Cyclones, Storms & Landfall"

    if 74 <= n <= 90 or any(
        x in s for x in (
            "satellite",
            "sentinel",
            "modis",
            "viirs",
            "landsat",
        )
    ):
        return "Satellite & Earth Observation"

    if 60 <= n <= 73 or any(
        x in s for x in (
            "rainfall",
            "precipitation",
            "monsoon",
            "hydrolog",
            "flood",
            "river",
            "drought",
            "runoff",
            "soil_moisture",
            "groundwater",
            "evapotranspiration",
        )
    ):
        return "Rainfall, Monsoon & Hydrology"

    if any(
        x in s for x in (
            "cyclone",
            "storm",
            "hurricane",
            "typhoon"
        )
    ):
        return "Cyclones, Storms & Landfall"

    if 53 <= n <= 59 or any(
        x in s for x in (
            "timeline",
            "playback"
        )
    ):
        return "Forecasts & Historical Timelines"

    if 26 <= n <= 28 or 34 <= n <= 40 or any(
        x in s for x in (
            "air_quality",
            "pm25",
            "pm10",
            "aerosol",
            "atmospheric_composition",
        )
    ):
        return "Air Quality & Atmospheric Composition"

    if 41 <= n <= 52 or n in (24, 29) or any(
        x in s for x in (
            "ocean",
            "marine",
            "wave",
            "swell",
            "salinity",
            "sea_surface",
        )
    ):
        return "Ocean & Marine"

    if 91 <= n <= 106 or any(
        x in s for x in (
            "volcano",
            "tsunami",
            "geomagnetic",
            "magnetic_field",
            "geophys",
            "ionospheric",
        )
    ):
        return "Geophysics & Natural Hazards"

    if n <= 21 or any(
        x in s for x in (
            "astronom",
            "earth_rotation",
            "earth_orbit",
            "lunar_orbit",
        )
    ):
        return "Scientific Applications"

    if 22 <= n <= 33 or any(
        x in s for x in (
            "wind",
            "weather",
            "atmospher",
            "temperature",
            "cloud",
            "pressure",
        )
    ):
        return "Live Weather & Atmosphere"

    return "Other Scientific Applications"


# ---------------------------------------------
# Discover valid Python pages
# ---------------------------------------------

def discover_pages():

    available = []
    skipped = []

    for path in sorted(
        PAGES.glob("*.py"),
        key=lambda p: (
            page_number(p),
            p.name.casefold(),
            p.name
        ),
    ):

        if (
            path.name.startswith(("_", ".", "test_"))
            or not path.is_file()
        ):
            continue

        try:

            source = path.read_bytes()

            if not source.strip():
                raise ValueError("Empty file")

            compile(source, str(path), "exec")

            available.append(path)

        except (OSError, ValueError, SyntaxError) as exc:

            skipped.append(
                (path.name, str(exc))
            )

    return available, skipped


# ---------------------------------------------
# Build navigation catalogue
# ---------------------------------------------

def build_catalog(paths):

    labels = [
        page_name(p).replace("_", " ").strip()
        or p.stem
        for p in paths
    ]

    label_counts = Counter(
        label.casefold()
        for label in labels
    )

    used_routes = {"home", "seismic_setup_status"}

    entries = []

    for path, label in zip(paths, labels):

        route = re.sub(
            r"[^A-Za-z0-9_-]+",
            "_",
            page_name(path)
        ).strip("_-") or "page"

        candidate = route
        suffix = 2

        while candidate.casefold() in used_routes:

            candidate = f"{route}_{suffix}"

            suffix += 1

        used_routes.add(candidate.casefold())

        if label_counts[label.casefold()] > 1:

            label = f"{label} ({path.stem})"

        entries.append({

            "file": path.name,

            "number": page_number(path),

            "title": label,

            "group": category(path),

            "page": st.Page(
                path.relative_to(BASE).as_posix(),
                title=label,
                url_path=candidate,
            ),

        })

    return entries


# ---------------------------------------------
# Home page
# ---------------------------------------------

def home():

    st.title("🌍 Global Earth Digital Twin")

    st.write(
        "Scientific simulation and visualization · GLO-LIVE-V1.0G · PRECURSOR-LIVE-V1.0D"
    )

    st.success(
        "Streamlit application is running."
    )

    seismic = [
        e for e in CATALOG
        if e["group"] == SEISMIC_GROUP
    ]

    c1, c2 = st.columns(2)

    c1.metric(
        "Registered scientific pages",
        len(CATALOG)
    )

    c2.metric(
        "Registered seismic pages",
        len(seismic) + sum(e["group"] in (LIVE_EQ_GROUP, EQSAT_GROUP) for e in CATALOG)
    )

    # -----------------------------------------
    # Earthquake quick access
    # -----------------------------------------

    st.subheader(GLO_GROUP)
    glo = [e for e in CATALOG if e["group"] == GLO_GROUP]
    st.caption(f"{len(glo)} installed GLO modules • annual inventories, satellite surveillance and hydrology research")
    for entry in glo:
        st.page_link(entry["page"], label=entry["title"])

    st.subheader("Live earthquake events and Himalayan glacier inventory")
    for entry in CATALOG:
        if 620 <= entry["number"] <= 625:
            st.page_link(entry["page"], label=entry["title"])

    st.subheader(GLACIER_LIVE_GROUP)
    for entry in CATALOG:
        if entry["group"] == GLACIER_LIVE_GROUP:
            st.page_link(entry["page"], label=entry["title"])

    st.subheader(EQSAT_GROUP)
    for entry in CATALOG:
        if entry["group"] == EQSAT_GROUP:
            st.page_link(entry["page"], label=entry["title"])
    coast = [e for e in CATALOG if e["number"] in COASTAL_IDS]
    st.subheader(COASTAL_GROUP)
    st.caption(f"{len(coast)} installed coastal-program tools • shared Natural Earth coastline")
    for number in (607,606,605,604,603,602,601,600,599,598,597,596,595,594,593,592,591,590,589,588,587,586,585,584,583,582,581,580,579,578,577,576,575,574,573,572,571,570,569,568, 557, 558, 559, 560, 561, 562, 563, 564, 565, 566, 567, 556, 545, 546, 547, 548, 549, 550, 551, 552, 553, 554, 555, 544, 533, 534, 535, 536, 537, 538, 539, 540, 541, 542, 543, 532, 521, 522, 523, 524, 525, 526, 527, 528, 529, 530, 531, 520, 509, 510, 511, 512, 513, 514, 515, 516, 517, 518, 519, 508, 497, 498, 499, 500, 501, 502, 503, 504, 505, 506, 507, 460,449,450,451,452,453,454,455,456,457,458,459,448, 437, 438, 439, 440, 441, 442, 443, 444, 445, 446, 447, 436, 425, 426, 427, 428, 429, 430, 431, 432, 433, 434, 435, 424, 413, 414, 416, 417, 419, 420, 421, 422, 423, 412, 401, 403, 404, 406, 407, 408, 409, 410, 411, 400, 384, 370, 372, 379, 381, 386, 387):
        for entry in coast:
            if entry["number"] == number:
                st.page_link(entry["page"], label=entry["title"])
    with st.expander("Coastal package status"):
        absent = sorted(COASTAL_IDS - {e["number"] for e in coast})
        if absent:
            st.warning(f"Missing coastal page IDs: {absent}")
        else:
            st.success("All 238 coastal page scripts found.")
        for asset in ("data/coastal_v10a/coastlines.geojson",
                      "live_engine/coastal_v10a/ui.py",
                      "live_engine/coastal_v10b/ui.py",
                      "live_engine/coastal_v10c/ui.py",
                      "live_engine/coastal_v10d/ui.py",
                      "live_engine/coastal_v10e/ui.py",
                      "live_engine/coastal_v10f/ui.py",
                      "live_engine/coastal_v10g/ui.py",
                      "live_engine/coastal_v10h/ui.py",
                      "data/coastal_v10h/README_DATA.md",
                      "live_engine/coastal_v10i/ui.py",
                      "live_engine/coastal_v10j/ui.py",
                      "live_engine/coastal_v10s/ui.py",
                      "data/coastal_v10s/README_DATA.md",
                      "live_engine/coastal_v10r/ui.py",
                      "data/coastal_v10r/README_DATA.md",
                      "live_engine/coastal_v10q/ui.py",
                      "data/coastal_v10q/README_DATA.md",
                      "live_engine/coastal_v10p/ui.py",
                      "data/coastal_v10p/README_DATA.md",
                      "live_engine/coastal_v10o/ui.py",
                      "data/coastal_v10o/README_DATA.md",
                      "live_engine/coastal_v10n/ui.py",
                      "data/coastal_v10n/README_DATA.md",
                      "live_engine/coastal_v10m/ui.py",
                      "data/coastal_v10m/README_DATA.md",
                      "live_engine/coastal_v10l/ui.py",
                      "data/coastal_v10l/README_DATA.md",
                      "live_engine/coastal_v10k/ui.py",
                      "data/coastal_v10k/README_DATA.md",
                      "data/coastal_v10j/README_DATA.md",
                      "data/coastal_v10i/README_DATA.md",
                      "data/coastal_v10g/README_DATA.md",
                      "data/coastal_v10f/README_DATA.md",
                      "data/coastal_v10e/README_DATA.md",
                      "data/coastal_v10d/README_DATA.md",
                      "data/coastal_v10c/README_DATA.md",
                      "data/coastal_v10b/provenance.json",
                      "google_earth/coastal_v10a/coastline_atlas.kmz"):
            st.write(asset, "Available" if (BASE / asset).is_file() else "Missing")
        st.caption("Presence check only; live data and dependencies are not tested by navigation.")

    st.subheader(
        "Earthquake & Seismic Monitoring"
    )

    for entry in seismic:
        if entry["number"] == 369:
            st.page_link(entry["page"], label="Open TECTONIC-V1.0C Regional Deformation Monitor")
        elif entry["number"] == 359:
            st.page_link(entry["page"], label="Open TECTONIC-V1.0B Regional GIS Monitor")
        elif entry["number"] == 349:
            st.page_link(entry["page"], label="Open TECTONIC-V1.0A integrated live explorer")
        elif entry["number"] == 342:
            st.page_link(entry["page"], label="Open all Karnataka districts")

    if not seismic:

        st.warning(
            "No seismic scripts found. "
            "Upload the seismic pages and "
            "their matching live_engine "
            "and data folders."
        )

    else:

        st.caption(
            "Quick links to available "
            "regional earthquake applications, including the new tectonic atlas and live event explorer."
        )

        for number in QUICK_IDS:

            for entry in seismic:

                if entry["number"] == number:

                    st.page_link(
                        entry["page"],
                        label=entry["title"]
                    )

    st.caption(
        "A blank provider catalogue is not "
        "proof that no earthquakes occurred."
    )

    st.page_link(SETUP_PAGE, label="Seismic setup & data status")

    # -----------------------------------------
    # Search scientific applications
    # -----------------------------------------

    search = st.text_input(

        "Find an application",

        placeholder=(
            "Earthquake, Hassan, rainfall, "
            "satellite, wind, OMNI..."
        ),

    ).strip().casefold()

    st.subheader("Scientific applications")

    shown = 0

    for group in GROUP_ORDER:

        matches = [

            e for e in CATALOG

            if e["group"] == group

            and (
                not search

                or search in (
                    f"{e['title']} "
                    f"{e['file']} {group}"
                ).casefold()
            )

        ]

        if matches:

            shown += len(matches)

            with st.expander(

                f"{group} ({len(matches)})",

                expanded=bool(search)

            ):

                for entry in matches:

                    st.page_link(
                        entry["page"],
                        label=entry["title"]
                    )

    if shown == 0:

        st.info(
            "No registered page matches your search."
        )

    if not any(
        "landfall" in e["file"].casefold()
        for e in CATALOG
    ):

        st.info(
            "No dedicated Landfall page was "
            "discovered. Upload it if required."
        )

    # -----------------------------------------
    # Seismic installation diagnostics
    # -----------------------------------------

    with st.expander(
        "Seismic installation diagnostics"
    ):

        ids = {
            e["number"]
            for e in seismic
        }

        missing_ids = sorted(
            EXPECTED_SEISMIC_IDS - ids
        )

        st.write(
            "V1.0L + Mining V1.0B + TECTONIC-V1.0C expected seismic page numbers:",
            len(EXPECTED_SEISMIC_IDS)
        )

        st.write(
            "Missing expected seismic page numbers:",
            len(missing_ids)
        )

        if missing_ids:

            st.code(
                ", ".join(map(str, missing_ids)),
                language="text"
            )

        st.dataframe([

            {

                "File": name,

                "Status": "Available"

                if (
                    (BASE / name).is_file()
                    and
                    (BASE / name).stat().st_size > 0
                )

                else "Missing or empty",

            }

            for name in SEISMIC_ASSETS

        ], hide_index=True)

        st.caption(
            "Files are checked for presence only; "
            "this does not verify live observations."
        )

    # -----------------------------------------
    # Application diagnostics
    # -----------------------------------------

    with st.expander(
        "Application diagnostics"
    ):

        present = {
            e["file"]
            for e in CATALOG
        }

        missing = [
            name for name in EXPECTED
            if name not in present
        ]

        st.write(
            f"Valid pages: {len(CATALOG)}"
        )

        st.write(
            "Known optional/expected pages "
            f"not registered: {len(missing)}"
        )

        if missing:

            st.code(
                "\n".join(missing),
                language="text"
            )

        for name, reason in SKIPPED:

            st.warning(
                f"{name}: {reason}"
            )

        st.caption(
            "File and syntax checks do not "
            "verify dependencies, data providers, "
            "or individual page runtime behavior."
        )

    # -----------------------------------------
    # Scientific libraries
    # -----------------------------------------

    with st.expander(
        "Scientific libraries"
    ):

        for filename in (
            "earth_models.py",
            "lunar_models.py"
        ):

            path = BASE / filename

            if path.is_file():

                st.write(
                    f"{filename}: "
                    f"{path.stat().st_size} bytes"
                )

            else:

                st.warning(
                    f"Missing optional library: {filename}"
                )

    # -----------------------------------------
    # Google Earth Pro
    # -----------------------------------------

    st.subheader("Google Earth Pro")

    st.write(
        "Open the Google Earth Pro page "
        "to download available KML/KMZ files."
    )


# ---------------------------------------------
# Discover and register scientific pages
# ---------------------------------------------

def seismic_setup_status():
    st.title("Earthquake & Seismic Monitoring — setup & data status")
    present = {e["number"] for e in CATALOG if e["group"] == SEISMIC_GROUP}
    missing = sorted(EXPECTED_SEISMIC_IDS - present)
    st.metric("Registered seismic applications", len(present))
    st.metric("Expected seismic applications (released packages)", len(EXPECTED_SEISMIC_IDS))
    if missing:
        st.warning("Missing seismic page IDs: " + ", ".join(map(str, missing)))
        st.info("Extract the release ZIP and upload individual Python files directly into the repository root pages/ directory. Do not upload only the ZIP or a nested release folder.")
    else:
        st.success("All expected seismic page IDs are registered.")
    if not PAGES.is_dir():
        st.error("The root pages/ directory is missing.")
    for name, reason in SKIPPED:
        st.warning(f"Skipped {name}: {reason}")
    st.dataframe([{"File": name, "Status": "Available" if (BASE / name).is_file() and (BASE / name).stat().st_size else "Missing or empty"} for name in SEISMIC_ASSETS], hide_index=True)
    st.caption("Presence and syntax only; not a scientific or provider validation. Ensure Streamlit deploys main and the root app.py; reboot after committing.")
    st.markdown("[GitHub repository](https://github.com/gdnaren14/global-earth-streamlit-naren) · [Streamlit Community Cloud](https://share.streamlit.io/)")

VALID, SKIPPED = discover_pages()

CATALOG = build_catalog(VALID)
SETUP_PAGE = st.Page(seismic_setup_status, title="Seismic setup & data status", url_path="seismic_setup_status")

navigation_groups = {

    "Main": [

        st.Page(
            home,
            title="Home",
            icon="🏠",
            default=True
        )

    ]

}

for group in GROUP_ORDER:

    registered = [

        e["page"]

        for e in CATALOG

        if e["group"] == group

    ]

    if group == SEISMIC_GROUP:
        navigation_groups[group] = [SETUP_PAGE, *registered]
    elif registered:
        navigation_groups[group] = registered


# ---------------------------------------------
# Run Streamlit navigation
# ---------------------------------------------

navigation = st.navigation(
    navigation_groups,
    position="sidebar"
)

navigation.run()
