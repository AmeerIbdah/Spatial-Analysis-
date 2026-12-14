"""Read-only tools. Run with python -m app.mcp_server (stdio)."""
from mcp.server.fastmcp import FastMCP
from . import gis
from .rag import search_documents

mcp=FastMCP('Ramallah Smart Waste GIS – Read Only')

@mcp.tool()
def get_data_status()->dict:
    """Discover available layers, counts and sources."""
    return gis.data_status()

@mcp.tool()
def select_study_area(area:dict|None=None)->dict:
    """Select Ramallah or a WGS84 GeoJSON polygon clipped to locality; return area and geometry."""
    return gis.study_area(area)

@mcp.tool()
def analyze_waste_coverage(radius_m:float=200,area:dict|None=None)->dict:
    """Count building footprints intersecting buffers of mapped waste points; not actual service coverage."""
    return gis.coverage_analysis(radius_m,area)

@mcp.tool()
def analyze_candidate_sites(radius_m:float=200,area:dict|None=None,limit:int=10)->dict:
    """Rank preliminary container investigation locations by nearby buildings, road proximity and planned use."""
    return gis.suitability_analysis(radius_m,area,limit)

@mcp.tool()
def landuse_summary(area:dict|None=None)->dict:
    """Polygon intersections, planned land-use aggregation, areas and percentages."""
    return gis.landuse_summary(area)

@mcp.tool()
def landuse_at(lat:float,lon:float)->dict:
    """Query planned land-use designations at a clicked WGS84 point."""
    return gis.landuse_at(lat,lon)

@mcp.tool()
def nearest_road(lat:float,lon:float)->dict:
    """Nearest mapped road to selected point, straight-line metres."""
    return gis.nearest_road(lat,lon)

@mcp.tool()
def pcbs_indicator(year:int=2026,locality:str='Ramallah',area:dict|None=None)->dict:
    """PCBS projected locality population by year; no disaggregation to custom polygons."""
    return gis.population(year,locality,area)

@mcp.tool()
def get_layer(layer_name:str)->dict:
    """Return allowlisted layer geometries (buildings, roads, waste_points, dump_sites, ramallah_boundary, landuse, building_density)."""
    return gis.layer_geojson(layer_name)

@mcp.tool()
def search_waste_documents(query:str)->dict:
    """Retrieve relevant planning passages and source/page citations; return empty if no match."""
    return {'results':search_documents(query)}

from .planning_extensions import census_indicators, integrated_plan, collection_route

@mcp.tool()
def pcbs_census(indicator:str='all',year:int=2017,area:dict|None=None)->dict:
    """Published 2017 census household, housing and related locality indicators."""
    return census_indicators(indicator,year,area)

@mcp.tool()
def integrated_waste_plan(radius_m:float=200,year:int=2026,area:dict|None=None)->dict:
    """Combine GIS candidate sites, PCBS locality context and cited waste regulations."""
    return integrated_plan(radius_m,year,area)

@mcp.tool()
def collection_network_route(radius_m:float=200,area:dict|None=None)->dict:
    """Experimental directed road-network route between proposed container sites."""
    return collection_route(radius_m,area)

if __name__=='__main__': mcp.run(transport='stdio')
