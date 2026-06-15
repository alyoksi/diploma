#!/usr/bin/env bash

# Скрипт для пакетного запуска тестов задачи раскроя
# Использование: ./tester <директория с тестами>
# Ожидает файлы вида testX.json (X — номер)
# Для каждого теста выполняет:
#   python solver.py -i <путь к файлу> -m hybrid -o engineer
#
# Параметры можно переопределить через переменные окружения:
#   METHOD=exact OUTPUT=human ./tester Tests/Medium/

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

if [ $# -ne 1 ]; then
    echo -e "${RED}Ошибка: укажите директорию с тестами.${NC}"
    echo "Пример: $0 Tests/Medium/"
    exit 1
fi

TEST_DIR="$1"

if [ ! -d "$TEST_DIR" ]; then
    echo -e "${RED}Ошибка: директория '$TEST_DIR' не существует.${NC}"
    exit 1
fi

if [ ! -f "solver.py" ]; then
    echo -e "${RED}Ошибка: solver.py не найден в текущей директории.${NC}"
    exit 1
fi

METHOD="${METHOD:-hybrid}"
OUTPUT="${OUTPUT:-engineer}"

echo -e "${GREEN}=== Запуск тестов из '$TEST_DIR' ===${NC}"
echo -e "Метод: ${YELLOW}$METHOD${NC}, Вывод: ${YELLOW}$OUTPUT${NC}\n"

shopt -s nullglob
files=()
for f in "$TEST_DIR"/test*.json; do
    files+=("$f")
done

if [ ${#files[@]} -eq 0 ]; then
    echo -e "${RED}Файлы test*.json не найдены.${NC}"
    exit 1
fi

# Сортировка по номеру
IFS=$'\n' sorted=($(printf "%s\n" "${files[@]}" | sort -V))
unset IFS

total=${#sorted[@]}
success=0
fail=0

for file in "${sorted[@]}"; do
    echo -e "${GREEN}>>> Обработка: $file${NC}"
    if python solver.py -i "$file" -m "$METHOD" -o "$OUTPUT"; then
        success=$((success + 1))
    else
        echo -e "${RED}Ошибка при обработке $file${NC}"
        fail=$((fail + 1))
    fi
    echo ""
done

echo -e "${GREEN}=== Готово: $success успешно, $fail с ошибками из $total ===${NC}"
