# Last edited: 2026-11-27
# Copyright (c) 2026, huda and contributors
"""2026-11-27: the Route Name of a site from its KMZ route: the place names along the line (start -> end),
looked up on the map (reverse geocoding; URLs and on/off in UG Settings),
e.g. "Patas - Kurkumbh - Khadkigaon (via Pune-Solapur Highway)".
2026-11-27: the place is the NEAREST named village / hamlet / town / station (Photon, OpenStreetMap data),
not the taluka the point falls in (Nominatim gave "Daund" for a point next to Maladgaon); the road still
comes from Nominatim."""

import json
import time

import frappe
from frappe import _
from frappe.utils import cint, flt

DEFAULT_URL = "https://nominatim.openstreetmap.org/reverse"
DEFAULT_PLACE_URL = "https://photon.komoot.io/reverse"
# 2026-11-27: OpenStreetMap tags that name a place a route passes (nearest one wins)
PLACE_TAGS = ("place:village", "place:hamlet", "place:town", "place:suburb", "place:locality", "place:neighbourhood",
              "place:city", "railway:station")
PLACE_KEYS = ("village", "hamlet", "suburb", "neighbourhood", "town", "city_district", "city", "municipality", "county")
SAMPLES = 5  # points looked up along the route (Nominatim allows one request a second)


def settings():
	"""(enabled, road lookup URL, place lookup URL) from UG Settings; on by default."""
	meta = frappe.get_meta("UG Settings")
	get = lambda f: frappe.db.get_single_value("UG Settings", f) if meta.has_field(f) else None
	stored = frappe.db.sql("select 1 from `tabSingles` where doctype='UG Settings' and field='route_name_from_map'")
	on = cint(get("route_name_from_map")) if stored else 1
	return on, (get("route_lookup_url") or DEFAULT_URL), (get("place_lookup_url") or DEFAULT_PLACE_URL)


def nearest_place(lat, lon, url):
	"""2026-11-27: the nearest named village / hamlet / town / station within 5 km (Photon), or None."""
	import requests

	params = [("lat", lat), ("lon", lon), ("limit", 1), ("radius", 5), ("lang", "en")] + [("osm_tag", t) for t in PLACE_TAGS]
	try:
		r = requests.get(url, params=params, headers={"User-Agent": "UG-Fiber-ERP/1.0"}, timeout=8)
		r.raise_for_status()
		features = r.json().get("features") or []
	except Exception:
		return None
	return (features[0].get("properties") or {}).get("name") if features else None


def lookup(lat, lon, url, zoom=14):
	"""{place, road} near one point, or {} when the map service does not answer. Zoom 14 gives the
	village / area around the point, zoom 17 the road it is on."""
	import requests

	try:
		r = requests.get(url, params={"lat": lat, "lon": lon, "format": "jsonv2", "zoom": zoom, "addressdetails": 1},
		                 headers={"User-Agent": "UG-Fiber-ERP/1.0", "Accept-Language": "en"}, timeout=8)
		r.raise_for_status()
		a = r.json().get("address") or {}
	except Exception:
		return {}
	place = next((a[k] for k in PLACE_KEYS if a.get(k)), None)
	return {"place": place, "road": a.get("road")}


def route_points(feature_collection):
	"""The proposed route line's points (lat, lon), else the site / tapping points."""
	try:
		fc = json.loads(feature_collection) if isinstance(feature_collection, str) else feature_collection
	except Exception:
		return []
	lines, points = [], []
	for f in (fc or {}).get("features") or []:
		g = f.get("geometry") or {}
		if g.get("type") == "LineString":
			lines.append([(c[1], c[0]) for c in g.get("coordinates") or []])
		elif g.get("type") == "MultiLineString":
			lines += [[(c[1], c[0]) for c in part] for part in g.get("coordinates") or []]
		elif g.get("type") == "Point":
			c = g.get("coordinates") or []
			if len(c) >= 2:
				points.append((c[1], c[0]))
	if lines:
		return max(lines, key=len)
	return points


def sample(points, n=SAMPLES):
	if len(points) <= n:
		return points
	step = (len(points) - 1) / (n - 1)
	return [points[round(i * step)] for i in range(n)]


def name_for(points, url=None, place_url=None):
	"""'Place A - Place B - Place C (via Road)' for the points, or None."""
	_on, road_url, default_place_url = settings()
	url, place_url = url or road_url, place_url or default_place_url
	places, roads, calls = [], [], 0
	points = sample(points)

	def ask(lat, lon, zoom):
		nonlocal calls
		if calls:
			time.sleep(1.05)  # Nominatim: one request a second
		calls += 1
		return lookup(flt(lat, 6), flt(lon, 6), url, zoom)

	for lat, lon in points:
		# 2026-11-27: nearest named place; the area the point falls in only when there is none
		place = nearest_place(flt(lat, 6), flt(lon, 6), place_url) or ask(lat, lon, 16).get("place")
		if place and place not in places:
			places.append(place)
		time.sleep(0.3)
	# the road: from two points inside the route
	for lat, lon in points[1:-1][:2] or points[:1]:
		road = ask(lat, lon, 17).get("road")
		if road:
			roads.append(road)
	if not places:
		return None
	name = " - ".join(places)
	if roads:
		name += f" (via {max(set(roads), key=roads.count)})"
	return name[:140]


def site_route(doc):
	"""2026-11-27 (UG Site, after a KMZ is read): fill the Route Name from the map when the site has none
	or had one filled this way; the UG Route master is made when new."""
	enabled, url, place_url = settings()
	if not enabled or (doc.route and not doc.get("route_from_kmz")):
		return
	points = route_points(doc.kmz_map)
	if not points:
		return
	name = name_for(points, url, place_url)
	if not name:
		frappe.msgprint(_("Route name not found on the map; pick the Route by hand."), indicator="orange", alert=True)
		return
	if not frappe.db.exists("UG Route", name):
		frappe.get_doc({"doctype": "UG Route", "route_name": name, "zone": doc.zone, "district": doc.get("district")}).insert(
			ignore_permissions=True)
	doc.route = name
	doc.route_from_kmz = 1
	doc.flags.route_from_kmz = True
	frappe.msgprint(_("Route set from the KMZ: {0}").format(name), indicator="green", alert=True)


@frappe.whitelist()
def preview(site):
	"""2026-11-27: the route name the map gives for a site's KMZ, without saving (System Manager)."""
	frappe.only_for("System Manager")
	kmz_map = frappe.db.get_value("UG Site", site, "kmz_map")
	return name_for(route_points(kmz_map))


@frappe.whitelist()
def refresh_route(site):
	"""2026-11-27: fetch the Route Name again from the site's KMZ (button on the site)."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("write")
	if doc.route and not doc.route_from_kmz:
		doc.route_from_kmz = 1  # asked for: replace the hand-picked route
	site_route(doc)
	doc.save()
	return doc.route
