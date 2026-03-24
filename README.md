# Attribute Filter

A QGIS 4 plugin that provides a dockable panel for filtering multiple vector layers simultaneously by a shared attribute field.

## Features

- Pick any source layer and field — the panel lists all unique values from that field
- Click a value to instantly apply a subset string filter to all selected target layers
- Target layers are auto-detected: any vector layer in the project that has the chosen field
- Collapsible options panel keeps the UI compact when docked
- Filters are cleared automatically when you change the active field

## Install

1. Download the zip here: https://github.com/leonmvd/QGIS-Attribute-Filter/releases/download/v1/QGIS-Attribute-Filter-main.zip or clone the repository and put the files in your QGIS profile
2. Open QGIS --> Plugins --> Manage and install Plugins
3. Go to install from ZIP
4. Choose the zip file
5. The panel should open automatically. If not: Go to View --> Panels --> Attribute Filter Panel

## Usage

1. Open the panel via **View → Panels → Attribute Filter**
2. Expand **Options** and select a source layer and field
3. Check the layers you want to filter in the **Layers to filter** list
4. Collapse **Options** to save screen space
5. Click a value in the list to apply the filter
6. Click **Clear filter** to remove all filters

## Requirements

- QGIS 4.0 or later

## License

GNU General Public License v2 or later — see [LICENSE](LICENSE)
