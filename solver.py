import math
import json
import sys
import argparse
import pulp

class Trapezoid:
    def __init__(self, L, alpha_deg, H, b=0):
        self.L = L
        self.alpha = math.radians(alpha_deg)
        self.H = H
        self.b = b
        self.d = H / math.tan(self.alpha)
        self.l = L - 2 * self.d

def compute_pattern_length(sequence, trapezoids):
    xb = 0.0 
    xt = 0.0 
    coords = []
    
    for (idx, o) in sequence:
        t = trapezoids[idx]
        if o == 0:
            x = max(xb, xt - t.d)
            new_xb = x + t.L
            new_xt = x + t.L - t.d
            points = {"bottom_left": x, "bottom_right": x + t.L, "top_left": x + t.d, "top_right": x + t.L - t.d}
        else:
            x = max(xb - t.d, xt)
            new_xb = x + t.L - t.d
            new_xt = x + t.L
            points = {"bottom_left": x + t.d, "bottom_right": x + t.L - t.d, "top_left": x, "top_right": x + t.L}
            
        coords.append({'idx': idx, 'o': o, 'x_start': x, 'xb_new': new_xb, 'xt_new': new_xt, 'points': points})
        xb, xt = new_xb, new_xt
        
    return max(xb, xt), coords

class ColumnGenerator:
    def __init__(self, trapezoids, L_max, scale=10): # Увеличил scale до 10 для большей точности
        self.trapezoids = trapezoids
        self.L_max = L_max
        self.SCALE = scale
        
        self.L_scaled = int(round((self.L_max - 1e-4) * self.SCALE))
        self.items_scaled = [(int(round(t.L * self.SCALE)), int(round(t.d * self.SCALE))) for t in self.trapezoids]

    def solve_subproblem_exact(self, pi):
        L_scaled = self.L_scaled
        items = self.items_scaled

        active = {(0, 0): 0.0}
        parents = {}
        best_state = None
        best_val = 0.0

        min_len = min(L for L, _ in items) if items else 1
        max_depth = max(1, L_scaled // max(1, min_len) + 1)

        for _ in range(max_depth):
            next_states = {}
            next_get = next_states.get 

            for (xb, delta), val in active.items():
                for i, (L_i, d_i) in enumerate(items):
                    pi_i = pi[i]

                    # Ориентация 0
                    x_start0 = (xb + delta - d_i) if delta > d_i else xb
                    new_xb0 = x_start0 + L_i
                    new_xt0 = x_start0 + L_i - d_i

                    if new_xb0 <= L_scaled and new_xt0 <= L_scaled:
                        state0 = (new_xb0, new_xt0 - new_xb0)
                        new_val0 = val + pi_i

                        if new_val0 > next_get(state0, -1.0):
                            next_states[state0] = new_val0
                            parents[state0] = ((xb, delta), (i, 0))
                            if new_val0 > best_val:
                                best_val = new_val0
                                best_state = state0

                    # Ориентация 1
                    x_start1 = (xb + delta) if delta > -d_i else (xb - d_i)
                    new_xb1 = x_start1 + L_i - d_i
                    new_xt1 = x_start1 + L_i

                    if new_xb1 <= L_scaled and new_xt1 <= L_scaled:
                        state1 = (new_xb1, new_xt1 - new_xb1)
                        new_val1 = val + pi_i

                        if new_val1 > next_get(state1, -1.0):
                            next_states[state1] = new_val1
                            parents[state1] = ((xb, delta), (i, 1))
                            if new_val1 > best_val:
                                best_val = new_val1
                                best_state = state1

            if not next_states:
                break
            active = next_states

        if best_state is None:
            return 0.0, []

        seq = []
        state = best_state
        while state != (0, 0):
            prev_state, move = parents[state]
            seq.append(move)
            state = prev_state

        seq.reverse()
        return best_val, seq

    def solve_subproblem_heuristic(self, pi):
        xb, xt = 0.0, 0.0
        pattern = []
        total_val = 0.0
        
        while True:
            best_ratio = -1.0
            best_choice = None
            best_update = None
            
            for i, t in enumerate(self.trapezoids):
                for o in (0, 1):
                    if o == 0:
                        x = max(xb, xt - t.d)
                        new_xb = x + t.L
                        new_xt = x + t.L - t.d
                    else:
                        x = max(xb - t.d, xt)
                        new_xb = x + t.L - t.d
                        new_xt = x + t.L
                    
                    max_len = max(new_xb, new_xt)
                    if max_len <= self.L_max:
                        added_len = max_len - max(xb, xt)
                        ratio = pi[i] / (added_len + 1e-6) 
                        if ratio > best_ratio:
                            best_ratio = ratio
                            best_choice = (i, o)
                            best_update = (new_xb, new_xt)
            
            if best_choice is not None and pi[best_choice[0]] > 0:
                pattern.append(best_choice)
                total_val += pi[best_choice[0]]
                xb, xt = best_update
            else:
                break
                
        return total_val, pattern


class CuttingStockSolver:
    def __init__(self, trapezoids, L_max):
        self.trapezoids = trapezoids
        self.L_max = L_max
        self.generator = ColumnGenerator(trapezoids, L_max)
        
    def solve(self, method="exact"):
        K = len(self.trapezoids)
        demands = [t.b for t in self.trapezoids]
        
        patterns = []
        pattern_signatures = set() 
        
        # ИСПРАВЛЕНИЕ 1: Жадное заполнение стартового пула
        for i in range(K):
            t = self.trapezoids[i]
            seq = []
            xb, xt = 0.0, 0.0
            counts = [0] * K
            
            while True:
                x0 = max(xb, xt - t.d)
                n_xb0 = x0 + t.L
                n_xt0 = x0 + t.L - t.d
                
                x1 = max(xb - t.d, xt)
                n_xb1 = x1 + t.L - t.d
                n_xt1 = x1 + t.L
                
                v0 = max(n_xb0, n_xt0) <= self.L_max
                v1 = max(n_xb1, n_xt1) <= self.L_max
                
                if v0 and v1:
                    if max(n_xb0, n_xt0) <= max(n_xb1, n_xt1):
                        seq.append((i, 0)); counts[i] += 1; xb, xt = n_xb0, n_xt0
                    else:
                        seq.append((i, 1)); counts[i] += 1; xb, xt = n_xb1, n_xt1
                elif v0:
                    seq.append((i, 0)); counts[i] += 1; xb, xt = n_xb0, n_xt0
                elif v1:
                    seq.append((i, 1)); counts[i] += 1; xb, xt = n_xb1, n_xt1
                else:
                    break
                    
            if not seq:
                seq = [(i, 0)]; counts[i] = 1
                
            sig = tuple(counts)
            if sig not in pattern_signatures:
                pattern_signatures.add(sig)
                patterns.append({'seq': seq, 'counts': counts})
            
        iteration = 0
        
        while True:
            iteration += 1
            prob = pulp.LpProblem("Master_Relaxed", pulp.LpMinimize)
            y = [pulp.LpVariable(f"y_{p}", lowBound=0) for p in range(len(patterns))]
            
            for i in range(K):
                prob += (pulp.lpSum(patterns[p]['counts'][i] * y[p] for p in range(len(patterns))) >= demands[i], f"Demand_{i}")
                    
            prob += pulp.lpSum(y)
            prob.solve(pulp.PULP_CBC_CMD(msg=False))
            
            if prob.status != pulp.LpStatusOptimal:
                break
            
            # ИСПРАВЛЕНИЕ 2: Безопасное чтение двойственных оценок (модуль)
            pi = []
            for i in range(K):
                raw_pi = prob.constraints[f"Demand_{i}"].pi
                pi_val = abs(raw_pi) if raw_pi is not None else 0.0
                pi.append(pi_val)
                
            if all(p < 1e-6 for p in pi):
                print("[СИГНАЛ] Оценки равны нулю. CG завершен.")
                break
            
            if method == "heuristic":
                val, seq = self.generator.solve_subproblem_heuristic(pi)
            elif method == "exact":
                val, seq = self.generator.solve_subproblem_exact(pi)
            
            if val <= 1.0 + 1e-5 or not seq:
                break
                
            counts = [0] * K
            for (idx, o) in seq:
                counts[idx] += 1
                
            sig = tuple(counts)
            if sig in pattern_signatures:
                break
                
            pattern_signatures.add(sig)
            patterns.append({'seq': seq, 'counts': counts})
            
        prob_int = pulp.LpProblem("Master_Integer", pulp.LpMinimize)
        y_int = [pulp.LpVariable(f"y_int_{p}", lowBound=0, cat=pulp.LpInteger) for p in range(len(patterns))]
        
        for i in range(K):
            prob_int += (pulp.lpSum(patterns[p]['counts'][i] * y_int[p] for p in range(len(patterns))) >= demands[i])
                
        prob_int += pulp.lpSum(y_int)
        prob_int.solve(pulp.PULP_CBC_CMD(msg=False))
        
        if prob_int.status != pulp.LpStatusOptimal:
            if prob_int.status in (pulp.LpStatusInfeasible, pulp.LpStatusNotSolved):
                return [], 0, iteration
        
        res_patterns = []
        for p in range(len(patterns)):
            amount = int(round(pulp.value(y_int[p])))
            if amount > 0:
                res_patterns.append((patterns[p]['seq'], amount))
                
        return res_patterns, int(round(pulp.value(prob_int.objective))), iteration

def print_human_output(trapezoids, patterns, total_boards, L_max):
    print("\n" + "="*60)
    print("        ОТЧЕТ ПО РАСКРОЮ (ДЛЯ МЕНЕДЖЕРА И КЛИЕНТА)        ")
    print("="*60)
    print(f"ИТОГО ТРЕБУЕТСЯ ЗАГОТОВОК: {total_boards} шт. (размер заготовки: {L_max} мм)")
    print("-"*60)
    
    for i, (seq, amount) in enumerate(patterns):
        length, _ = compute_pattern_length(seq, trapezoids)
        print(f"План распила №{i+1} — применить к {amount} заготовкам:")
        composition = {}
        for (idx, _) in seq:
            composition[idx] = composition.get(idx, 0) + 1
        comp_str = ", ".join([f"Деталь Типа {k} (x{v} шт.)" for k, v in composition.items()])
        print(f"  -> Состав плана: {comp_str}")
        print(f"  -> Полезная длина укладки: {length:.1f} мм (Остаток в обрезь: {L_max - length:.1f} мм)\n")

    print("-"*60)
    print("Сводный баланс производства:")
    production = [0] * len(trapezoids)
    for seq, amount in patterns:
        for (idx, _) in seq:
            production[idx] += amount
            
    for i, t in enumerate(trapezoids):
        over = production[i] - t.b
        over_str = f"(Излишек на склад: {over} шт.)" if over > 0 else "[Точно в заказ]"
        print(f"  Деталь Тип {i}: Заказано {t.b} шт. | Изготовлено {production[i]} шт. -> {over_str}")
    print("="*60)

def print_engineer_output(trapezoids, patterns, total_boards, L_max, iterations):
    print("\n" + "#"*70)
    print("        ИНЖЕНЕРНО-ТЕХНОЛОГИЧЕСКАЯ СПЕЦИФИКАЦИЯ (ЧПУ / КАРТЫ)")
    print("#"*70)
    print(f"[SYSTEM LOG] Итераций генерации столбцов: {iterations}")
    print(f"[DATA] Всего заготовок в обработке: {total_boards}")
    print(f"[DATA] Параметры полосы: Длина = {L_max}, Высота H = {trapezoids[0].H}")
    
    for p_idx, (seq, amount) in enumerate(patterns):
        length, coords = compute_pattern_length(seq, trapezoids)
        print(f"\n[PATTERN_{p_idx+1}] Кратность применения: {amount} ед.")
        print(f"  Расчетная длина укладки по крайним точкам: {length:.4f}")
        print("  Детальная геометрическая разбивка (вдоль оси X):")
        
        for item_idx, c in enumerate(coords):
            t = trapezoids[c['idx']]
            ori = "BASE_BOTTOM (0)" if c['o'] == 0 else "BASE_TOP (1)"
            p = c['points']
            print(f"    * Позиция #{item_idx+1} [ID Типа: {c['idx']}]: Ориентация: {ori}")
            print(f"      Нижние (Y=0): X_start={p['bottom_left']:.2f}, X_end={p['bottom_right']:.2f}")
            print(f"      Верхние (Y=H): X_start={p['top_left']:.2f}, X_end={p['top_right']:.2f}")
            print(f"      Параметры: Свес d={t.d:.2f}, Малое осн. l={t.l:.2f}")
            
    print("#"*70)

def validate_input(data):
    required_keys = ['L_max', 'H', 'trapezoids']
    for key in required_keys:
        if key not in data:
            raise ValueError(f"Отсутствует обязательный параметр: {key}")

    if data['L_max'] <= 0 or data['H'] <= 0:
        raise ValueError("L_max и H должны быть > 0")

    for i, t in enumerate(data['trapezoids']):
        L, alpha, b = t['L'], t['alpha'], t['b']
        H = data['H']

        if L <= 0 or not (0 < alpha < 90) or b < 0:
            raise ValueError(f"Деталь №{i}: Некорректные данные")

        d = H / math.tan(math.radians(alpha))
        if L - 2 * d <= 0:
            raise ValueError(f"Деталь №{i}: Геометрически невозможна (малое основание <= 0).")

def main():
    parser = argparse.ArgumentParser(description="Оптимизация трапециевидного раскроя (Column Generation)")
    parser.add_argument("-i", "--input", required=True, help="Путь к файлу тестов JSON")
    parser.add_argument("-m", "--method", choices=["exact", "heuristic"], default="exact")
    parser.add_argument("-o", "--output", choices=["human", "engineer"], default="human")
    args = parser.parse_args()
    
    try:
        with open(args.input, 'r', encoding='utf-8') as f:
            data = json.load(f)
        validate_input(data)
    except Exception as e:
        print(f"Ошибка: {e}")
        sys.exit(1)
        
    L_max, H = data['L_max'], data['H']
    trapezoids = [Trapezoid(t['L'], t['alpha'], H, t['b']) for t in data['trapezoids']]
        
    solver = CuttingStockSolver(trapezoids, L_max)
    patterns, total_boards, iterations = solver.solve(method=args.method)
    
    if args.output == "human":
        print_human_output(trapezoids, patterns, total_boards, L_max)
    else:
        print_engineer_output(trapezoids, patterns, total_boards, L_max, iterations)

if __name__ == "__main__":
    main()
