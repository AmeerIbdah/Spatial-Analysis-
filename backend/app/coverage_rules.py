def classify_distance(distance_m: float, radius_m: float) -> bool:
    # True means the building is within the selected straight-line radius.
    if distance_m < 0 or radius_m < 0:
        raise ValueError("Distances and radii cannot be negative.")
    return distance_m <= radius_m
