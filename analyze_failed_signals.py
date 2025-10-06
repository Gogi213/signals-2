#!/usr/bin/env python3
"""
HFT Signal Metrics Analyzer
Анализирует провальные сигналы по метрикам
"""

import json
from collections import defaultdict, Counter
from pathlib import Path
from datetime import datetime


def analyze_failed_signals(filepath: str, output_file: str = None):
    """Парсит и анализирует failed сигналы"""

    # Счетчики для каждой метрики
    metrics_stats = defaultdict(lambda: {'true': 0, 'false': 0})
    total_signals = 0
    insufficient_data_count = 0

    # Дополнительные метрики для HFT анализа
    symbol_failures = Counter()  # Какие символы чаще падают
    metric_combinations = Counter()  # Какие комбинации метрик TRUE
    hourly_distribution = Counter()  # Распределение по часам
    metric_values_analysis = defaultdict(list)  # Анализ значений метрик
    all_true_metrics = []  # Все TRUE метрики для каждого сигнала

    # Читаем файл построчно
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            try:
                signal = json.loads(line)
                total_signals += 1

                checks = signal.get('checks', {})
                symbol = signal.get('symbol', 'UNKNOWN')
                timestamp = signal.get('time', '')

                # Извлекаем час из timestamp
                if timestamp:
                    try:
                        hour = timestamp.split()[1].split(':')[0]
                        hourly_distribution[hour] += 1
                    except:
                        pass

                # Специальный случай - insufficient_data
                if 'insufficient_data' in checks:
                    insufficient_data_count += 1
                    symbol_failures[symbol] += 1
                    continue

                # Анализируем каждую метрику
                true_metrics = []
                for metric_name, metric_value in checks.items():
                    if isinstance(metric_value, list) and len(metric_value) >= 1:
                        status = metric_value[0]
                        value_str = metric_value[1] if len(metric_value) > 1 else ''

                        if status:
                            metrics_stats[metric_name]['true'] += 1
                            true_metrics.append(metric_name)

                            # Сохраняем значения для дальнейшего анализа
                            if value_str:
                                metric_values_analysis[metric_name].append(value_str)
                        else:
                            metrics_stats[metric_name]['false'] += 1

                # Считаем комбинации TRUE метрик
                if true_metrics:
                    combo_key = '+'.join(sorted(true_metrics))
                    metric_combinations[combo_key] += 1
                    symbol_failures[symbol] += 1
                    all_true_metrics.append(true_metrics)

            except json.JSONDecodeError:
                continue

    # Формируем отчет
    output_lines = []

    def add_line(line):
        print(line)
        output_lines.append(line)

    add_line("=" * 80)
    add_line("HFT SIGNAL METRICS ANALYSIS")
    add_line("=" * 80)
    add_line(f"\nВсего сигналов: {total_signals:,}")
    add_line(f"Недостаточно данных (insufficient_data): {insufficient_data_count:,}")
    add_line(f"Сигналов с метриками: {total_signals - insufficient_data_count:,}")

    add_line("\n" + "=" * 80)
    add_line("1. ДЕТАЛЬНАЯ СТАТИСТИКА ПО МЕТРИКАМ (твой анализ)")
    add_line("=" * 80)

    metric_percentages = []

    for metric, stats in sorted(metrics_stats.items()):
        total_metric = stats['true'] + stats['false']
        true_pct = (stats['true'] / total_metric * 100) if total_metric > 0 else 0
        false_pct = (stats['false'] / total_metric * 100) if total_metric > 0 else 0

        metric_percentages.append((metric, false_pct, true_pct, stats['false'], stats['true'], total_metric))

        add_line(f"\n{metric}:")
        add_line(f"  TRUE:  {stats['true']:,} ({true_pct:.2f}%)")
        add_line(f"  FALSE: {stats['false']:,} ({false_pct:.2f}%)")
        add_line(f"  ВСЕГО: {total_metric:,}")

    # Сортируем по проценту FALSE
    metric_percentages.sort(key=lambda x: x[1], reverse=True)

    add_line("\n" + "=" * 80)
    add_line("2. МЕТРИКИ ПО % FALSE (от большего к меньшему)")
    add_line("=" * 80)

    for metric, false_pct, true_pct, false_count, true_count, total in metric_percentages:
        add_line(f"{metric:15s} | FALSE: {false_pct:6.2f}% ({false_count:,}) | TRUE: {true_pct:6.2f}% ({true_count:,})")

    add_line("\n" + "=" * 80)
    add_line("3. КРИТИЧНЫЕ МЕТРИКИ")
    add_line("=" * 80)

    if metric_percentages:
        worst = metric_percentages[0]
        best = metric_percentages[-1]

        add_line(f"\n[!] САМЫЙ БОЛЬШОЙ % FALSE:")
        add_line(f"   Метрика: {worst[0]}")
        add_line(f"   FALSE:   {worst[1]:.2f}% ({worst[3]:,} из {worst[5]:,})")
        add_line(f"   ---> Эта метрика чаще всего проваливает сигналы")

        add_line(f"\n[+] САМЫЙ МАЛЕНЬКИЙ % FALSE:")
        add_line(f"   Метрика: {best[0]}")
        add_line(f"   FALSE:   {best[1]:.2f}% ({best[3]:,} из {best[5]:,})")
        add_line(f"   ---> Эта метрика редко проваливает сигналы")

    # ДОПОЛНИТЕЛЬНЫЕ МЕТРИКИ HFT АНАЛИЗА

    add_line("\n" + "=" * 80)
    add_line("4. TOP-20 КОМБИНАЦИЙ TRUE МЕТРИК (паттерны отказов)")
    add_line("=" * 80)
    add_line("Какие комбинации метрик чаще всего проваливают сигналы:")

    for combo, count in metric_combinations.most_common(20):
        pct = (count / (total_signals - insufficient_data_count) * 100)
        add_line(f"  {count:6,} ({pct:5.2f}%) | {combo}")

    add_line("\n" + "=" * 80)
    add_line("5. TOP-30 СИМВОЛОВ С НАИБОЛЬШИМ КОЛИЧЕСТВОМ ОТКАЗОВ")
    add_line("=" * 80)

    for symbol, count in symbol_failures.most_common(30):
        pct = (count / total_signals * 100)
        add_line(f"  {symbol:20s} | {count:6,} отказов ({pct:5.2f}%)")

    add_line("\n" + "=" * 80)
    add_line("6. РАСПРЕДЕЛЕНИЕ ОТКАЗОВ ПО ЧАСАМ (UTC)")
    add_line("=" * 80)

    for hour in sorted(hourly_distribution.keys()):
        count = hourly_distribution[hour]
        pct = (count / total_signals * 100)
        bar = '#' * int(pct)
        add_line(f"  {hour}:00 | {count:6,} ({pct:5.2f}%) {bar}")

    add_line("\n" + "=" * 80)
    add_line("7. ОДИНОЧНЫЕ VS МНОЖЕСТВЕННЫЕ ОТКАЗЫ")
    add_line("=" * 80)

    single_metric_fails = sum(1 for metrics in all_true_metrics if len(metrics) == 1)
    multi_metric_fails = sum(1 for metrics in all_true_metrics if len(metrics) > 1)

    add_line(f"\nОдна метрика TRUE:  {single_metric_fails:,} сигналов ({single_metric_fails/(len(all_true_metrics) or 1)*100:.2f}%)")
    add_line(f"Несколько метрик TRUE: {multi_metric_fails:,} сигналов ({multi_metric_fails/(len(all_true_metrics) or 1)*100:.2f}%)")

    if all_true_metrics:
        avg_true_metrics = sum(len(m) for m in all_true_metrics) / len(all_true_metrics)
        add_line(f"Среднее количество TRUE метрик на сигнал: {avg_true_metrics:.2f}")

    add_line("\n" + "=" * 80)
    add_line("8. МЕТРИКИ КОТОРЫЕ РЕДКО ОТКАЗЫВАЮТ В ОДИНОЧКУ")
    add_line("=" * 80)

    solo_metric_counts = Counter()
    for metrics in all_true_metrics:
        if len(metrics) == 1:
            solo_metric_counts[metrics[0]] += 1

    add_line("\nКогда метрика является ЕДИНСТВЕННОЙ причиной отказа:")
    for metric, count in solo_metric_counts.most_common():
        pct = (count / single_metric_fails * 100) if single_metric_fails > 0 else 0
        add_line(f"  {metric:15s} | {count:6,} раз ({pct:5.2f}% от одиночных отказов)")

    add_line("\n" + "=" * 80)
    add_line("9. КОЭФФИЦИЕНТ КОРРЕЛЯЦИИ МЕТРИК")
    add_line("=" * 80)
    add_line("Как часто метрики отказывают ВМЕСТЕ:")

    # Подсчет пар метрик
    metric_pairs = Counter()
    for metrics in all_true_metrics:
        if len(metrics) >= 2:
            for i, m1 in enumerate(metrics):
                for m2 in metrics[i+1:]:
                    pair = tuple(sorted([m1, m2]))
                    metric_pairs[pair] += 1

    for pair, count in metric_pairs.most_common(10):
        pct = (count / multi_metric_fails * 100) if multi_metric_fails > 0 else 0
        add_line(f"  {pair[0]:12s} + {pair[1]:12s} | {count:6,} раз ({pct:5.2f}%)")

    add_line("\n" + "=" * 80)
    add_line("ВЫВОДЫ ДЛЯ HFT ОПТИМИЗАЦИИ:")
    add_line("=" * 80)

    if metric_percentages:
        # Находим метрики, которые нужно пересмотреть
        high_false_metrics = [m for m in metric_percentages if m[1] > 80]

        add_line(f"\n[РЕКОМЕНДАЦИИ]")
        add_line(f"\n1. Критичные фильтры (>80% FALSE - почти всегда отклоняют):")
        for metric, false_pct, true_pct, false_count, true_count, total in high_false_metrics:
            add_line(f"   - {metric}: {false_pct:.1f}% FALSE - возможно, порог слишком строгий")

        add_line(f"\n2. Наиболее проблемная метрика: {worst[0]}")
        add_line(f"   - Рассмотреть корректировку порога или логики")

        add_line(f"\n3. Если цель - увеличить пропуск сигналов:")
        add_line(f"   - Ослабить фильтры: {', '.join([m[0] for m in high_false_metrics])}")

    add_line("\n" + "=" * 80)

    # Сохранение в файл
    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(output_lines))
        print(f"\n[OK] Результаты сохранены в: {output_file}")

    return {
        'metric_percentages': metric_percentages,
        'symbol_failures': symbol_failures,
        'metric_combinations': metric_combinations,
        'hourly_distribution': hourly_distribution
    }


if __name__ == '__main__':
    filepath = r'C:\visual projects\signals 2\data\signals\failed'

    # Генерируем имя файла с timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = f'failed_signals_analysis_{timestamp}.txt'

    analyze_failed_signals(filepath, output_file)
