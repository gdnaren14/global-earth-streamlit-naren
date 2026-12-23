"""Build reproducible authored geographic reference labels (not polygons)."""
import json
from pathlib import Path
D=Path(__file__).resolve().parents[1]/"data/tectonic_v10a"
rows=[
("Northwestern Himalaya","Jammu and Kashmir; Ladakh",34.1,75.0,"margin"),
("Western and Central Himalaya","Himachal Pradesh; Uttarakhand",30.8,78.3,"margin"),
("Sikkim Himalaya","Sikkim; northern West Bengal",27.3,88.5,"margin"),
("Eastern Himalayan region","Arunachal Pradesh",28.0,95.5,"margin"),
("Indo-Burma region","Nagaland; Manipur; Mizoram; adjoining areas",24.8,94.2,"margin"),
("Andaman subduction region","Andaman Islands",12.0,92.7,"margin"),
("Nicobar subduction region","Nicobar Islands",7.9,93.6,"margin"),
("Kachchh Rift","Gujarat",23.5,69.8,"intraplate"),
("Cambay Rift","Gujarat",22.4,72.6,"intraplate"),
("Narmada–Son–Tapti fault and rift systems","Central and western India",22.1,77.0,"intraplate"),
("Deccan volcanic province and Koyna","Maharashtra; adjoining states",17.4,73.75,"intraplate"),
("Western Dharwar Craton","Karnataka",13.4,75.6,"intraplate"),
("Eastern Dharwar Craton","Karnataka; Telangana; Andhra Pradesh",15.2,78.0,"intraplate"),
("Pranhita–Godavari Rift","Telangana; Maharashtra; Andhra Pradesh",18.5,80.2,"intraplate"),
("Cuddapah Basin","Andhra Pradesh",14.7,79.1,"intraplate"),
("Southern Granulite Terrain","Tamil Nadu; Kerala; southern Karnataka",10.8,77.4,"intraplate"),
("Singhbhum Craton","Jharkhand; Odisha",22.4,85.7,"intraplate"),
("Bastar Craton","Chhattisgarh; adjoining areas",19.4,81.5,"intraplate"),
("Bundelkhand Craton","Uttar Pradesh; Madhya Pradesh",25.1,79.0,"intraplate"),
("Aravalli–Delhi geological belt","Rajasthan; adjoining areas",25.7,74.0,"intraplate"),
("Eastern Ghats Mobile Belt","Odisha; Andhra Pradesh; adjoining areas",19.0,83.6,"intraplate"),
("Shillong Plateau","Meghalaya; adjoining areas",25.55,91.5,"intraplate")]
regions=[dict(id=f"IN-T{i:02}",name=n,states=s,lat=y,lon=x,kind=k) for i,(n,s,y,x,k) in enumerate(rows,1)]
# Approximate district headquarters, not district centroid or mapped geological polygons.
districts=[
("Bagalkote",16.19,75.69,"North interior; Kaladgi basin context"),
("Ballari",15.14,76.92,"Eastern interior; Dharwar shield context"),
("Belagavi",15.85,74.50,"Northwest; Deccan and Western Ghats context"),
("Bengaluru Rural",13.23,77.71,"Eastern interior; Dharwar shield context"),
("Bengaluru South (formerly Ramanagara)",12.72,77.28,"Southern interior; Dharwar shield context"),
("Bengaluru Urban",12.97,77.59,"Eastern interior; Dharwar shield context"),
("Bidar",17.91,77.52,"Northern interior; Deccan cover context"),
("Chamarajanagar",11.92,76.94,"Southern interior; shield / granulite transition context"),
("Chikkaballapur",13.44,77.73,"Eastern interior; Dharwar shield context"),
("Chikkamagaluru",13.32,75.77,"Western Dharwar Craton / Bababudan / Western Ghats context"),
("Chitradurga",14.23,76.40,"Chitradurga belt and shear-zone context"),
("Dakshina Kannada",12.91,74.86,"Coastal Western Ghats and shield context"),
("Davanagere",14.46,75.92,"Central interior; Dharwar shield context"),
("Dharwad",15.46,75.01,"Western interior; Dharwar shield context"),
("Gadag",15.43,75.63,"Central interior; Dharwar shield context"),
("Hassan",13.01,76.10,"Western Dharwar Craton / Western Ghats context"),
("Haveri",14.79,75.40,"Western interior; Dharwar shield context"),
("Kalaburagi",17.33,76.83,"North interior; sedimentary basin / shield context"),
("Kodagu",12.42,75.74,"Western Ghats; southern shield context"),
("Kolar",13.14,78.13,"Eastern Dharwar / Kolar greenstone belt context"),
("Koppal",15.35,76.15,"Interior; Dharwar shield context"),
("Mandya",12.52,76.90,"Southern interior; Dharwar shield context"),
("Mysuru",12.30,76.64,"Southern interior; Dharwar shield context"),
("Raichur",16.21,77.35,"Eastern interior; Dharwar shield context"),
("Shivamogga",13.93,75.57,"Western Dharwar / Shimoga belt context"),
("Tumakuru",13.34,77.10,"Central interior; Dharwar shield context"),
("Udupi",13.34,74.75,"Coastal Western Ghats and shield context"),
("Uttara Kannada",14.82,74.13,"Coastal Western Ghats and shield context"),
("Vijayapura",16.83,75.71,"North interior; Deccan cover context"),
("Vijayanagara",15.27,76.39,"Interior; Dharwar shield context"),
("Yadgir",16.77,77.14,"Northeast interior; shield / basin context")]
ds=[dict(district=n,lat=y,lon=x,plate="IN — Indian Plate",context=c) for n,y,x,c in districts]
(D/"regions.json").write_text(json.dumps(regions,ensure_ascii=False,indent=2),encoding="utf-8")
(D/"districts.json").write_text(json.dumps(ds,ensure_ascii=False,indent=2),encoding="utf-8")
