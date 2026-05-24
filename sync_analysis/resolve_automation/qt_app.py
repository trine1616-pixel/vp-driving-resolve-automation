from __future__ import annotations

import subprocess
import traceback
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .config import CAMERA_ORDER, DEFAULT_HEIGHT, DEFAULT_TIMELINE_NAME, DEFAULT_WIDTH
from .layout import apply_9up_layout
from .media import inspect_numbered_media
from .premiere_camera_renders import create_camera_render_sequences_xml
from .premiere_prepare import prepare_premiere_9up_xml
from .rendering import current_timeline_name
from .take import prepare_9up_take


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("VP Driving 9up TC Prep")
        self.resize(1500, 820)
        self.setMinimumSize(1360, 760)

        self._build_ui()
        self._apply_style()
        self._log("회차 폴더를 선택하면 카메라 번호를 스캔하고 Premiere용 9up TC XML을 만들 수 있습니다.")

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(12)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("VP Driving 9up TC Prep")
        title.setObjectName("Title")
        subtitle = QLabel("번호가 붙은 9개 카메라 클립을 타임코드 기준 3x3 Premiere 시퀀스로 준비합니다.")
        subtitle.setObjectName("Subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box, 1)
        self.status_label = QLabel("대기 중")
        self.status_label.setObjectName("Pill")
        header.addWidget(self.status_label)
        outer.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(14)
        outer.addLayout(body, 1)

        body.addWidget(self._build_folder_panel(), 4)
        body.addWidget(self._build_layout_panel(), 3)
        body.addWidget(self._build_output_panel(), 3)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setObjectName("Log")
        self.log.setMinimumHeight(76)
        self.log.setMaximumHeight(96)
        outer.addWidget(self.log)

    def _build_folder_panel(self) -> QGroupBox:
        group = QGroupBox("회차 폴더")
        group.setMinimumWidth(560)
        group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(group)
        layout.setSpacing(12)

        folder_row = QHBoxLayout()
        self.take_folder_edit = QLineEdit()
        self.take_folder_edit.setPlaceholderText("예: /Volumes/drive/take_001")
        browse = QPushButton("폴더 선택")
        browse.setMinimumWidth(92)
        browse.clicked.connect(self.choose_take_folder)
        scan = QPushButton("다시 스캔")
        scan.setMinimumWidth(92)
        scan.clicked.connect(self.scan_take_folder)
        folder_row.addWidget(self.take_folder_edit, 1)
        folder_row.addWidget(browse)
        folder_row.addWidget(scan)
        layout.addLayout(folder_row)

        help_label = QLabel("파일명 앞 번호로 카메라를 감지합니다. 필요한 번호: 02, 03, 04, 06, 08, 09, 10, 12, 14")
        help_label.setObjectName("Help")
        help_label.setWordWrap(True)
        layout.addWidget(help_label)

        self.camera_table = QTableWidget(0, 3)
        self.camera_table.setHorizontalHeaderLabels(["카메라", "상태", "파일"])
        self.camera_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.camera_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.camera_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.camera_table.verticalHeader().setVisible(False)
        self.camera_table.setAlternatingRowColors(True)
        self.camera_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.camera_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.camera_table.setMinimumHeight(420)
        layout.addWidget(self.camera_table, 1)
        self._fill_camera_table_pending()

        return group

    def _build_layout_panel(self) -> QGroupBox:
        group = QGroupBox("9up 배치")
        group.setMinimumWidth(360)
        group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(18, 22, 18, 18)
        layout.setSpacing(0)

        map_box = QFrame()
        map_box.setObjectName("GridMap")
        map_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        map_layout = QGridLayout(map_box)
        map_layout.setContentsMargins(12, 12, 12, 12)
        map_layout.setSpacing(10)
        positions = [
            ["10", "12", "02"],
            ["09", "14", "03"],
            ["08", "06", "04"],
        ]
        for y, row in enumerate(positions):
            for x, camera in enumerate(row):
                cell = QLabel(camera)
                cell.setAlignment(Qt.AlignCenter)
                cell.setObjectName("GridCell")
                cell.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
                map_layout.addWidget(cell, y, x)
        for index in range(3):
            map_layout.setColumnStretch(index, 1)
            map_layout.setRowStretch(index, 1)
        layout.addWidget(map_box, 1)

        return group

    def _build_output_panel(self) -> QGroupBox:
        group = QGroupBox("생성 및 경로 지정")
        group.setMinimumWidth(420)
        group.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(group)
        layout.setSpacing(14)

        settings_layout = QHBoxLayout()
        settings_layout.setSpacing(8)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(320, 16384)
        self.width_spin.setValue(DEFAULT_WIDTH)
        self.width_spin.setMinimumHeight(34)
        self.width_spin.setMinimumWidth(108)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(240, 16384)
        self.height_spin.setValue(DEFAULT_HEIGHT)
        self.height_spin.setMinimumHeight(34)
        self.height_spin.setMinimumWidth(108)
        settings_layout.addWidget(QLabel("해상도"))
        settings_layout.addWidget(self.width_spin)
        settings_layout.addWidget(QLabel("x"))
        settings_layout.addWidget(self.height_spin)
        settings_layout.addStretch(1)
        layout.addLayout(settings_layout)

        output_row = QHBoxLayout()
        output_row.setSpacing(8)
        self.output_dir_edit = QLineEdit()
        self.output_dir_edit.setPlaceholderText("기본값: 회차 폴더/outputs")
        output_browse = QPushButton("저장 위치")
        output_browse.setMinimumWidth(96)
        output_browse.clicked.connect(self.choose_output_folder)
        output_row.addWidget(self.output_dir_edit, 1)
        output_row.addWidget(output_browse)
        layout.addLayout(output_row)

        tabs = QTabWidget()
        tabs.addTab(self._build_prepare_tab(), "9up 준비")
        tabs.addTab(self._build_camera_render_tab(), "원본 렌더")
        layout.addWidget(tabs, 1)

        return group

    def _build_prepare_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)

        resolve_label = QLabel("Resolve")
        resolve_label.setObjectName("SectionLabel")
        layout.addWidget(resolve_label)

        self.timeline_name_edit = QLineEdit(DEFAULT_TIMELINE_NAME)
        self.timeline_name_edit.setPlaceholderText("Resolve 타임라인 이름")
        layout.addWidget(self.timeline_name_edit)

        self.apply_layout_check = QCheckBox("회차 준비 후 9up 바로 적용")
        self.apply_layout_check.setChecked(True)
        layout.addWidget(self.apply_layout_check)

        resolve_prepare = QPushButton("Resolve 회차 준비")
        resolve_prepare.setObjectName("Primary")
        resolve_prepare.setMinimumHeight(40)
        resolve_prepare.clicked.connect(self.prepare_resolve_take)
        layout.addWidget(resolve_prepare)

        resolve_buttons = QHBoxLayout()
        current = QPushButton("현재 타임라인")
        current.clicked.connect(self.load_current_resolve_timeline)
        layout_button = QPushButton("9up 적용")
        layout_button.clicked.connect(self.apply_resolve_layout)
        resolve_buttons.addWidget(current)
        resolve_buttons.addWidget(layout_button)
        layout.addLayout(resolve_buttons)

        premiere_label = QLabel("Premiere")
        premiere_label.setObjectName("SectionLabel")
        layout.addWidget(premiere_label)

        self.open_premiere_check = QCheckBox("생성 후 Premiere Pro 2026으로 열기")
        self.open_premiere_check.setChecked(True)
        layout.addWidget(self.open_premiere_check)

        generate = QPushButton("Premiere 9up TC 준비")
        generate.setObjectName("Primary")
        generate.setMinimumHeight(42)
        generate.clicked.connect(self.prepare_premiere_take)
        layout.addWidget(generate)

        self.last_xml_edit = QLineEdit()
        self.last_xml_edit.setReadOnly(True)
        self.last_xml_edit.setPlaceholderText("최근 생성된 XML")
        result_row = QHBoxLayout()
        result_row.setSpacing(8)
        result_row.addWidget(self.last_xml_edit, 1)
        reveal = QPushButton("Finder")
        reveal.setMinimumWidth(76)
        reveal.clicked.connect(self.reveal_last_xml)
        result_row.addWidget(reveal)
        layout.addLayout(result_row)
        note = QLabel("출력: 회차폴더/outputs/{take_name}_premiere_9up.xml")
        note.setObjectName("Help")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        return tab

    def _build_camera_render_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(12)

        help_label = QLabel("Premiere에서 In/Out을 잡은 9up 시퀀스를 XML로 내보낸 뒤 선택하세요.")
        help_label.setObjectName("Help")
        help_label.setWordWrap(True)
        layout.addWidget(help_label)

        source_xml_row = QHBoxLayout()
        source_xml_row.setSpacing(8)
        self.synced_xml_edit = QLineEdit()
        self.synced_xml_edit.setPlaceholderText("In/Out 잡은 Premiere XML")
        synced_browse = QPushButton("XML")
        synced_browse.setMinimumWidth(76)
        synced_browse.clicked.connect(self.choose_synced_xml)
        source_xml_row.addWidget(self.synced_xml_edit, 1)
        source_xml_row.addWidget(synced_browse)
        layout.addLayout(source_xml_row)

        self.render_name_edit = QLineEdit()
        self.render_name_edit.setPlaceholderText("렌더 이름 예: 주행구간01")
        layout.addWidget(self.render_name_edit)

        inout_row = QHBoxLayout()
        inout_row.setSpacing(8)
        self.render_in_edit = QLineEdit()
        self.render_in_edit.setPlaceholderText("In 프레임/TC")
        self.render_out_edit = QLineEdit()
        self.render_out_edit.setPlaceholderText("Out 프레임/TC")
        inout_row.addWidget(self.render_in_edit)
        inout_row.addWidget(self.render_out_edit)
        layout.addLayout(inout_row)

        inout_help = QLabel("Premiere XML은 In/Out을 저장하지 않는 경우가 많습니다. 비우면 XML 전체 구간을 사용합니다.")
        inout_help.setObjectName("Help")
        inout_help.setWordWrap(True)
        layout.addWidget(inout_help)

        camera_render = QPushButton("카메라별 원본 시퀀스 생성")
        camera_render.setMinimumHeight(40)
        camera_render.clicked.connect(self.create_camera_render_sequences)
        layout.addWidget(camera_render)
        layout.addStretch(1)

        return tab

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget { background: #15171c; color: #f4f7fb; font-size: 13px; }
            QGroupBox {
                background: #20242b;
                border: 1px solid #343b46;
                border-radius: 8px;
                margin-top: 18px;
                padding: 14px;
                font-weight: 700;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }
            QLineEdit, QSpinBox {
                background: #101318;
                border: 1px solid #3d4654;
                border-radius: 6px;
                padding: 7px;
                color: #f4f7fb;
                min-height: 20px;
            }
            QSpinBox::up-button, QSpinBox::down-button { width: 18px; }
            QPushButton {
                background: #303642;
                border: 1px solid #424b59;
                border-radius: 6px;
                padding: 8px 12px;
                font-weight: 650;
            }
            QPushButton:hover { background: #3b4452; }
            QPushButton#Primary {
                background: #2563eb;
                border-color: #2563eb;
                color: white;
                padding: 11px 14px;
            }
            QPushButton#Primary:hover { background: #1d4ed8; }
            QCheckBox { spacing: 8px; color: #d8dee8; }
            QTabWidget::pane {
                border: 1px solid #343b46;
                border-radius: 6px;
                top: -1px;
            }
            QTabBar::tab {
                background: #303642;
                border: 1px solid #424b59;
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                padding: 8px 14px;
                margin-right: 4px;
            }
            QTabBar::tab:selected { background: #2563eb; color: white; }
            QLabel#Title { font-size: 26px; font-weight: 800; }
            QLabel#Subtitle, QLabel#Help { color: #b9c2cf; line-height: 145%; }
            QLabel#SectionLabel { color: #f4f7fb; font-weight: 800; margin-top: 8px; }
            QLabel#Pill {
                background: #101318;
                border: 1px solid #343b46;
                border-radius: 12px;
                padding: 8px 12px;
                color: #b9c2cf;
            }
            QFrame#GridMap, QFrame#Settings {
                background: #151a21;
                border: 1px solid #343b46;
                border-radius: 8px;
            }
            QLabel#GridCell {
                background: #2a303a;
                border: 1px solid #3c4654;
                border-radius: 6px;
                color: #f4f7fb;
                font-size: 44px;
                font-weight: 800;
            }
            QTableWidget {
                background: #11151b;
                alternate-background-color: #171c24;
                gridline-color: #303846;
                border: 1px solid #343b46;
                border-radius: 6px;
            }
            QHeaderView::section { background: #29303a; color: #f4f7fb; padding: 6px; border: none; }
            QTableWidget::item { padding: 6px; }
            QTextEdit#Log {
                background: #0b0f14;
                border: 1px solid #343b46;
                border-radius: 8px;
                color: #e5e7eb;
                font-family: Menlo;
                font-size: 12px;
            }
            """
        )

    def _fill_camera_table_pending(self) -> None:
        self.camera_table.setRowCount(len(CAMERA_ORDER))
        for row, camera in enumerate(CAMERA_ORDER):
            self.camera_table.setItem(row, 0, QTableWidgetItem(camera))
            self.camera_table.setItem(row, 1, QTableWidgetItem("대기"))
            self.camera_table.setItem(row, 2, QTableWidgetItem(""))
            self.camera_table.setRowHeight(row, 38)

    def choose_take_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "회차 폴더 선택", str(Path.home()))
        if not folder:
            return
        self.take_folder_edit.setText(folder)
        self.output_dir_edit.setText(str(Path(folder) / "outputs"))
        self.timeline_name_edit.setText(f"{Path(folder).name}_9up_preview")
        self.scan_take_folder()

    def choose_output_folder(self) -> None:
        start = self.output_dir_edit.text().strip() or self.take_folder_edit.text().strip() or str(Path.home())
        folder = QFileDialog.getExistingDirectory(self, "XML 저장 폴더 선택", start)
        if folder:
            self.output_dir_edit.setText(folder)

    def choose_synced_xml(self) -> None:
        start = self.output_dir_edit.text().strip() or self.take_folder_edit.text().strip() or str(Path.home())
        path, _selected_filter = QFileDialog.getOpenFileName(self, "In/Out 적용된 Premiere XML 선택", start, "XML (*.xml)")
        if path:
            self.synced_xml_edit.setText(path)

    def scan_take_folder(self) -> None:
        folder = self._take_folder()
        if folder is None:
            return
        statuses = inspect_numbered_media(folder)
        self.camera_table.setRowCount(len(statuses))
        for row, status in enumerate(statuses):
            label = {"ready": "준비됨", "missing": "누락", "duplicate": "중복"}[status.status]
            file_text = status.path.name if status.path else ""
            if status.duplicates:
                file_text += " / 중복: " + ", ".join(path.name for path in status.duplicates)
            self.camera_table.setItem(row, 0, QTableWidgetItem(status.camera))
            self.camera_table.setItem(row, 1, QTableWidgetItem(label))
            self.camera_table.setItem(row, 2, QTableWidgetItem(file_text))
            self.camera_table.setRowHeight(row, 38)

        missing = [status.camera for status in statuses if status.status == "missing"]
        duplicate = [status.camera for status in statuses if status.status == "duplicate"]
        if missing or duplicate:
            self.status_label.setText("확인 필요")
        else:
            self.status_label.setText("9개 감지")
        self._log(f"카메라 스캔 완료. 누락={missing or '없음'}, 중복={duplicate or '없음'}")

    def prepare_premiere_take(self) -> None:
        folder = self._take_folder(required=True)
        if folder is None:
            return
        output_text = self.output_dir_edit.text().strip()
        output_dir = Path(output_text).expanduser() if output_text else folder / "outputs"

        self._run_task(
            "Premiere 9up TC 준비",
            lambda: prepare_premiere_9up_xml(
                folder,
                output_dir=output_dir,
                width=self.width_spin.value(),
                height=self.height_spin.value(),
                open_in_premiere=self.open_premiere_check.isChecked(),
            ),
            self._after_premiere_prepare,
        )

    def prepare_resolve_take(self) -> None:
        folder = self._take_folder(required=True)
        if folder is None:
            return
        timeline_name = self.timeline_name_edit.text().strip() or f"{folder.name}_9up_preview"
        self._run_task(
            "Resolve 회차 준비",
            lambda: prepare_9up_take(
                folder,
                timeline_name=timeline_name,
                width=self.width_spin.value(),
                height=self.height_spin.value(),
                apply_layout=self.apply_layout_check.isChecked(),
            ),
            self._after_resolve_prepare,
        )

    def _after_resolve_prepare(self, result) -> None:
        self.timeline_name_edit.setText(result.timeline_name)
        self.status_label.setText("Resolve 준비 완료")
        self._log(
            "Resolve 회차 준비 완료: "
            f"timeline={result.timeline_name} / bin={result.bin_name} / "
            f"clips={len(result.imported_cameras)} / missing={result.missing_cameras or '없음'}"
        )

    def load_current_resolve_timeline(self) -> None:
        self._run_task(
            "현재 Resolve 타임라인 읽기",
            current_timeline_name,
            lambda name: (self.timeline_name_edit.setText(str(name)), self._log(f"현재 Resolve 타임라인: {name}")),
        )

    def apply_resolve_layout(self) -> None:
        timeline_name = self.timeline_name_edit.text().strip() or DEFAULT_TIMELINE_NAME
        self._run_task(
            "Resolve 9up 적용",
            lambda: apply_9up_layout(timeline_name, width=self.width_spin.value(), height=self.height_spin.value()),
            lambda result: self._log(f"Resolve 9up 적용 완료: applied={len(result.applied)}, skipped={len(result.skipped)}"),
        )

    def _after_premiere_prepare(self, result) -> None:
        self.last_xml_edit.setText(str(result.xml_path))
        self.synced_xml_edit.setText(str(result.xml_path))
        audio_clips = sum(1 for clip in result.clips if clip.audio_channels)
        self.status_label.setText("XML 생성 완료")
        self._log(
            "Premiere XML 생성 완료: "
            f"{result.xml_path} / clips={len(result.clips)} / audio={audio_clips} / "
            f"missing={result.missing_cameras or '없음'} / opened={result.opened}"
        )

    def create_camera_render_sequences(self) -> None:
        source_text = self.synced_xml_edit.text().strip() or self.last_xml_edit.text().strip()
        if not source_text:
            self._warn("In/Out을 잡고 Premiere에서 내보낸 XML을 선택하세요.")
            return
        render_name = self.render_name_edit.text().strip()
        if not render_name:
            self._warn("렌더 이름을 입력하세요. 예: 주행구간01")
            return
        output_text = self.output_dir_edit.text().strip()
        output_dir = Path(output_text).expanduser() if output_text else Path(source_text).expanduser().parent
        self._run_task(
            "카메라별 원본 시퀀스 생성",
            lambda: create_camera_render_sequences_xml(
                Path(source_text),
                render_name,
                output_dir=output_dir,
                mark_in=self.render_in_edit.text(),
                mark_out=self.render_out_edit.text(),
                open_in_premiere=self.open_premiere_check.isChecked(),
            ),
            self._after_camera_render_sequences,
        )

    def _after_camera_render_sequences(self, result) -> None:
        self.last_xml_edit.setText(str(result.xml_path))
        self.status_label.setText("원본 시퀀스 생성 완료")
        range_note = "전체 구간 사용" if result.used_full_range else f"In/Out={result.mark_in}-{result.mark_out}"
        self._log(
            "카메라별 원본 렌더 시퀀스 XML 생성 완료: "
            f"{result.xml_path} / sequences={len(result.sequence_names)} / {range_note} / opened={result.opened}"
        )

    def reveal_last_xml(self) -> None:
        path_text = self.last_xml_edit.text().strip()
        if not path_text:
            self._warn("최근 생성된 XML이 없습니다.")
            return
        path = Path(path_text).expanduser()
        if not path.exists():
            self._warn("XML 파일을 찾을 수 없습니다.")
            return
        subprocess.run(["open", "-R", str(path)], check=False)

    def _take_folder(self, required: bool = False) -> Path | None:
        text = self.take_folder_edit.text().strip()
        if not text:
            if required:
                self._warn("회차 폴더를 먼저 선택하세요.")
            return None
        folder = Path(text).expanduser()
        if not folder.exists() or not folder.is_dir():
            self._warn("존재하는 회차 폴더를 선택하세요.")
            return None
        return folder

    def _run_task(self, title: str, fn: Callable[[], object], on_success: Callable[[object], None]) -> None:
        self._log(f"[시작] {title}")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.setEnabled(False)
        QApplication.processEvents()
        try:
            result = fn()
            self._log(f"[완료] {title}")
            on_success(result)
        except Exception:
            trace = traceback.format_exc()
            self.status_label.setText("오류")
            self._log(f"[오류] {title}\n{trace}")
            QMessageBox.critical(self, title, trace.splitlines()[-1] if trace.splitlines() else trace)
        finally:
            self.setEnabled(True)
            QApplication.restoreOverrideCursor()

    def _warn(self, message: str) -> None:
        self._log(f"[확인 필요] {message}")
        QMessageBox.warning(self, "확인 필요", message)

    def _log(self, text: str) -> None:
        self.log.append(text)


def main() -> None:
    app = QApplication([])
    window = MainWindow()
    window.show()
    app.exec()
