"use strict";
window.EarthControls = {
  layers:{wind:"10 m winds",wave:"Significant wave height",temperature:"Air temperature",pm25:"PM2.5",pm10:"PM10",ocean_speed:"Ocean currents",rainfall:"Precipitation rate",clouds:"Cloud cover",pressure:"Sea-level pressure",ozone_column:"Total-column ozone",co_column:"Total-column carbon monoxide",no2_column:"Total-column nitrogen dioxide",so2_column:"Total-column sulphur dioxide",aod550:"Aerosol optical depth (550 nm)",ocean_sst:"Near-surface ocean temperature",ocean_sss:"Near-surface ocean salinity",ocean_u:"Eastward ocean current",ocean_v:"Northward ocean current",ocean_ssh:"Sea surface height",ocean_mld:"Mixed-layer thickness",ocean_ice:"Sea ice concentration",ocean_thetao_10m:"Ocean temperature near 10 m",ocean_thetao_50m:"Ocean temperature near 50 m",ocean_thetao_100m:"Ocean temperature near 100 m",ocean_thetao_200m:"Ocean temperature near 200 m",ocean_so_10m:"Ocean salinity near 10 m",ocean_so_50m:"Ocean salinity near 50 m",ocean_so_100m:"Ocean salinity near 100 m",ocean_so_200m:"Ocean salinity near 200 m",hydro_precip_rate:"Precipitation rate",hydro_total_precip:"Accumulated precipitation",hydro_soil_moisture:"Soil moisture",hydro_runoff:"Surface runoff",hydro_discharge:"River discharge",hydro_flood_fraction:"Inundation fraction",hydro_snow_cover:"Snow cover",hydro_swe:"Snow water equivalent",hydro_et:"Evapotranspiration",hydro_drought_z:"Precipitation anomaly z score",hydro_groundwater_anomaly:"Groundwater anomaly"},
  init(update,reload){
    const el=id=>document.getElementById(id),layer=el("layer");
    for(const [key,label] of Object.entries(this.layers)){const o=document.createElement("option");o.value=key;o.textContent=label;layer.append(o);}
    for(const id of ["layer","projection","meridian"])el(id).addEventListener("input",()=>{el("longitude").textContent=el("meridian").value+"°";update();});
    el("pause").addEventListener("click",()=>{this.paused=!this.paused;el("pause").textContent=this.paused?"Resume particles":"Pause particles";update();});
    el("reload").addEventListener("click",reload);
  },paused:false,
  values(){return {layer:document.getElementById("layer").value,mode:document.getElementById("projection").value,center:Number(document.getElementById("meridian").value)};}
};
