import os
import glob
import json
import time
from solver import Trapezoid, CuttingStockSolver

def run_benchmarks(test_dir="."):
    test_files = sorted(glob.glob(os.path.join(test_dir, "test*.json")))
    if not test_files:
        print("Тестовые файлы не найдены!")
        return

    print("| Имя теста | L_max | Деталей | Заготовок (Эвристика) | Время (Эвристика) | Заготовок (Динамика) | Время (Динамика) |")
    print("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")

    for file_path in test_files:
        filename = os.path.basename(file_path)
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        L_max = data['L_max']
        H = data['H']
        trapezoids = [Trapezoid(t['L'], t['alpha'], H, t['b']) for t in data['trapezoids']]
        total_items = sum(t.b for t in trapezoids)

        solver_heur = CuttingStockSolver(trapezoids, L_max)
        start_time = time.time()
        _, total_boards_heur, _ = solver_heur.solve(method="heuristic")
        time_heur = time.time() - start_time

        solver_exact = CuttingStockSolver(trapezoids, L_max)
        start_time = time.time()
        _, total_boards_exact, _ = solver_exact.solve(method="exact")
        time_exact = time.time() - start_time

        print(f"| {filename} | {L_max} | {total_items} шт. | {total_boards_heur} шт. | {time_heur:.3f} сек | {total_boards_exact} шт. | {time_exact:.3f} сек |")

if __name__ == "__main__":
    print("Запуск автоматического тестирования алгоритмов...")
    run_benchmarks("./Tests")
