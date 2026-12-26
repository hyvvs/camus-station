"""Kill only the two disposable services while the second scene is in flight."""
from concurrent.futures import ThreadPoolExecutor
import json
import re
import time


def interrupt(project, compose, command, guided, health, catalogue):
    if not re.fullmatch("camus-runtime-smoke-[0-9a-f]{10}", project):
        raise ValueError("Expected an isolated runtime")
    ids = []
    for service in ("gateway", "classroom", "postgres"):
        cid = compose("ps", "-q", service).stdout.decode().strip()
        meta, = json.loads(command(["docker","inspect",cid]).stdout)
        labels = meta["Config"]["Labels"]
        if (labels["com.docker.compose.project"] != project or
                labels["com.docker.compose.service"] != service or
                any(m["Type"]=="bind" for m in meta["Mounts"])):
            raise ValueError("Refusing to interrupt a non-test service")
        ids.append(meta["Id"])

    def sql(statement):
        result = compose("exec","-T","postgres","sh","-ec",
            'exec psql -X -qAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"',
            input=statement.encode(),timeout=30)
        return result.stdout.decode().strip()

    # A test-only delay inside the next uncommitted transaction. No production
    # flags or mocks in the planner, store, gateway or browser request.
    sql("""
      CREATE FUNCTION camus_test_delay() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        IF NEW.step_id LIKE 'scene:1:%' AND EXISTS (
          SELECT FROM generation_runs WHERE id=NEW.run_id AND host_attributes ? 'camusSource'
        ) THEN PERFORM pg_sleep(9); END IF;
        RETURN NEW;
      END $$;
      CREATE TRIGGER camus_test_pause BEFORE INSERT ON generation_run_steps
      FOR EACH ROW EXECUTE FUNCTION camus_test_delay();
    """)
    with ThreadPoolExecutor(max_workers=1) as pool:
        browser = pool.submit(guided, "interrupt")
        until = time.monotonic()+80
        while sql("SELECT count(*) FROM pg_stat_activity WHERE wait_event='PgSleep'") != "1":
            if browser.done():
                browser.result()
                raise RuntimeError("The planner missed the interruption point")
            if time.monotonic() > until:
                raise RuntimeError("The native planner never reached the second scene")
            time.sleep(.4)
        committed = sql("""SELECT r.id, r.stage_id, r.lease_generation, md5(s.data::text)
          FROM generation_runs r JOIN document_scenes s ON r.stage_id=s.stage_id
          WHERE r.state='generating' AND r.host_attributes ? 'camusSource'
          AND s.id='scene-camus-passage-1'""").split("|")
        run, stage, generation, fingerprint = committed
        assert re.fullmatch(r"run-[A-Za-z0-9_-]+", run)
        assert re.fullmatch(r"stage-[A-Za-z0-9_-]+", stage)
        # Exact inspected IDs. Keep every database and all original volumes.
        command(["docker","kill","--signal=KILL",*ids[:2]],timeout=25)
        sql("DROP TRIGGER camus_test_pause ON generation_run_steps; DROP FUNCTION camus_test_delay();")
        browser.result(timeout=45)
    compose("start","gateway","classroom",timeout=75)
    health()
    compose("exec","-T","-d","gateway","python","-B","-c",catalogue)
    until = time.monotonic()+60
    while sql(f"SELECT state FROM generation_runs WHERE id='{run}'") != "paused":
        if time.monotonic() > until:
            raise RuntimeError("The replacement worker did not pause for consent")
        time.sleep(.6)
    assert int(sql(f"SELECT lease_generation FROM generation_runs WHERE id='{run}'")) > int(generation)
    guided("renew")
    state = sql(f"""SELECT r.state, r.stage_id, md5(s.data::text)
        FROM generation_runs r JOIN document_scenes s ON s.stage_id=r.stage_id
        WHERE r.id='{run}' AND s.id='scene-camus-passage-1'""")
    assert state == f"completed|{stage}|{fingerprint}"
    assert sql(f"SELECT count(*) FROM document_scenes WHERE stage_id='{stage}'") == "2"
    print("Interrupted both services, renewed access and verified the same saved scene and run")
