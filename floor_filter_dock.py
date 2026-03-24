from qgis.PyQt.QtWidgets import (
    QDockWidget, QWidget, QVBoxLayout, QLabel, QPushButton, QListWidget,
    QListWidgetItem, QSizePolicy
)
from qgis.PyQt.QtCore import Qt, QSettings
from qgis.core import QgsProject, QgsVectorLayer, QgsMapLayerProxyModel
from qgis.gui import QgsMapLayerComboBox, QgsFieldComboBox, QgsCollapsibleGroupBox

SETTINGS_KEY = "AttributeFilter/collapsed"


def _sort_key(value):
    try:
        return (0, float(str(value)))
    except (ValueError, TypeError):
        return (1, str(value))


def _build_subset(layer, field_name, values):
    """Build a subset string for one or more values on the given field."""
    idx = layer.fields().indexOf(field_name)
    if idx == -1:
        return None
    type_name = layer.fields().field(idx).typeName().lower()
    integer_types = {"integer", "integer64", "long", "int4", "int8", "int2", "smallint", "bigint", "int"}
    if len(values) == 1:
        v = values[0]
        if type_name in integer_types:
            return f'"{field_name}" = {v}'
        return f'"{field_name}" = \'{v}\''
    if type_name in integer_types:
        joined = ", ".join(str(v) for v in values)
    else:
        joined = ", ".join(f"'{v}'" for v in values)
    return f'"{field_name}" IN ({joined})'


class AttributeFilterDock(QDockWidget):
    def __init__(self, parent=None):
        super().__init__("Attribute Filter", parent)
        self.setObjectName("AttributeFilterDock")
        self._setup_ui()
        self._connect_signals()
        self._restore_collapsed_state()
        self._refresh_values()
        self._refresh_layers()

    # ------------------------------------------------------------------
    # UI setup
    # ------------------------------------------------------------------

    def _setup_ui(self):
        container = QWidget()
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(4)

        # --- Collapsible options group ---
        self.options_group = QgsCollapsibleGroupBox("Options")
        self.options_group.setSaveCollapsedState(False)  # we manage it ourselves
        options_layout = QVBoxLayout()
        options_layout.setSpacing(4)

        options_layout.addWidget(QLabel("Source layer:"))
        self.layer_combo = QgsMapLayerComboBox()
        self.layer_combo.setFilters(QgsMapLayerProxyModel.Filter.VectorLayer)
        self.layer_combo.setAllowEmptyLayer(True)
        self.layer_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        options_layout.addWidget(self.layer_combo)

        options_layout.addWidget(QLabel("Field:"))
        self.field_combo = QgsFieldComboBox()
        self.field_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        options_layout.addWidget(self.field_combo)

        options_layout.addWidget(QLabel("Layers to filter:"))
        self.target_layer_list = QListWidget()
        self.target_layer_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.target_layer_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        options_layout.addWidget(self.target_layer_list)

        self.options_group.setLayout(options_layout)
        main_layout.addWidget(self.options_group)

        # --- Value list (always visible) ---
        self.value_label = QLabel("Values:")
        main_layout.addWidget(self.value_label)

        self.value_list = QListWidget()
        self.value_list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.value_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        main_layout.addWidget(self.value_list)

        self.clear_btn = QPushButton("Clear filter")
        main_layout.addWidget(self.clear_btn)

        self.setWidget(container)

    # ------------------------------------------------------------------
    # Signal wiring
    # ------------------------------------------------------------------

    def _connect_signals(self):
        self.layer_combo.layerChanged.connect(self._on_source_layer_changed)
        self.field_combo.fieldChanged.connect(self._on_field_changed)
        self.value_list.itemChanged.connect(self._on_value_changed)
        self.target_layer_list.itemChanged.connect(self._apply_filter)
        self.clear_btn.clicked.connect(self._on_clear)
        self.options_group.collapsedStateChanged.connect(self._save_collapsed_state)

        project = QgsProject.instance()
        project.layersAdded.connect(self._on_layers_added)
        project.layersRemoved.connect(self._on_layers_removed)
        project.cleared.connect(self._on_project_cleared)

    def cleanup(self):
        project = QgsProject.instance()
        try:
            project.layersAdded.disconnect(self._on_layers_added)
            project.layersRemoved.disconnect(self._on_layers_removed)
            project.cleared.disconnect(self._on_project_cleared)
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Collapsed state persistence
    # ------------------------------------------------------------------

    def _save_collapsed_state(self, collapsed):
        QSettings().setValue(SETTINGS_KEY, collapsed)

    def _restore_collapsed_state(self):
        collapsed = QSettings().value(SETTINGS_KEY, False, type=bool)
        self.options_group.setCollapsed(collapsed)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _active_field(self):
        return self.field_combo.currentField()

    def _checked_values(self):
        return [
            self.value_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.value_list.count())
            if self.value_list.item(i).checkState() == Qt.CheckState.Checked
        ]

    def _checked_target_layers(self):
        return [
            self.target_layer_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.target_layer_list.count())
            if self.target_layer_list.item(i).checkState() == Qt.CheckState.Checked
        ]

    def _clear_filters_on_all_target_layers(self):
        """Remove subset string from every layer in the target list regardless of check state."""
        for i in range(self.target_layer_list.count()):
            layer = self.target_layer_list.item(i).data(Qt.ItemDataRole.UserRole)
            layer.setSubsetString("")

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _on_source_layer_changed(self, layer):
        self.field_combo.setLayer(layer)
        self._refresh_values()
        self._refresh_layers()

    def _on_field_changed(self, field_name):
        self._clear_filters_on_all_target_layers()
        self._update_value_label(field_name)
        self._refresh_values()
        self._refresh_layers()

    def _update_value_label(self, field_name):
        self.value_label.setText(f"{field_name}:" if field_name else "Values:")

    def _refresh_values(self, *_args):
        """Repopulate value checkboxes from the source layer (bypasses active subset)."""
        self.value_list.blockSignals(True)
        self.value_list.clear()
        layer = self.layer_combo.currentLayer()
        field_name = self._active_field()
        if layer and isinstance(layer, QgsVectorLayer) and field_name:
            idx = layer.fields().indexOf(field_name)
            if idx != -1:
                saved_subset = layer.subsetString()
                if saved_subset:
                    layer.dataProvider().setSubsetString("")
                values = [
                    v for v in layer.dataProvider().uniqueValues(idx)
                    if v is not None and str(v).strip() != ""
                ]
                if saved_subset:
                    layer.dataProvider().setSubsetString(saved_subset)
                for value in sorted(values, key=_sort_key):
                    item = QListWidgetItem(str(value))
                    item.setData(Qt.ItemDataRole.UserRole, value)
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Unchecked)
                    self.value_list.addItem(item)
        self.value_list.blockSignals(False)

    def _refresh_layers(self, *_args):
        """Repopulate target layer list with layers that have the active field."""
        field_name = self._active_field()
        previously_checked_ids = {
            self.target_layer_list.item(i).data(Qt.ItemDataRole.UserRole).id()
            for i in range(self.target_layer_list.count())
            if self.target_layer_list.item(i).checkState() == Qt.CheckState.Checked
        }
        self.target_layer_list.blockSignals(True)
        self.target_layer_list.clear()
        if field_name:
            for layer in QgsProject.instance().mapLayers().values():
                if not isinstance(layer, QgsVectorLayer):
                    continue
                if layer.fields().indexOf(field_name) == -1:
                    continue
                item = QListWidgetItem(layer.name())
                item.setData(Qt.ItemDataRole.UserRole, layer)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                state = Qt.CheckState.Checked if layer.id() in previously_checked_ids else Qt.CheckState.Unchecked
                item.setCheckState(state)
                self.target_layer_list.addItem(item)
        self.target_layer_list.blockSignals(False)

    def _on_layers_added(self, *_args):
        self._refresh_layers()

    def _on_layers_removed(self, *_args):
        self._refresh_layers()

    def _on_value_changed(self, changed_item):
        """Enforce radio-button behaviour: uncheck all other values."""
        if changed_item.checkState() != Qt.CheckState.Checked:
            return
        self.value_list.blockSignals(True)
        for i in range(self.value_list.count()):
            item = self.value_list.item(i)
            if item is not changed_item:
                item.setCheckState(Qt.CheckState.Unchecked)
        self.value_list.blockSignals(False)
        self._apply_filter()

    def _apply_filter(self, *_args):
        values = self._checked_values()
        layers = self._checked_target_layers()
        field_name = self._active_field()
        if not values or not layers or not field_name:
            return
        for layer in layers:
            subset = _build_subset(layer, field_name, values)
            if subset is not None:
                layer.setSubsetString(subset)

    def _on_clear(self):
        self.value_list.blockSignals(True)
        for i in range(self.value_list.count()):
            self.value_list.item(i).setCheckState(Qt.CheckState.Unchecked)
        self.value_list.blockSignals(False)
        for layer in self._checked_target_layers():
            layer.setSubsetString("")

    def _on_project_cleared(self):
        self.value_list.clear()
        self.target_layer_list.clear()
