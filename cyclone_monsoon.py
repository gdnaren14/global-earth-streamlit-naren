def season(month):
    if not 1<=month<=12: raise ValueError('month')
    if month in (10,11,12): return 'northeast_monsoon_season'
    if month in (6,7,8,9): return 'southwest_monsoon_season'
    return 'other'
