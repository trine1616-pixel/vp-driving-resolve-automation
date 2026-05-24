from __future__ import annotations

import traceback
import subprocess
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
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
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .config import DEFAULT_HEIGHT, DEFAULT_SYNC_REFERENCE_CAMERA, DEFAULT_TIMELINE_NAME, DEFAULT_WIDTH
from .layout import apply_9up_layout
from .media import inspect_numbered_media
from .premiere import export_premiere_xml
from .premiere_prepare import prepare_premiere_9up_xml
from .rendering import (
    current_timeline_name,
    queue_segments_for_render,
    segment_from_current_mark,
)
from .segments import (
    CURRENT_RENDER_SETTINGS,
    Segment,
    load_segments,
    save_segments,
    segments_file_for_take,
)
from .take import prepare_9up_take


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("VP Driving Resolve Automation")
        self.resize(1280, 820)
        self.setMinimumSize(1180, 760)

        self.segments: list[Segment] = []
        self._build_ui()
        self._apply_style()
        self._log("준비되었습니다. Resolve 프로젝트를 열고 회차 폴더를 선택하세요.")

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("VP Driving Resolve Automation")
        title.setObjectName("Title")
        subtitle = QLabel("회차 준비, 9up 레이아웃, 프리뷰 렌더, Premiere 전달용 XML을 한 곳에서 관리합니다.")
        subtitle.setObjectName("Subtitle")
        title_box = QVBoxLayout()
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box, 1)
        self.resolve_status = QLabel("Resolve: 확인 전")
        self.resolve_status.setObjectName("Pill")
        header.addWidget(self.resolve_status)
        outer.addLayout(header)

        grid = QGridLayout()
        grid.setSpacing(14)
        outer.addLayout(grid, 1)

        grid.addWidget(self._build_take_panel(), 0, 0)
        grid.addWidget(self._build_sync_panel(), 0, 1)
        grid.addWidget(self._build_segments_panel(), 1, 0, 1, 2)
        grid.addWidget(self._build_render_panel(), 0, 2, 2, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        grid.setRowStretch(1, 1)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setObjectName("Log")
        self.log.setMinimumHeight(120)
        outer.addWidget(self.log)

    def _build_take_panel(self) -> QGroupBox:
        group = QGroupBox("회차 준비")
        layout = QVBoxLayout(group)

        folder_row = QHBoxLayout()
        self.take_folder_edit = QLineEdit()
        self.take_folder_edit.setPlaceholderText("번호가 붙은 9개 카메라 클립 폴더")
        browse = QPushButton("폴더 선택")
        browse.clicked.connect(self.choose_take_folder)
        scan = QPushButton("스캔")
        scan.clicked.connect(self.scan_take_folder)
        folder_row.addWidget(self.take_folder_edit, 1)
        folder_row.addWidget(browse)
        folder_row.addWidget(scan)
        layout.addLayout(folder_row)

        form = QFormLayout()
        self.take_timeline_edit = QLineEdit(DEFAULT_TIMELINE_NAME)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(320, 16384)
        self.width_spin.setValue(DEFAULT_WIDTH)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(240, 16384)
        self.height_spin.setValue(DEFAULT_HEIGHT)
        resolution_row = QHBoxLayout()
        resolution_row.addWidget(self.width_spin)
        resolution_row.addWidget(QLabel("x"))
        resolution_row.addWidget(self.height_spin)
        form.addRow("타임라인 이름", self.take_timeline_edit)
        form.addRow("해상도", resolution_row)
        layout.addLayout(form)

        self.apply_layout_check = QCheckBox("준비 후 9up 레이아웃 바로 적용")
        self.apply_layout_check.setChecked(True)
        layout.addWidget(self.apply_layout_check)

        self.camera_table = QTableWidget(0, 3)
        self.camera_table.setHorizontalHeaderLabels(["카메라", "상태", "파일"])
        self.camera_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.camera_table.verticalHeader().setVisible(False)
        self.camera_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.camera_table, 1)

        resolve_prepare = QPushButton("Resolve 회차 준비")
        resolve_prepare.setObjectName("Primary")
        resolve_prepare.clicked.connect(self.prepare_take)
        layout.addWidget(resolve_prepare)

        premiere_help = QLabel("타임코드 기준 9트랙 싱크 + 9up 프리뷰 시퀀스를 Premiere용으로 만듭니다.")
        premiere_help.setObjectName("Help")
        layout.addWidget(premiere_help)

        premiere_prepare = QPushButton("Premiere 회차 준비")
        premiere_prepare.setObjectName("Primary")
        premiere_prepare.clicked.connect(self.prepare_premiere_take)
        layout.addWidget(premiere_prepare)
        return group

    def _build_sync_panel(self) -> QGroupBox:
        group = QGroupBox("싱크 / 레이아웃")
        layout = QVBoxLayout(group)

        note = QLabel(
            "1. 회차 타임라인 준비 후 Resolve에서 클립 전체 선택\n"
            "2. Clip > Auto Align Clips > Based on Waveform 실행\n"
            f"3. 기준 카메라는 {DEFAULT_SYNC_REFERENCE_CAMERA}입니다. 싱크 확인 후 9up 배치를 적용"
        )
        note.setObjectName("Help")
        layout.addWidget(note)

        self.layout_timeline_edit = QLineEdit(DEFAULT_TIMELINE_NAME)
        layout.addWidget(QLabel("레이아웃 적용 타임라인"))
        layout.addWidget(self.layout_timeline_edit)

        buttons = QHBoxLayout()
        current = QPushButton("현재 Resolve 타임라인 읽기")
        current.clicked.connect(self.load_current_timeline_name)
        layout_button = QPushButton("9up 레이아웃 적용")
        layout_button.setObjectName("Primary")
        layout_button.clicked.connect(self.apply_layout)
        buttons.addWidget(current)
        buttons.addWidget(layout_button)
        layout.addLayout(buttons)

        map_box = QFrame()
        map_box.setObjectName("GridMap")
        map_layout = QGridLayout(map_box)
        positions = [
            ["10", "12", "02"],
            ["09", "14", "03"],
            ["08", "06", "04"],
        ]
        for y, row in enumerate(positions):
            for x, camera in enumerate(row):
                label = QLabel(camera)
                label.setAlignment(Qt.AlignCenter)
                label.setObjectName("GridCell")
                map_layout.addWidget(label, y, x)
        layout.addWidget(map_box, 1)
        return group

    def _build_segments_panel(self) -> QGroupBox:
        group = QGroupBox("사용 구간")
        layout = QVBoxLayout(group)

        controls = QHBoxLayout()
        self.segment_name_edit = QLineEdit()
        self.segment_name_edit.setPlaceholderText("구간명 예: 출발_01")
        add = QPushButton("현재 In/Out 추가")
        add.setObjectName("Primary")
        add.clicked.connect(self.add_current_segment)
        delete = QPushButton("삭제")
        delete.clicked.connect(self.delete_selected_segment)
        up = QPushButton("위로")
        up.clicked.connect(lambda: self.move_segment(-1))
        down = QPushButton("아래로")
        down.clicked.connect(lambda: self.move_segment(1))
        controls.addWidget(QLabel("구간명"))
        controls.addWidget(self.segment_name_edit, 1)
        controls.addWidget(add)
        controls.addWidget(delete)
        controls.addWidget(up)
        controls.addWidget(down)
        layout.addLayout(controls)

        self.segment_table = QTableWidget(0, 6)
        self.segment_table.setHorizontalHeaderLabels(["#", "구간명", "In", "Out", "길이", "타임라인"])
        self.segment_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.segment_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.segment_table.verticalHeader().setVisible(False)
        self.segment_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.segment_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.segment_table, 1)
        return group

    def _build_render_panel(self) -> QGroupBox:
        group = QGroupBox("출력")
        layout = QVBoxLayout(group)

        render_row = QHBoxLayout()
        self.render_dir_edit = QLineEdit()
        self.render_dir_edit.setPlaceholderText("출력 저장 폴더")
        render_browse = QPushButton("선택")
        render_browse.clicked.connect(self.choose_render_folder)
        render_row.addWidget(self.render_dir_edit, 1)
        render_row.addWidget(render_browse)
        layout.addLayout(render_row)

        xml_help = QLabel("Premiere 실제 렌더용: 싱크된 Resolve 타임라인을 FCP 7 XML로 내보냅니다.")
        xml_help.setObjectName("Help")
        layout.addWidget(xml_help)

        xml_button = QPushButton("Premiere XML 내보내기")
        xml_button.setObjectName("Primary")
        xml_button.clicked.connect(self.export_premiere_xml)
        layout.addWidget(xml_button)

        self.last_premiere_xml_edit = QLineEdit()
        self.last_premiere_xml_edit.setReadOnly(True)
        self.last_premiere_xml_edit.setPlaceholderText("최근 생성된 Premiere XML")
        layout.addWidget(self.last_premiere_xml_edit)

        reveal_button = QPushButton("Finder에서 보기")
        reveal_button.clicked.connect(self.reveal_last_premiere_xml)
        layout.addWidget(reveal_button)

        preview_label = QLabel("Resolve 9up 프리뷰 렌더")
        preview_label.setObjectName("SectionLabel")
        layout.addWidget(preview_label)

        self.render_preset_combo = QComboBox()
        self.render_preset_combo.setEditable(True)
        self.render_preset_combo.addItem(CURRENT_RENDER_SETTINGS)
        layout.addWidget(QLabel("프리뷰 렌더 프리셋"))
        layout.addWidget(self.render_preset_combo)

        self.start_render_check = QCheckBox("프리뷰 큐 등록 후 바로 렌더 시작")
        self.start_render_check.setChecked(False)
        layout.addWidget(self.start_render_check)

        filename_hint = QLabel("{take_name}_{segment_index}_{segment_name}_9up_preview")
        filename_hint.setObjectName("Help")
        layout.addWidget(filename_hint)

        queue = QPushButton("전체 구간 9up 프리뷰 렌더 큐 등록")
        queue.setObjectName("Primary")
        queue.clicked.connect(self.queue_render_jobs)
        layout.addWidget(queue)
        layout.addStretch(1)
        return group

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
            QLineEdit, QSpinBox, QComboBox {
                background: #101318;
                border: 1px solid #3d4654;
                border-radius: 6px;
                padding: 7px;
                color: #f4f7fb;
            }
            QPushButton {
                background: #303642;
                border: 1px solid #424b59;
                border-radius: 6px;
                padding: 8px 12px;
                font-weight: 650;
            }
            QPushButton:hover { background: #3b4452; }
            QPushButton#Primary { background: #2563eb; border-color: #2563eb; color: white; }
            QPushButton#Primary:hover { background: #1d4ed8; }
            QLabel#Title { font-size: 24px; font-weight: 800; }
            QLabel#Subtitle, QLabel#Help { color: #b9c2cf; line-height: 145%; }
            QLabel#SectionLabel { color: #f4f7fb; font-weight: 800; margin-top: 12px; }
            QLabel#Pill {
                background: #20242b;
                border: 1px solid #343b46;
                border-radius: 12px;
                padding: 8px 12px;
                color: #b9c2cf;
            }
            QFrame#GridMap { background: #151a21; border: 1px solid #343b46; border-radius: 8px; }
            QLabel#GridCell { background: #2a303a; border-radius: 6px; font-size: 20px; font-weight: 800; }
            QTableWidget {
                background: #11151b;
                alternate-background-color: #171c24;
                gridline-color: #303846;
                border: 1px solid #343b46;
                border-radius: 6px;
            }
            QHeaderView::section { background: #29303a; color: #f4f7fb; padding: 6px; border: none; }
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

    def choose_take_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "회차 폴더 선택", str(Path.home()))
        if not folder:
            return
        self.take_folder_edit.setText(folder)
        take_name = Path(folder).name
        self.take_timeline_edit.setText(f"{take_name}_9up_preview")
        self.layout_timeline_edit.setText(f"{take_name}_9up_preview")
        self.render_dir_edit.setText(str(Path(folder) / "outputs"))
        self.scan_take_folder()
        self.load_segments_for_take()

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
        missing = [s.camera for s in statuses if s.status == "missing"]
        duplicate = [s.camera for s in statuses if s.status == "duplicate"]
        self._log(f"카메라 스캔 완료. 누락={missing or '없음'}, 중복={duplicate or '없음'}")

    def load_segments_for_take(self) -> None:
        folder = self._take_folder()
        if folder is None:
            return
        path = segments_file_for_take(folder, folder.name)
        self.segments = load_segments(path)
        self._refresh_segment_table()
        self._log(f"구간 파일 로드: {path} ({len(self.segments)}개)")

    def save_segments_for_take(self) -> None:
        folder = self._take_folder()
        if folder is None:
            return
        timeline_name = self.layout_timeline_edit.text().strip() or DEFAULT_TIMELINE_NAME
        path = segments_file_for_take(folder, folder.name)
        save_segments(path, folder.name, timeline_name, self.segments)
        self._log(f"구간 저장: {path}")

    def choose_render_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "출력 저장 폴더 선택", self.render_dir_edit.text() or str(Path.home()))
        if folder:
            self.render_dir_edit.setText(folder)

    def prepare_take(self) -> None:
        folder = self._take_folder(required=True)
        if folder is None:
            return
        timeline_name = self.take_timeline_edit.text().strip() or folder.name
        self._run_task(
            "회차 타임라인 준비",
            lambda: prepare_9up_take(
                folder,
                timeline_name=timeline_name,
                width=self.width_spin.value(),
                height=self.height_spin.value(),
                apply_layout=self.apply_layout_check.isChecked(),
            ),
            lambda result: self._after_prepare(result),
        )

    def prepare_premiere_take(self) -> None:
        folder = self._take_folder(required=True)
        if folder is None:
            return
        target_text = self.render_dir_edit.text().strip()
        target = Path(target_text).expanduser() if target_text else folder / "outputs"
        self._run_task(
            "Premiere 회차 준비",
            lambda: prepare_premiere_9up_xml(
                folder,
                output_dir=target,
                width=self.width_spin.value(),
                height=self.height_spin.value(),
                open_in_premiere=True,
            ),
            self._after_premiere_prepare,
        )

    def _after_premiere_prepare(self, result) -> None:
        self.last_premiere_xml_edit.setText(str(result.xml_path))
        self._log(
            "Premiere 회차 준비 완료: "
            f"{result.xml_path} / clips={len(result.clips)} / "
            f"missing={result.missing_cameras or '없음'} / opened={result.opened}"
        )

    def _after_prepare(self, result) -> None:
        self.layout_timeline_edit.setText(result.timeline_name)
        self.resolve_status.setText("Resolve: 준비 완료")
        self._log(f"완료: {result.timeline_name}, bin={result.bin_name}, imported={result.imported_cameras}, missing={result.missing_cameras}")

    def load_current_timeline_name(self) -> None:
        self._run_task(
            "현재 타임라인 읽기",
            current_timeline_name,
            lambda name: (self.layout_timeline_edit.setText(str(name)), self._log(f"현재 타임라인: {name}")),
        )

    def apply_layout(self) -> None:
        timeline_name = self.layout_timeline_edit.text().strip() or DEFAULT_TIMELINE_NAME
        self._run_task(
            "9up 레이아웃 적용",
            lambda: apply_9up_layout(timeline_name, width=self.width_spin.value(), height=self.height_spin.value()),
            lambda result: self._log(f"9up 적용 완료: applied={len(result.applied)}, skipped={len(result.skipped)}"),
        )

    def add_current_segment(self) -> None:
        folder = self._take_folder(required=True)
        if folder is None:
            return
        segment_name = self.segment_name_edit.text().strip() or f"segment_{len(self.segments) + 1:02d}"
        preset = self.render_preset_combo.currentText().strip() or CURRENT_RENDER_SETTINGS
        timeline_name = self.layout_timeline_edit.text().strip() or DEFAULT_TIMELINE_NAME
        self._run_task(
            "현재 In/Out 추가",
            lambda: segment_from_current_mark(folder.name, segment_name, preset, timeline_name=timeline_name),
            self._after_add_segment,
        )

    def _after_add_segment(self, segment: Segment) -> None:
        self.segments.append(segment)
        self.segment_name_edit.clear()
        self._refresh_segment_table()
        self.save_segments_for_take()
        self._log(f"구간 추가: {segment.segment_name} ({segment.in_timecode} - {segment.out_timecode})")

    def delete_selected_segment(self) -> None:
        row = self.segment_table.currentRow()
        if row < 0 or row >= len(self.segments):
            return
        removed = self.segments.pop(row)
        self._refresh_segment_table()
        self.save_segments_for_take()
        self._log(f"구간 삭제: {removed.segment_name}")

    def move_segment(self, offset: int) -> None:
        row = self.segment_table.currentRow()
        target = row + offset
        if row < 0 or target < 0 or target >= len(self.segments):
            return
        self.segments[row], self.segments[target] = self.segments[target], self.segments[row]
        self._refresh_segment_table()
        self.segment_table.selectRow(target)
        self.save_segments_for_take()

    def queue_render_jobs(self) -> None:
        if not self.segments:
            self._warn("프리뷰 렌더할 구간이 없습니다.")
            return
        target_text = self.render_dir_edit.text().strip()
        if not target_text:
            self._warn("출력 저장 폴더를 선택하세요.")
            return
        target = Path(target_text).expanduser()
        self._run_task(
            "9up 프리뷰 렌더 큐 등록",
            lambda: queue_segments_for_render(
                self.segments,
                target,
                width=self.width_spin.value(),
                height=self.height_spin.value(),
                start_rendering=self.start_render_check.isChecked(),
            ),
            lambda result: self._log(f"9up 프리뷰 렌더 큐 등록 완료: jobs={result.job_ids}, started={result.started}"),
        )

    def export_premiere_xml(self) -> None:
        target_text = self.render_dir_edit.text().strip()
        if not target_text:
            self._warn("출력 저장 폴더를 선택하세요.")
            return
        folder = self._take_folder()
        take_name = folder.name if folder else self.layout_timeline_edit.text().strip()
        timeline_name = self.layout_timeline_edit.text().strip() or DEFAULT_TIMELINE_NAME
        target = Path(target_text).expanduser()
        self._run_task(
            "Premiere XML 내보내기",
            lambda: export_premiere_xml(timeline_name, target, take_name),
            lambda result: self._after_resolve_premiere_export(result),
        )

    def _after_resolve_premiere_export(self, result) -> None:
        self.last_premiere_xml_edit.setText(str(result.path))
        self._log(f"Premiere XML 내보내기 완료: {result.path} ({result.format_name})")

    def reveal_last_premiere_xml(self) -> None:
        path_text = self.last_premiere_xml_edit.text().strip()
        if not path_text:
            self._warn("최근 생성된 Premiere XML이 없습니다.")
            return
        path = Path(path_text).expanduser()
        if not path.exists():
            self._warn("Premiere XML 파일을 찾을 수 없습니다.")
            return
        subprocess.run(["open", "-R", str(path)], check=False)

    def _refresh_segment_table(self) -> None:
        self.segment_table.setRowCount(len(self.segments))
        for row, segment in enumerate(self.segments):
            values = [
                str(row + 1),
                segment.segment_name,
                segment.in_timecode,
                segment.out_timecode,
                segment.duration,
                segment.timeline_name,
            ]
            for col, value in enumerate(values):
                self.segment_table.setItem(row, col, QTableWidgetItem(value))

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
            self.resolve_status.setText("Resolve: 오류")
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
