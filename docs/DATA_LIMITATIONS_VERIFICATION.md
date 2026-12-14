# Additional data verification and limitations

**Project:** Smart Waste Management – Ramallah  
**Review date:** 14 December 2026  
**Scope:** Documentation only; no changes to source code, database, RAG index, or analysis results.

This note supplements `docs/DATA_SOURCES.md` and `docs/FINAL_REPORT.pdf`. It distinguishes verified source information from unresolved data limitations.

## 1. Master-plan classifications and detailed regulations

The project uses the municipal GeoMOLG land-use layer. Its `LAND_USE_TXT` field provides planning designation labels. The supplied snapshot contains 2,136 source features and 2,090 features after clipping to the UNDP study boundary. The download date recorded in `data/processed/landuse_metadata.json` is 12 December 2026.

The municipal GIS website publishes a map titled **Ramallah City Master Plan 2023**. Its title and map legend were visually checked on the first page. The municipal website also lists planning and building regulations, including the 2011 local-authority building and planning regulations and a 1999 additional Ramallah master-plan regulation entry. These sources establish that municipal planning references are available, but they do not establish the detailed rules applicable to every designation in the project's snapshot.

The current project uses a conservative text-based classification (`backend/app/bootstrap.py`, `waste_landuse` view) to identify residential and commercial categories for preliminary screening. Mixed and unknown categories are not treated as suitable by default. The classification is an academic screening rule, not an official zoning interpretation or permission to install a waste container. No new planning passages have been inserted into the RAG index by this review.

**Status:** Municipal reference map and regulations index identified; detailed designation-by-designation legal definitions remain unverified. Obtain the applicable approved plan and its amendments or written planning guidance before making legal or operational siting decisions.

Sources:
- Municipal land-use service: https://service.ramallah-gis.ps/arcgis/rest/services/GEOMOLG/LANDUSE/MapServer/0
- Municipal master-plan map (title 2023, page 1): https://ramallah-gis.ps/userfiles/server/%D9%85%D8%AE%D8%B7%D8%B7%20%D9%87%D9%8A%D9%83%D9%84%D9%8A%20%D8%B1%D8%A7%D9%85%20%D8%A7%D9%84%D9%84%D9%87-2022.pdf
- Municipal regulations index: https://ramallah-gis.ps/ar_page.aspx?id=rPGLYja1368620814arPGLYj

## 2. GeoMOLG version and redistribution permission

The public service directory identifies the dataset as Ramallah master-plan land use. The indexed layer metadata exposes query formats including GeoJSON, but its copyright field does not specify a reuse licence. The municipal regulations website also carries a general rights-reserved notice. These observations do not prove that redistribution is prohibited or permitted. Public query access and permission to republish a complete dataset are separate matters.

The 2023 municipal map is a useful reference, but there is no verified version identifier connecting it to the GeoMOLG snapshot downloaded on 12 December 2026. The map's title year, the service's download date, and the legally effective plan version must not be conflated.

**Status:** Dataset source and download date documented; exact plan version and redistribution licence remain unverified. Request written confirmation from the municipal GIS department covering the dataset version, effective planning date, and permitted redistribution of raw and processed spatial data.

Until permission is confirmed, do not publicly redistribute the municipal dataset or its derived spatial extracts. Restrict access to authorized reviewers where permitted; a private GitHub repository does not itself grant redistribution rights. If the dataset is already in a public repository, restrict access pending clarification, and consider removing the affected data from public Git history if public redistribution is not authorized. Keep source attribution. This note is not a licence grant.

Sources:
- GeoMOLG service directory: https://service.ramallah-gis.ps/arcgis/rest/services/GEOMOLG/LANDUSE/MapServer
- Municipal regulations site and general copyright notice: https://ramallah-gis.ps/ar_page.aspx?id=rPGLYja1368620814arPGLYj
- Municipal GIS services: https://ramallah.ps/ar/Article/3140/%D8%AE%D8%AF%D9%85%D8%A7%D8%AA-%D8%A7%D9%84%D9%80gis

## 3. PCBS and UNDP boundary compatibility

The project uses population projections and 2017 census indicators published for Ramallah locality (PCBS statistical code `301810`). The spatial study boundary is an UNDP locality polygon with code `12301810`. The crosswalk in `data/processed/geography_crosswalk.json` documents a locality identity match, not a geometry match. The longer code is also listed for Ramallah in the PCBS agricultural census metadata. The area of the project's study polygon was independently verified in QGIS as approximately 18.14 km².

A potentially relevant PCBS spatial dissemination layer, `Localities_LIST2017`, was identified. Its REST metadata describes polygon geometry, EPSG:4326, an eight-character `LOCCODE` field, and a last-edit date in 2017. The query for the Ramallah feature could not be retrieved during this review. No authoritative PCBS polygon was therefore obtained for comparison with the project's UNDP polygon.

The project reports PCBS figures at their published locality geography and reference year. It does not distribute those figures among grid cells or calculate population density using unverified boundaries. Building counts and building-density cells are spatial indicators, not population estimates. Census counts and population projections remain separate.

**Status:** Statistical locality identity documented; geometric equivalence not established. To complete the geometry check, obtain the official polygon corresponding to the relevant statistical geography and reference period. Reproject both polygons to EPSG:28191, check geometry validity, measure their intersection, union and symmetric difference, and report the differences. Geometry overlap alone does not establish compatibility across different census or projection reference years. Confirm the relationship with the data provider before changing the crosswalk.

Sources:
- PCBS locality projections: https://microdata.pcbs.gov.ps/statisticsIndicatorsTables.aspx?lang=en&table_id=701
- PCBS locality code metadata: https://microdata.pcbs.gov.ps/PCBS-Metadata-en-v5.2/index.php/catalog/726/variable/F1/V31?name=D04
- UNDP study boundary service: https://geosmarthosting.undp.org/arcgis/rest/services/Hosted/Administative_boundaries/FeatureServer/0
- PCBS GIS portal: https://interactive-maps-pcbs.hub.arcgis.com/
- Candidate 2017 polygon layer: https://services8.arcgis.com/x3OYmfTujNHGdoex/ArcGIS/rest/services/Dissmenation_layer/FeatureServer/0

## Conclusion

The additional review improves source traceability and makes the limits of the academic prototype explicit. It does not resolve legal reuse permissions, confirm an exact plan version, or establish statistical boundary equivalence. The existing spatial calculations and test results remain unchanged. Proposed locations and routes are preliminary decision-support outputs and require municipal and field verification before operational use.
