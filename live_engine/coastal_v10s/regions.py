"""Approximate study windows and named coastal reference sites, not legal boundaries."""
# (west, east, south, north), then reference locations (name, latitude, longitude)
REGIONS={
'Gujarat':((67,74,19.5,24.5),[('Okha',22.46,69.07),('Porbandar',21.64,69.60),('Veraval',20.91,70.37),('Hazira',21.10,72.65)]),
'Maharashtra':((71,75,15.5,21),[('Mumbai',18.94,72.83),('Alibag',18.64,72.87),('Ratnagiri',16.99,73.30),('Malvan',16.06,73.47)]),
'Goa':((72,75,14.5,16.5),[('Pernem coast',15.70,73.70),('Panaji',15.49,73.82),('Mormugao',15.41,73.80),('Canacona',15.01,74.02)]),
'Karnataka':((72,75.5,12,15.5),[('Karwar',14.80,74.13),('Gokarna',14.55,74.32),('Honnavar',14.28,74.44),('Kundapura',13.63,74.69),('Malpe',13.35,74.70),('Mangaluru',12.91,74.81)]),
'Kerala':((73,78,7.5,13),[('Kasaragod',12.49,74.99),('Kannur',11.87,75.36),('Kozhikode',11.25,75.77),('Kochi',9.97,76.24),('Kollam',8.88,76.59),('Vizhinjam',8.38,76.99)]),
'Tamil Nadu':((76,82.5,7.5,14),[('Kanniyakumari',8.08,77.55),('Thoothukudi',8.76,78.16),('Rameswaram',9.29,79.31),('Nagapattinam',10.77,79.85),('Chennai',13.08,80.29)]),
'Andhra Pradesh':((79,85.5,13,20),[('Krishnapatnam',14.25,80.12),('Machilipatnam',16.18,81.14),('Kakinada',16.98,82.25),('Visakhapatnam',17.69,83.29),('Kalingapatnam',18.34,84.10)]),
'Odisha':((84,88.5,18,22.5),[('Gopalpur',19.26,84.91),('Puri',19.80,85.83),('Paradip',20.27,86.68),('Dhamra',20.79,86.95),('Chandipur',21.44,87.02)]),
'West Bengal':((86,90.5,20,23),[('Digha',21.62,87.50),('Haldia',22.03,88.06),('Sagar Island',21.66,88.08),('Bakkhali',21.56,88.26)]),
'Lakshadweep':((70,74.5,7.5,13),[('Agatti',10.85,72.19),('Kavaratti',10.56,72.64),('Andrott',10.82,73.68),('Minicoy',8.29,73.04)]),
'Andaman and Nicobar Islands':((91,95.5,5.5,14.5),[('Diglipur',13.26,93.00),('Port Blair / Sri Vijaya Puram',11.67,92.74),('Hut Bay',10.59,92.55),('Car Nicobar',9.15,92.82),('Campbell Bay',7.00,93.93)]),
}
ALL='Indian coast and islands'
BOUNDS=(66.5,98,5,25.5)
TITLES={596+i:k+' Coastal Digital Twin' for i,k in enumerate(REGIONS)}
TITLES[605]='Lakshadweep Marine Monitoring';TITLES[606]='Andaman and Nicobar Marine Monitoring';TITLES[607]='Integrated Indian Coastal Weather Dashboard'
REGIONS.update({
"Dadra and Nagar Haveli and Daman and Diu":((69.5,73.5,19,21.5),[("Diu",20.71,70.99),("Daman",20.42,72.83)]),
"Puducherry":((74.5,83,10,17.5),[("Puducherry",11.94,79.83),("Karaikal",10.92,79.84),("Mahe",11.70,75.53),("Yanam",16.73,82.21)])})

def bounds(region):return BOUNDS if region==ALL else REGIONS[region][0]
def sites(region):return [x for _,s in REGIONS.values() for x in s] if region==ALL else REGIONS[region][1]
def slug(region):return region.lower().replace(' ','_')
