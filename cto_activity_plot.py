"""Распределение активности пользователей IT Resume по дням недели и часам.

Вход:  activity_by_time.csv - выгрузка SQL-запроса из доп. задания 2
       (столбцы: weekday_num, hour_of_day, activity_type, actions, users).
Выход: график activity_distribution.png и сводка пиков/минимумов в консоли.
"""
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

CSV_PATH = 'activity_by_time.csv'
PNG_PATH = 'activity_distribution.png'
WEEKDAYS = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

# Запуск и проверка кода - это "задачи", старт теста - "тесты"
ACTIVITY_GROUPS = {'run': 'Задачи', 'submit': 'Задачи', 'test': 'Тесты'}


def load_data(path):
    """Читает выгрузку и добавляет группу активности (задачи/тесты)."""
    data = pd.read_csv(path)
    data['group'] = data['activity_type'].map(ACTIVITY_GROUPS)
    return data


def make_pivot(data, group=None):
    """Строит таблицу "день недели x час" с числом действий."""
    if group is not None:
        data = data[data['group'] == group]
    pivot = data.pivot_table(
        index='weekday_num',
        columns='hour_of_day',
        values='actions',
        aggfunc='sum',
        fill_value=0,
    )
    # Гарантируем все 7 дней и 24 часа, даже если в данных есть пропуски
    pivot = pivot.reindex(index=range(1, 8), columns=range(24), fill_value=0)
    pivot.index = WEEKDAYS
    return pivot


def plot_distribution(data, path):
    """Рисует три графика на одном полотне и сохраняет их в PNG."""
    total = make_pivot(data)

    # Доля активности по дням недели, % от всех действий
    by_weekday = total.sum(axis=1) / total.to_numpy().sum() * 100

    # Доля активности по часам отдельно для задач и тестов, % внутри группы
    by_hour = pd.DataFrame(
        {name: make_pivot(data, name).sum(axis=0) for name in ('Задачи', 'Тесты')}
    )
    by_hour = by_hour / by_hour.sum() * 100

    fig = plt.figure(figsize=(16, 11))
    grid = fig.add_gridspec(2, 2)
    ax_days = fig.add_subplot(grid[0, 0])
    ax_hours = fig.add_subplot(grid[0, 1])
    ax_heat = fig.add_subplot(grid[1, :])

    # 1. Активность по дням недели
    sns.barplot(x=by_weekday.index, y=by_weekday.to_numpy(),
                color='#4C78A8', ax=ax_days)
    ax_days.bar_label(ax_days.containers[0], fmt='%.1f%%')
    ax_days.set_ylim(0, by_weekday.max() * 1.15)  # запас под подписи
    ax_days.set_title('Активность по дням недели')
    ax_days.set_xlabel('День недели')
    ax_days.set_ylabel('Доля всех действий, %')

    # 2. Активность по часам суток: задачи и тесты
    sns.lineplot(data=by_hour, dashes=False, markers=True, ax=ax_hours)
    ax_hours.set_xticks(range(0, 24, 2))
    ax_hours.set_title('Активность по часам суток')
    ax_hours.set_xlabel('Час суток')
    ax_hours.set_ylabel('Доля действий внутри группы, %')

    # 3. Тепловая карта: день недели x час
    sns.heatmap(total, cmap='YlGnBu', ax=ax_heat,
                cbar_kws={'label': 'Число действий'})
    ax_heat.set_title('Число действий: день недели x час суток')
    ax_heat.set_xlabel('Час суток')
    ax_heat.set_ylabel('День недели')
    ax_heat.tick_params(axis='y', labelrotation=0)

    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def print_summary(data):
    """Печатает дни и часы с максимальной и минимальной активностью."""
    total = make_pivot(data)
    by_weekday = total.sum(axis=1).sort_values(ascending=False)
    by_hour = total.sum(axis=0).sort_values(ascending=False)

    print('Действий по дням недели (по убыванию):')
    print(by_weekday.to_string(), end='\n\n')
    print('Топ-3 часа по активности:', list(by_hour.head(3).index))
    print('Самые тихие 3 часа:', list(by_hour.tail(3).index))


if __name__ == '__main__':
    activity = load_data(CSV_PATH)
    plot_distribution(activity, PNG_PATH)
    print_summary(activity)