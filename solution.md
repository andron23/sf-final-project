# Сквозной проект: смена модели монетизации платформы IT Resume

Автор: Лычагин Дмитрий Иванович

### Задание 1

Rolling retention по когортам. Когорта - месяц регистрации (`users.date_joined`). Для каждого пользователя находим последний день жизни, в который он заходил на платформу (`userentry`). Пользователь считается удержанным на день N, если этот последний день >= N. Знаменатель - все зарегистрированные в месяце. Значения в процентах, округление до 2 знаков.

```sql
with cohort_users as (
    select
        id as user_id,
        date_joined::date as joined_date,
        to_char(date_trunc('month', date_joined), 'YYYY-MM') as yw
    from users
),
last_activity as (
    select
        cu.user_id,
        cu.yw,
        max(ue.entry_at::date - cu.joined_date) as last_active_day
    from cohort_users as cu
    left join userentry as ue on ue.user_id = cu.user_id
    group by cu.user_id, cu.yw
)
select
    yw,
    round(100.0 * count(*) filter (where last_active_day >= 0) / count(*), 2) as day0,
    round(100.0 * count(*) filter (where last_active_day >= 1) / count(*), 2) as day1,
    round(100.0 * count(*) filter (where last_active_day >= 3) / count(*), 2) as day3,
    round(100.0 * count(*) filter (where last_active_day >= 7) / count(*), 2) as day7,
    round(100.0 * count(*) filter (where last_active_day >= 14) / count(*), 2) as day14,
    round(100.0 * count(*) filter (where last_active_day >= 30) / count(*), 2) as day30,
    round(100.0 * count(*) filter (where last_active_day >= 60) / count(*), 2) as day60,
    round(100.0 * count(*) filter (where last_active_day >= 90) / count(*), 2) as day90
from last_activity
group by yw
order by yw;
```

Выводы:

- Когорты март-октябрь 2021 в выводах не учитываем: в эти месяцы на платформу заходили единицы пользователей (от 2 до 17 человек в месяц), поэтому значения 0 %, 50 % и 100 % случайны. Надёжные данные начинаются с когорты ноября 2021.
- Retention быстро падает в первые дни и затем выходит на плато. У когорт 2022 года (январь-апрель) на день 1 остаются 28-42 % пользователей, к дню 7 - 14-26 %, к дню 30 - 7-13 %, к дню 90 - 1-4 % (по январю и февралю, для которых этот срок уже наступил).
- Когорты ноября и декабря 2021 удерживаются заметно лучше (день 30: 47 % и 29 %, день 90: 27 % и 12 %). Возможно, в 2022 году приток вырос (число активных пользователей в месяц увеличилось с 189-202 до 435-1061) и пришла менее вовлечённая аудитория, но по этим данным это только предположение.
- Значения day60 и day90 у свежих когорт равны 0 не потому, что все ушли, а потому, что данных за такой срок ещё нет (последние данные - май 2022).
- День 0 ниже 100 % (83-88 % в 2022 году): у 12-17 % зарегистрировавшихся в `userentry` нет ни одного входа.
- Для тарифов: большинство пользователей приходит ненадолго, к концу первой недели остаётся 14-26 %, к концу месяца - 7-13 %. Поэтому основной упор нужно делать на краткосрочную подписку (неделя), месячная подойдёт регулярным пользователям, а годовая - узкому ядру (к дню 90 остаётся 1-4 % новых пользователей, у лучших когорт - 12-27 %).

### Задание 2

Баланс считаем по таблице `transaction`. Списания - транзакции с типами 1, 23, 24, 25, 26, 27, 28, 30, всё остальное - начисления. В поле `value` суммы хранятся положительными и для списаний, и для начислений, поэтому направление операции определяем по `type_id`. Сначала агрегируем транзакции до уровня пользователя, потом усредняем, всё одним запросом. Допущения: «в среднем списывает 1 человек» - среднее по тем, у кого были списания; «в среднем начисляется 1 человеку» - по тем, у кого были начисления; баланс считаем по всем, у кого есть хотя бы одна транзакция. Медиана считается через `percentile_cont(0.5)`, потому что `mode() within group` возвращает моду (самое частое значение), а не медиану.

```sql
with user_balance as (
    select
        user_id,
        sum(value) filter (where type_id in (1, 23, 24, 25, 26, 27, 28, 30)) as debit,
        sum(value) filter (where type_id not in (1, 23, 24, 25, 26, 27, 28, 30)) as credit,
        sum(
            case
                when type_id in (1, 23, 24, 25, 26, 27, 28, 30) then -value
                else value
            end
        ) as balance
    from transaction
    group by user_id
)
select
    round(avg(debit)::numeric, 2) as avg_debit_per_user,
    round(avg(credit)::numeric, 2) as avg_credit_per_user,
    round(avg(balance)::numeric, 2) as avg_balance,
    round(percentile_cont(0.5) within group (order by balance)::numeric, 2) as median_balance
from user_balance;
```

Выводы:

- Среди пользователей, у которых были списания, в среднем списывается около 70 коинов (70,25). Среди тех, у кого были начисления, в среднем начисляется около 307 коинов (306,52), то есть примерно в 4,4 раза больше, чем тратится.
- Средний баланс (275,22) сильно выше медианного (62). В данных встречаются единичные крупные начисления (до 750-10 000 коинов), которые завышают среднее. Типичный пользователь хранит на балансе около 60 коинов, поэтому для расчётов нужно опираться на медиану и на среднее списание, а не на средний баланс.
- Для цены подписки: пользователь за весь период тратит около 70 коинов и обычно не упирается в нехватку монет (медианный баланс положительный). Умножив 70 коинов на курс коина к рублю, партнёр получит ориентир того, сколько типичный пользователь уже готов тратить на платные материалы. Цену краткосрочной подписки логично держать на этом уровне или ниже.

### Задание 3

Метрики активности считаем только по тем пользователям, которые решали задачи или проходили тесты. Определения: «решал задачу» - выполнял или проверял код хотя бы один раз по этой задаче (`coderun` + `codesubmit`); «попытка по задаче» - каждая запись в `coderun` или `codesubmit`; «прошёл тест» - начал тест (`teststart`), каждая попытка - отдельная запись.

```sql
with task_attempts as (
    select user_id, problem_id from coderun
    union all
    select user_id, problem_id from codesubmit
),
user_tasks as (
    select
        user_id,
        count(distinct problem_id) as tasks,
        count(*) as attempts
    from task_attempts
    group by user_id
),
user_tests as (
    select
        user_id,
        count(distinct test_id) as tests,
        count(*) as attempts
    from teststart
    group by user_id
)
select
    (select round(avg(tasks)::numeric, 2) from user_tasks) as avg_tasks_per_user,
    (select round(avg(tests)::numeric, 2) from user_tests) as avg_tests_per_user,
    (select round(sum(attempts)::numeric / sum(tasks), 2) from user_tasks) as avg_attempts_per_task,
    (select round(sum(attempts)::numeric / sum(tests), 2) from user_tests) as avg_attempts_per_test,
    (
        select round(100.0 * count(*) / (select count(*) from users), 2)
        from (
            select user_id from user_tasks
            union
            select user_id from user_tests
        ) as active_users
    ) as active_users_share_pct;
```

Покупки материалов за кодкоины - 7 показателей одним запросом. По справочнику `transactiontype` открытию материала соответствуют типы: 23 - «Купить задачу», 24 - «Купить подсказку к задаче», 25 - «Купить решение задачи», 27 - «Купить тест». Типы 26 («Купить юнит-тест») и 28 («Купить ответ на вопрос теста») в четыре категории не входят, и транзакций с ними в данных нет.

```sql
with open_types(type_id, item) as (
    values
        (23, 'task'),
        (24, 'hint'),
        (25, 'solution'),
        (27, 'test')
),
opens as (
    select t.user_id, o.item
    from transaction as t
    inner join open_types as o on o.type_id = t.type_id
)
select
    count(distinct user_id) filter (where item = 'task') as users_opened_tasks,
    count(distinct user_id) filter (where item = 'test') as users_opened_tests,
    count(distinct user_id) filter (where item = 'hint') as users_opened_hints,
    count(distinct user_id) filter (where item = 'solution') as users_opened_solutions,
    count(*) as total_opens,
    count(distinct user_id) as users_bought_any,
    (select count(distinct user_id) from transaction) as users_with_any_transaction
from opens;
```

Выводы:

- Задачи или тесты решали 63,5 % зарегистрированных пользователей (1 761 из 2 774). Среди них в среднем приходится 9,18 задачи и 1,68 теста на человека: задачи - основной продукт платформы.
- На одну задачу в среднем уходит 9,35 попытки (запуски и проверки кода вместе), на один тест - 1,26 попытки: тест обычно проходят один раз, а задачу решают итеративно.
- За кодкоины задачи открывали 522 человека, тесты - 676, решения - 151, подсказки - 53. Всего было 3 205 открытий. Хотя бы один материал купили 1 139 человек: это 47 % пользователей, у которых есть хотя бы одна транзакция (2 402), и 41 % всех зарегистрированных.
- Больше всего покупателей у тестов, хотя решают их реже, чем задачи. Подсказки почти не покупают.
- Для подписки: платной частью логично сделать то, за что уже платят коинами, - закрытые задачи и тесты (основной спрос) и, как премиум-опцию, решения задач. Подсказки можно давать подписчикам в нагрузку, отдельным платным продуктом они почти никому не интересны. Так как активные пользователи решают в среднем около 9 задач, лимит на число открытий в неделю для бесплатного тарифа и безлимитный доступ в подписке будут для них ощутимой ценностью.