from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox,
    QCheckBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QSpinBox, QMessageBox
)

from core.constraints import DesignConstraints, ResidueKey


class ResidueEditor(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.constraints = None
        self.keys = []
        self.displayed_chain = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(8)
        self.language = 'ja'

        self.summary = QLabel("No structure loaded")
        layout.addWidget(self.summary)

        row = QHBoxLayout()

        self.chain = QComboBox()
        self.design_chain = QCheckBox("Design this chain")

        self.chain_label = QLabel("Chain")
        row.addWidget(self.chain_label)
        row.addWidget(self.chain)
        row.addWidget(self.design_chain)
        row.addStretch()

        layout.addLayout(row)

        controls = QHBoxLayout()

        self.all_fixed = QPushButton("All fixed")
        self.all_variable = QPushButton("All variable")

        controls.addWidget(self.all_fixed)
        controls.addWidget(self.all_variable)

        self.range_start = QSpinBox()
        self.range_end = QSpinBox()

        for spin in (self.range_start, self.range_end):
            spin.setRange(-9999, 99999)
            spin.setReadOnly(False)
            spin.setKeyboardTracking(False)
            spin.setMinimumWidth(85)
            spin.setMaximumWidth(120)

        layout.addLayout(controls)
        controls = QHBoxLayout()
        self.range_label = QLabel("PDB range")
        controls.addWidget(self.range_label)
        controls.addWidget(self.range_start)
        controls.addWidget(self.range_end)

        self.range_fixed = QPushButton("Fix range")
        self.range_variable = QPushButton("Vary range")

        controls.addWidget(self.range_fixed)
        controls.addWidget(self.range_variable)

        layout.addLayout(controls)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([
            "Position", "PDB residue", "AA", "Variable"
        ])

        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.setMinimumHeight(180)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(26)
        for col in (0, 1, 2):
            self.table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents
            )
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        layout.addWidget(self.table, 1)

        self.chain.currentIndexChanged.connect(
            self.refresh
        )
        self.design_chain.toggled.connect(
            self.change_design_chain
        )
        self.table.itemChanged.connect(
            self.change_residue
        )

        self.all_fixed.clicked.connect(
            lambda: self.change_all(False)
        )
        self.all_variable.clicked.connect(
            lambda: self.change_all(True)
        )
        self.range_fixed.clicked.connect(
            lambda: self.change_range(False)
        )
        self.range_variable.clicked.connect(
            lambda: self.change_range(True)
        )

        self.setEnabled(False)
        self.set_language('ja')

    def set_structure(self, structure):
        self.constraints = DesignConstraints(structure)
        self.displayed_chain = None

        self.chain.blockSignals(True)
        self.chain.clear()

        for chain in structure.chains:
            self.chain.addItem(
                chain.chain_id or "(blank)",
                chain.chain_id
            )

        self.chain.blockSignals(False)

        self.setEnabled(True)
        self.refresh()

    def current_chain(self):
        return self.chain.currentData()

    def refresh(self, *_):
        if self.constraints is None:
            return

        chain_id = self.current_chain()

        chain = next(
            (
                c for c in self.constraints.structure.chains
                if c.chain_id == chain_id
            ),
            None
        )

        if chain is None:
            return

        enabled = chain_id in self.constraints.design_chains

        self.design_chain.blockSignals(True)
        self.design_chain.setChecked(enabled)
        self.design_chain.blockSignals(False)

        for button in (
            self.all_fixed,
            self.all_variable,
            self.range_fixed,
            self.range_variable
        ):
            button.setEnabled(enabled)

        self.table.blockSignals(True)

        self.keys = []
        self.table.setRowCount(chain.length)

        for row, residue in enumerate(chain.residues):
            key = ResidueKey(
                chain_id,
                residue.residue_number,
                residue.insertion_code
            )

            self.keys.append(key)

            values = [
                str(residue.position),
                str(residue.residue_number)
                + residue.insertion_code,
                residue.amino_acid
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable
                )
                self.table.setItem(row, column, item)

            item = QTableWidgetItem()

            flags = Qt.ItemFlag.ItemIsSelectable

            if enabled:
                flags |= (
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsUserCheckable
                )

            item.setFlags(flags)

            item.setCheckState(
                Qt.CheckState.Checked
                if key in self.constraints.variable
                else Qt.CheckState.Unchecked
            )

            self.table.setItem(row, 3, item)

        self.table.blockSignals(False)

        numbers = [
            r.residue_number for r in chain.residues
        ]

        if self.displayed_chain != chain_id:
            self.range_start.setValue(min(numbers))
            self.range_end.setValue(max(numbers))
            self.displayed_chain = chain_id

        self.update_summary()

    def update_summary(self):
        if self.constraints is None:
            return

        total = self.constraints.structure.residue_count
        variable = len(self.constraints.variable)

        if self.language == 'ja':
            self.summary.setText(
                f"設計対象鎖：{len(self.constraints.design_chains)}  |  "
                f"固定：{total - variable}  |  "
                f"可変：{variable}  |  合計：{total}"
            )
            self.summary.setProperty('i18n_original', self.summary.text())
            return

        self.summary.setText(
            f"Design chains: "
            f"{len(self.constraints.design_chains)} | "
            f"Fixed: {total - variable} | "
            f"Variable: {variable} | "
            f"Total: {total}"
        )

    def apply(self, operation, rebuild=False):
        if self.constraints is None:
            return

        try:
            operation()
        except Exception as exc:
            QMessageBox.warning(
                self, "Constraint Error", str(exc)
            )

        if rebuild:
            self.refresh()
        else:
            self.update_checks()

    def update_checks(self):
        previous = self.table.blockSignals(True)
        try:
            for row, key in enumerate(self.keys):
                item = self.table.item(row, 3)
                state = (
                    Qt.CheckState.Checked
                    if key in self.constraints.variable
                    else Qt.CheckState.Unchecked
                )
                if item.checkState() != state:
                    item.setCheckState(state)
        finally:
            self.table.blockSignals(previous)
        self.update_summary()

    def change_design_chain(self, enabled):
        self.apply(
            lambda: self.constraints.set_design_chain(
                self.current_chain(), enabled
            ),
            rebuild=True
        )

    def change_all(self, enabled):
        self.apply(
            lambda: self.constraints.set_chain_variable(
                self.current_chain(), enabled
            )
        )

    def change_range(self, enabled):
        self.apply(
            lambda: self.constraints.set_range(
                self.current_chain(),
                self.range_start.value(),
                self.range_end.value(),
                enabled
            )
        )

    def change_residue(self, item):
        if item.column() != 3:
            return

        key = self.keys[item.row()]

        enabled = (
            item.checkState() == Qt.CheckState.Checked
        )

        self.apply(
            lambda: self.constraints.set_variable(
                [key], enabled
            )
        )


    def set_language(self, language):
        self.language = language
        ja = language == "ja"

        translations = [
            (self.chain_label, "チェーン", "Chain"),
            (self.design_chain, "設計対象にする", "Design this chain"),
            (self.all_fixed, "全残基を固定", "All fixed"),
            (self.all_variable, "全残基を可変", "All variable"),
            (self.range_label, "PDB残基番号", "PDB range"),
            (self.range_fixed, "範囲を固定", "Fix range"),
            (self.range_variable, "範囲を可変", "Vary range"),
        ]

        for widget, japanese, english in translations:
            value = japanese if ja else english
            widget.setText(value)
            widget.setProperty("i18n_original", value)

        self.table.setHorizontalHeaderLabels(
            ["配列位置", "PDB残基番号", "アミノ酸", "可変"]
            if ja else
            ["Position", "PDB residue", "AA", "Variable"]
        )

        if self.constraints is None:
            self.summary.setText(
                "構造を読み込んでください"
                if ja else "No structure loaded"
            )
        else:
            self.update_summary()

        self.summary.setProperty(
            "i18n_original", self.summary.text()
        )
