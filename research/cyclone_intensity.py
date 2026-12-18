import math

def classify_imd(wind):
    """Three-minute sustained wind in knots; no conversion from USA_WIND."""
    if wind is None or not math.isfinite(wind) or wind < 0: return 'unknown'
    for limit, label in [(120,'super cyclonic storm'),(90,'extremely severe cyclonic storm'),(64,'very severe cyclonic storm'),(48,'severe cyclonic storm'),(34,'cyclonic storm'),(28,'deep depression'),(17,'depression'),(0,'below depression')]:
        if wind >= limit: return label
