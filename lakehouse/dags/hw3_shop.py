
import pendulum
from pathlib import Path
from datetime import timedelta
from airflow.decorators import dag, task
from airflow.exceptions import AirflowException
from airflow.operators.python import get_current_context
from airflow.providers.trino.hooks.trino import TrinoHook

SQL_DIR = Path("/opt/hw3/sql")

@dag(
    dag_id="hw3_shop",
    schedule="0 0 * * *",
    start_date=pendulum.datetime(2026, 3, 1, tz="UTC"),
    end_date=pendulum.datetime(2026, 7, 11, tz="UTC"),
    catchup=True,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
    },
)
def shop_dag():
    @task
    def staging():
        sql = (SQL_DIR / "staging.sql").read_text(encoding="utf-8")
        hook = TrinoHook(trino_conn_id="trino_shop")
        hook.run(sql, split_statements=True)

    @task
    def intermediate():
        sql = (SQL_DIR / "intermediate.sql").read_text(encoding="utf-8")
        hook = TrinoHook(trino_conn_id="trino_shop")
        hook.run(sql, split_statements=True)

    @task
    def facts():
        day = get_current_context()["ds"]
        sql = (SQL_DIR / "facts.sql").read_text(encoding="utf-8")
        hook = TrinoHook(trino_conn_id="trino_shop")
        hook.run(sql.replace("{{ ds }}", day), split_statements=True)

    @task
    def dimensions():
        sql = (SQL_DIR / "dimensions.sql").read_text(encoding="utf-8")
        hook = TrinoHook(trino_conn_id="trino_shop")
        hook.run(sql, split_statements=True)

    @task
    def check_day():
        day = get_current_context()["ds"]
        sql = (SQL_DIR / "check_day.sql").read_text(encoding="utf-8")
        hook = TrinoHook(trino_conn_id="trino_shop")
        result = hook.get_records(sql.replace("{{ ds }}", day))
        if result:
            raise AirflowException(
                f"Проверка за {day} не пройдена. Нарушения: {result}"
            )

    task_staging = staging()
    task_intermediate = intermediate()
    task_facts = facts()
    task_dimensions = dimensions()
    task_check = check_day()

    task_staging >> task_intermediate
    task_intermediate >> task_facts
    task_facts >> task_dimensions
    task_dimensions >> task_check


shop_dag()
