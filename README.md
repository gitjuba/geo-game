# Geo game

## Export country properties

Install the project's Python dependencies with `pipenv install`, then run:

```sh
pipenv run python export_countries.py
```

This reads `data/110m/ne_110m_admin_0_countries.shp` and writes its attributes
to `data/110m/countries.csv`, one row per shapefile record. Geometry is omitted;
all attribute columns are included, and missing values are empty CSV cells.
The output uses UTF-8. The `data` directory is ignored by Git.

To use another shapefile or output location, pass both paths:

```sh
pipenv run python export_countries.py path/to/countries.shp path/to/countries.csv
```

Keep the shapefile's associated files, including its `.dbf` and `.shx`, together
with the `.shp` file. An existing output CSV will be overwritten.

## Build the UN states GeoJSON

```sh
pipenv run python build_un_geojson.py            # 10m, 50m and 110m
pipenv run python build_un_geojson.py --resolution 50m
```

This reads `data/<res>/ne_<res>_admin_0_countries.shp` and writes
`data/<res>/un_countries.json` with one feature per UN member state (193) and
non-member observer state (Holy See, Palestine), listed in `un_states.py`.
Each state's geometry includes the areas Natural Earth assigns to it via
`SOV_A3` (dependencies such as Greenland → Denmark, and Natural Earth's
assignment of disputed areas and leases, e.g. Falklands → United Kingdom).
Land not belonging to any of the 195 (Taiwan, Kosovo, Antarctica, ...) is kept
as separate features with `UN_STATUS` `none`.

Properties: `ISO_A3`, `ADM0_A3`, `NAME`, `NAME_LONG`, `ADMIN`, `TYPE`,
`CONTINENT`, `REGION_UN`, `SUBREGION`, `LABEL_X`, `LABEL_Y`, `UN_STATUS`
(`member`/`observer`/`none`) and `PARTS` (the Natural Earth features merged into
it). `LABEL_X`/`LABEL_Y` are Natural Earth's label point (longitude, latitude)
of the state's own largest feature, so Denmark's is in Denmark proper, not on
Greenland. The globe uses it to place the country name and as the point a found
country is turned to. Exterior rings are
clockwise, as d3-geo expects. 110m lacks 29 of the small states, so its file
has the other 166; the globe draws it while panning and zooming, and its
features share `ADM0_A3` and `UN_STATUS` with the 50m file so both layers are
coloured alike.

## Country names

`data/names_en.json` (English) and `data/names_fi.json` (Suomi) are maintained
by hand. Each maps every feature's `ADM0_A3` code to a list of names: the first
is shown on the globe and in the found-countries list, and all of them are
accepted as answers when that language is selected (e.g. `"CZE": ["Tšekki",
"Tsekki"]`). Both cover every feature of the 50m UN file. The English names
were initially taken from Natural Earth's `NAME` and `ADMIN`; Natural Earth has
no Finnish names. Answers are compared case-insensitively; diacritics such as
ä, ö, š and ô are not folded, so add an alias for alternative spellings.

Run the tests with `pipenv run python -m unittest`.
