import geocoder
import reverse_geocode as rg

def where_am_i():
    
    try:
        location = geocoder.ip("me")
        lat = location.lat
        lng = location.lng
        if not location or not lat or not lng:
            return "Could not determine location from IP."
        
        results = rg.search([(lat, lng)])
        if not results:
            return "Could not reverse geocode location"
    
        city = results[0].get("city") or results[0].get("country", "Unknown")
        return f"City: {city}"
    
    except Exception as exc:
        return f"Location lookup failed: {exc}"
    
print(where_am_i())