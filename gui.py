# -*- coding: utf-8 -*-
"""
GUI на PyQt5 для решателя задачи трапециевидного раскроя.
Запуск: python gui.py
"""

import sys
import math
import json
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QComboBox, QScrollArea, QFrame,
    QGroupBox, QGridLayout, QSplitter, QMessageBox, QFileDialog
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from solver import Trapezoid, CuttingStockSolver, compute_pattern_length


# --- Цвета стиля ---
STYLE = """
QMainWindow {
    background-color: #1e1e2e;
}
QLabel {
    color: #cdd6f4;
    font-size: 13px;
}
QLineEdit {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #585b70;
    border-radius: 4px;
    padding: 5px 8px;
    font-size: 13px;
    min-height: 24px;
}
QLineEdit:focus {
    border: 1px solid #89b4fa;
}
QPushButton {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 6px;
    padding: 10px 24px;
    font-size: 14px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #74c7ec;
}
QPushButton:pressed {
    background-color: #89dceb;
}
QPushButton:disabled {
    background-color: #45475a;
    color: #6c7086;
}
QPushButton#secondaryBtn {
    background-color: #45475a;
    color: #cdd6f4;
}
QPushButton#secondaryBtn:hover {
    background-color: #585b70;
}
QPushButton#importBtn {
    background-color: #a6e3a1;
    color: #1e1e2e;
}
QPushButton#importBtn:hover {
    background-color: #94e2d5;
}
QComboBox {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #585b70;
    border-radius: 4px;
    padding: 5px 8px;
    font-size: 13px;
    min-height: 24px;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    selection-background-color: #45475a;
    border: 1px solid #585b70;
}
QScrollArea {
    border: 1px solid #45475a;
    border-radius: 6px;
    background-color: #1e1e2e;
}
QGroupBox {
    color: #bac2de;
    font-size: 12px;
    font-weight: bold;
    border: 1px solid #45475a;
    border-radius: 6px;
    margin-top: 12px;
    padding-top: 8px;
    background-color: transparent;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QFrame#resultFrame {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 6px;
}
QScrollBar:vertical {
    background-color: #181825;
    width: 10px;
    border: none;
}
QScrollBar::handle:vertical {
    background-color: #45475a;
    border-radius: 5px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background-color: #585b70;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


class SolverThread(QThread):
    """Фоновый поток для выполнения расчёта, чтобы UI не зависал."""
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, trapezoids, L_max, method):
        super().__init__()
        self.trapezoids = trapezoids
        self.L_max = L_max
        self.method = method

    def run(self):
        try:
            solver = CuttingStockSolver(self.trapezoids, self.L_max)
            patterns, total_boards, iterations = solver.solve(method=self.method)

            production = [0] * len(self.trapezoids)
            for seq, amount in patterns:
                for (idx, _) in seq:
                    production[idx] += amount

            pattern_details = []
            for seq, amount in patterns:
                length, coords = compute_pattern_length(seq, self.trapezoids)
                composition = {}
                for (idx, o) in seq:
                    composition[idx] = composition.get(idx, 0) + 1
                pattern_details.append({
                    'seq': seq,
                    'amount': amount,
                    'length': length,
                    'composition': composition,
                    'coords': coords
                })

            result = {
                'total_boards': total_boards,
                'iterations': iterations,
                'patterns': pattern_details,
                'production': production,
                'trapezoids': self.trapezoids,
                'L_max': self.L_max
            }
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Решатель раскроя — Генерация столбцов")
        self.setMinimumSize(1100, 700)
        self.resize(1400, 800)

        self.trapezoid_rows = []
        self.solver_thread = None

        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)

        # ===========================================
        # ЛЕВАЯ ПАНЕЛЬ — Ввод
        # ===========================================
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        # --- Глобальные параметры ---
        glob_group = QGroupBox("Параметры заготовки")
        glob_grid = QGridLayout(glob_group)
        glob_grid.setSpacing(4)
        glob_grid.setContentsMargins(8, 8, 8, 8)

        glob_grid.addWidget(QLabel("Длина заготовки (L_max), мм:"), 0, 0)
        self.input_L_max = QLineEdit()
        self.input_L_max.setPlaceholderText("Например, 1200")
        glob_grid.addWidget(self.input_L_max, 0, 1)

        glob_grid.addWidget(QLabel("Высота полосы (H), мм:"), 1, 0)
        self.input_H = QLineEdit()
        self.input_H.setPlaceholderText("Например, 80")
        glob_grid.addWidget(self.input_H, 1, 1)

        left_layout.addWidget(glob_group)

        # --- Кол-во деталей + Метод + Импорт ---
        ctrl_group = QGroupBox("Управление")
        ctrl_grid = QGridLayout(ctrl_group)
        ctrl_grid.setSpacing(4)
        ctrl_grid.setContentsMargins(8, 8, 8, 8)

        ctrl_grid.addWidget(QLabel("Кол-во типов деталей (N):"), 0, 0)
        self.input_N = QLineEdit()
        self.input_N.setPlaceholderText("0")
        self.input_N.setFixedWidth(80)
        ctrl_grid.addWidget(self.input_N, 0, 1)

        ctrl_grid.addWidget(QLabel("Метод решения:"), 1, 0)
        self.combo_method = QComboBox()
        self.combo_method.addItems(["Эвристика", "Динамика"])
        self.combo_method.setCurrentIndex(1)
        ctrl_grid.addWidget(self.combo_method, 1, 1)

        btn_row = QHBoxLayout()

        self.btn_generate = QPushButton("Создать строки")
        self.btn_generate.setObjectName("secondaryBtn")
        self.btn_generate.clicked.connect(self._on_generate_rows)
        btn_row.addWidget(self.btn_generate)

        self.btn_import = QPushButton("Импорт JSON")
        self.btn_import.setObjectName("importBtn")
        self.btn_import.clicked.connect(self._on_import_json)
        btn_row.addWidget(self.btn_import)

        ctrl_grid.addLayout(btn_row, 2, 0, 1, 2)

        left_layout.addWidget(ctrl_group)

        #  Строки деталей
        self.rows_group = QGroupBox("Список деталей")
        rows_group_layout = QVBoxLayout(self.rows_group)
        rows_group_layout.setContentsMargins(4, 16, 4, 4)

        header_widget = QWidget()
        header_widget.setStyleSheet("background-color: #1e1e2e;")
        header_widget.setFixedHeight(24)
        header_layout = QGridLayout(header_widget)
        header_layout.setContentsMargins(8, 0, 8, 0)
        header_layout.setSpacing(6)
        
        h_L = QLabel("<b>Длина L_i</b>")
        h_alpha = QLabel("<b>Угол alpha_i, deg</b>")
        h_b = QLabel("<b>Кол-во b_i</b>")
        header_layout.setColumnMinimumWidth(0, 45)
        header_layout.addWidget(h_L, 0, 1)
        header_layout.addWidget(h_alpha, 0, 2)
        header_layout.addWidget(h_b, 0, 3)
        
        rows_group_layout.addWidget(header_widget)

        # Сепаратор
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background-color: #45475a; max-height: 1px;")
        rows_group_layout.addWidget(sep)

        # Скроллируемая область с полями ввода
        self.rows_scroll_content = QWidget()
        self.rows_scroll_content.setStyleSheet("background-color: #1e1e2e;")
        self.rows_layout = QGridLayout(self.rows_scroll_content)
        self.rows_layout.setSpacing(4)
        self.rows_layout.setContentsMargins(8, 2, 8, 8)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setWidget(self.rows_scroll_content)
        self.scroll_area.setMinimumHeight(160)
        self.scroll_area.setMaximumHeight(380)
        self.scroll_area.setStyleSheet("QScrollArea { background-color: #1e1e2e; border: 1px solid #45475a; border-radius: 6px; }")

        rows_group_layout.addWidget(self.scroll_area)
        left_layout.addWidget(self.rows_group, 1)

        # --- Кнопка решить ---
        self.btn_solve = QPushButton("Решить задачу")
        self.btn_solve.setMinimumHeight(36)
        self.btn_solve.clicked.connect(self._on_solve)
        left_layout.addWidget(self.btn_solve)

        # Статус
        self.label_status = QLabel("Готово к работе.")
        self.label_status.setStyleSheet("color: #7f849c; font-style: italic;")
        left_layout.addWidget(self.label_status)

        splitter.addWidget(left_widget)

        # ===========================================
        # ПРАВАЯ ПАНЕЛЬ — Результаты
        # ===========================================
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        result_header = QLabel("Результаты решения")
        result_header.setStyleSheet("font-size: 16px; font-weight: bold; color: #89b4fa;")
        right_layout.addWidget(result_header)

        self.scroll_results = QScrollArea()
        self.scroll_results.setWidgetResizable(True)

        self.results_container = QWidget()
        self.results_container.setStyleSheet("background-color: #1e1e2e;")
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(12, 12, 12, 12)
        self.results_layout.setSpacing(8)

        self.result_placeholder = QLabel("Здесь появятся результаты после решения задачи.\n\n"
                                         "1. Заполните параметры заготовки слева\n"
                                         "2. Укажите количество типов деталей и нажмите «Создать строки»\n"
                                         "3. Заполните параметры каждой детали\n"
                                         "4. Нажмите «Решить задачу»")
        self.result_placeholder.setAlignment(Qt.AlignCenter)
        self.result_placeholder.setStyleSheet("color: #585b70; font-size: 13px;")
        self.results_layout.addWidget(self.result_placeholder)

        self.scroll_results.setWidget(self.results_container)
        right_layout.addWidget(self.scroll_results, 1)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)

    def _on_generate_rows(self):
        """Создаёт N пустых строк ввода параметров деталей."""
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        self.trapezoid_rows.clear()

        try:
            n = int(self.input_N.text())
            if n <= 0 or n > 100:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Ошибка", "Количество деталей должно быть целым числом от 1 до 100.")
            return

        for i in range(n):
            row_num = QLabel(str(i + 1))
            row_num.setAlignment(Qt.AlignCenter)
            row_num.setStyleSheet("color: #9399b2; font-weight: bold;")

            edit_L = QLineEdit()
            edit_L.setPlaceholderText("длина")
            edit_alpha = QLineEdit()
            edit_alpha.setPlaceholderText("угол")
            edit_b = QLineEdit()
            edit_b.setPlaceholderText("кол-во")

            self.rows_layout.addWidget(row_num, i, 0)
            self.rows_layout.addWidget(edit_L, i, 1)
            self.rows_layout.addWidget(edit_alpha, i, 2)
            self.rows_layout.addWidget(edit_b, i, 3)

            row = {'L': edit_L, 'alpha': edit_alpha, 'b': edit_b}
            self.trapezoid_rows.append(row)

    def _on_import_json(self):
        """Импорт JSON-файла с параметрами задачи."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Импорт JSON", "",
            "JSON файлы (*.json);;Все файлы (*)"
        )
        if not file_path:
            return

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if 'L_max' in data:
                self.input_L_max.setText(str(data['L_max']))
            if 'H' in data:
                self.input_H.setText(str(data['H']))

            if 'trapezoids' in data and isinstance(data['trapezoids'], list):
                trapezoids = data['trapezoids']
                n = len(trapezoids)
                self.input_N.setText(str(n))
                self._on_generate_rows()

                for i, t in enumerate(trapezoids):
                    if i >= len(self.trapezoid_rows):
                        break
                    row = self.trapezoid_rows[i]
                    if 'L' in t:
                        row['L'].setText(str(t['L']))
                    if 'alpha' in t:
                        row['alpha'].setText(str(t['alpha']))
                    if 'b' in t:
                        row['b'].setText(str(t['b']))

            self.label_status.setText(f"Импортировано из: {file_path.split('/')[-1]}")
            self.label_status.setStyleSheet("color: #a6e3a1; font-style: italic;")

        except Exception as e:
            QMessageBox.critical(self, "Ошибка импорта", f"Не удалось загрузить файл:\n{e}")

    def _get_method_key(self):
        mapping = {
            "Эвристика": "heuristic",
            "Динамика": "exact",
        }
        return mapping.get(self.combo_method.currentText(), "exact")

    def _on_solve(self):
        """Запуск расчёта."""
        try:
            L_max = float(self.input_L_max.text())
            H = float(self.input_H.text())
            if L_max <= 0 or H <= 0:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Ошибка", "L_max и H должны быть положительными числами.")
            return

        trapezoids = []
        for i, row in enumerate(self.trapezoid_rows):
            try:
                L = float(row['L'].text())
                alpha = float(row['alpha'].text())
                b = int(row['b'].text())
                if L <= 0 or alpha <= 0 or alpha >= 90 or b < 0:
                    raise ValueError
                trapezoids.append(Trapezoid(L, alpha, H, b))
            except ValueError:
                QMessageBox.warning(
                    self, "Ошибка ввода",
                    f"Некорректные данные в строке детали {i + 1}.\n"
                    f"L > 0, 0 < alpha < 90, b - целое >= 0."
                )
                return

        if not trapezoids:
            QMessageBox.warning(self, "Ошибка", "Добавьте хотя бы одну деталь.")
            return

        method = self._get_method_key()

        self.btn_solve.setEnabled(False)
        self.btn_solve.setText("Выполняется расчёт...")
        self.label_status.setText(f"Расчёт методом '{self.combo_method.currentText()}'...")
        self.label_status.setStyleSheet("color: #f9e2af; font-style: italic;")

        self.solver_thread = SolverThread(trapezoids, L_max, method)
        self.solver_thread.finished.connect(self._on_result)
        self.solver_thread.error.connect(self._on_error)
        self.solver_thread.start()

    def _on_result(self, result):
        self.btn_solve.setEnabled(True)
        self.btn_solve.setText("Решить задачу")
        self.label_status.setText(f"Расчёт завершён. Итераций: {result['iterations']}.")
        self.label_status.setStyleSheet("color: #a6e3a1; font-style: italic;")
        self._display_results(result)

    def _on_error(self, error_msg):
        self.btn_solve.setEnabled(True)
        self.btn_solve.setText("Решить задачу")
        self.label_status.setText("Ошибка при расчёте.")
        self.label_status.setStyleSheet("color: #f38ba8; font-style: italic;")
        QMessageBox.critical(self, "Ошибка расчёта", error_msg)

    def _display_results(self, result):
        """Отображение результатов в правой панели."""
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        total_boards = result['total_boards']
        L_max = result['L_max']
        trapezoids = result['trapezoids']
        production = result['production']
        patterns = result['patterns']
        iterations = result['iterations']

        # --- Заголовок ---
        header = QLabel(
            f"ИТОГО ТРЕБУЕТСЯ ЗАГОТОВОК: {total_boards} шт.\n"
            f"(размер заготовки: {L_max} мм)  |  Итераций: {iterations}"
        )
        header.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #a6e3a1; "
            "background-color: #1e1e2e; border: 2px solid #a6e3a1; "
            "border-radius: 6px; padding: 10px;"
        )
        header.setWordWrap(True)
        self.results_layout.addWidget(header)

        # --- Баланс производства ---
        balance_title = QLabel("Сводный баланс производства:")
        balance_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #f9e2af; margin-top: 8px;")
        self.results_layout.addWidget(balance_title)

        for i, t in enumerate(trapezoids):
            ordered = t.b
            made = production[i]
            over = made - ordered
            if over == 0:
                status = "[Точно в заказ]"
                color = "#a6e3a1"
            elif over > 0:
                status = f"(Излишек на склад: {over} шт.)"
                color = "#f9e2af"
            else:
                status = f"(НЕДОБОР: {abs(over)} шт.)"
                color = "#f38ba8"

            line = QLabel(
                f"  Деталь Тип {i}:  L={t.L} мм, alpha={math.degrees(t.alpha):.1f} deg  |  "
                f"Заказано {ordered} шт.  |  Изготовлено {made} шт.  ->  {status}"
            )
            line.setStyleSheet(f"color: {color}; font-size: 12px; padding-left: 12px;")
            self.results_layout.addWidget(line)

        # --- Разделитель ---
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background-color: #45475a; max-height: 2px;")
        self.results_layout.addWidget(sep)

        # --- Планы распила ---
        plans_title = QLabel("Планы распила:")
        plans_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #cba6f7; margin-top: 4px;")
        self.results_layout.addWidget(plans_title)

        for i, pd in enumerate(patterns):
            plan_frame = QFrame()
            plan_frame.setStyleSheet(
                "QFrame { background-color: #1e1e2e; border: 1px solid #313244; "
                "border-radius: 6px; padding: 6px; }"
            )
            plan_frame_layout = QVBoxLayout(plan_frame)
            plan_frame_layout.setContentsMargins(10, 8, 10, 8)
            plan_frame_layout.setSpacing(4)

            waste = L_max - pd['length']
            waste_pct = (waste / L_max * 100) if L_max > 0 else 0
            title = QLabel(
                f"План распила №{i + 1} -- применить к {pd['amount']} заготовкам:"
            )
            title.setStyleSheet("font-size: 13px; font-weight: bold; color: #89b4fa;")
            plan_frame_layout.addWidget(title)

            comp_parts = []
            for k, v in sorted(pd['composition'].items()):
                comp_parts.append(f"Деталь Типа {k} (*{v} шт.)")
            comp_text = ", ".join(comp_parts)
            comp_label = QLabel(f"  -> Состав плана: {comp_text}")
            comp_label.setStyleSheet("font-size: 12px; color: #cdd6f4; padding-left: 8px;")
            plan_frame_layout.addWidget(comp_label)

            detail_label = QLabel(
                f"  -> Полезная длина укладки: {pd['length']:.1f} мм  "
                f"(Остаток в обрезь: {waste:.1f} мм, {waste_pct:.1f}%)"
            )
            detail_label.setStyleSheet("font-size: 12px; color: #bac2de; padding-left: 8px;")
            plan_frame_layout.addWidget(detail_label)

            orient_parts = []
            for idx_o in pd['seq']:
                idx, o = idx_o
                o_str = "v" if o == 0 else "^"
                orient_parts.append(f"{o_str}Тип{idx}")
            orient_text = " -> ".join(orient_parts)
            geo_label = QLabel(f"  -> Последовательность: {orient_text}")
            geo_label.setStyleSheet("font-size: 11px; color: #6c7086; padding-left: 8px;")
            plan_frame_layout.addWidget(geo_label)

            self.results_layout.addWidget(plan_frame)

        self.results_layout.addStretch()
        self.scroll_results.verticalScrollBar().setValue(0)


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
