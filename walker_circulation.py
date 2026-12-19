def pressure_gradient(west_hpa,east_hpa,distance_km):
    if distance_km<=0: raise ValueError('distance')
    return (east_hpa-west_hpa)*100/(distance_km*1000)
