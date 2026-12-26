"use client";
import { useContext, useEffect, useMemo, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  Plus,
  X,
  Check,
  Clock3,
  Circle,
} from "lucide-react";
import { gatewayGet } from "../lib/gateway.mjs";
import { StudyHomeContext } from "./frame-boundary.jsx";
import { StudyLibrary, StudySessions, useStudyHome } from "./home-study.jsx";
import { readPlan } from "../lib/desktop.mjs";
import {useDesign} from "../lib/workspace-design.jsx";
import {TerrainStudy} from "./terrain-study.jsx";
import { homeGreeting } from "../lib/home-greeting.mjs";

export function HomeDashboard({
  tutorUrl,
  classroomUrl,
  libraryUrl,
  settingsUrl,
  destinations,
}) {
  const research=useDesign()==="research";
  const [session, setSession] = useState(null);
  const context = useContext(StudyHomeContext);
  const [reload, retry] = useState(0);
  const [offline, setOffline] = useState(false);
  const [tasks, setTasks] = useState([]);
  const [taskText, setTaskText] = useState("");
  const planSource = useRef(null);
  const [taskReady, setTaskReady] = useState(false);
  const [error, setError] = useState("");
  const [date, setDate] = useState("");
  const [now, setNow] = useState(null);
  const [filter, setFilter] = useState("all");
  const reduce = useReducedMotion();
  const owner = session?.authenticated ? session.ownerId : null;
  const study = useStudyHome(owner, context);
  useEffect(() => {
    const calendar = new Intl.DateTimeFormat(undefined, {
      weekday: "long", day: "numeric", month: "long",
    });
    let timer;
    function refreshClock() {
      clearTimeout(timer);
      const current = new Date();
      setNow(current.getTime());
      setDate(calendar.format(current));
      const next = new Date(current);
      next.setMinutes(60, 0, 0);
      timer = setTimeout(refreshClock, Math.max(1000, next - current));
    }
    refreshClock();
    document.addEventListener("visibilitychange", refreshClock);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", refreshClock);
    };
  }, []);
  useEffect(() => {
    let alive = true;
    if (context && context.workspace === null) return;
    setOffline(false);
    gatewayGet("/auth/session")
      .then(account => {
        if (!alive) return;
        setSession(account);
        setOffline(!account.authenticated);
      })
      .catch(() => { if (alive) setOffline(true); });
    return () => { alive = false; };
  }, [reload, context?.workspace]);
  useEffect(() => {
    setTasks([]);
    setTaskReady(false);
    if (!owner) return;
    const key = "merge-kit.home-plan.v1:" + owner;
    function loadPlan() {
      try {
        const source = localStorage.getItem(key);
        const raw = JSON.parse(source ?? "[]");
        const plan = readPlan(raw);
        if (!Array.isArray(raw) || plan.length !== raw.length) throw new Error();
        planSource.current = source;
        setTasks(plan);
        setTaskReady(true);
        setError("");
      } catch {
        setTaskReady(false);
        setError("Your plan could not be restored. The saved copy has been left intact.");
      }
    }
    function sync(event) {
      if (event.key === key || event.key === null) loadPlan();
    }
    loadPlan();
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, [owner]);
  function save(next) {
    if (!owner || !taskReady) return;
    try {
      const key = "merge-kit.home-plan.v1:" + owner;
      if (localStorage.getItem(key) !== planSource.current) {
        setError("Your plan changed in another tab. Check the latest tasks before trying again.");
        return false;
      }
      const updated = JSON.stringify(next);
      localStorage.setItem(key, updated);
      planSource.current = updated;
      setTasks(next);
      setNow(Date.now());
      setError("");
      return true;
    } catch {
      setError(
        "Your plan could not be saved. Free browser storage and try again.",
      );
    }
  }
  function addTask(e) {
    e.preventDefault();
    if (!taskText.trim() || tasks.length >= 100) return;
    if (save([
      ...tasks,
      {
        id: crypto.randomUUID(),
        text: taskText.trim(),
        createdAt: Date.now(),
        completedAt: null,
      },
    ])) {
      setTaskText("");
      if (filter === "done") setFilter("open");
    }
  }
  const done = tasks.filter((t) => t.completedAt !== null).length;
  const pending = tasks.length - done;
  const percentage = tasks.length ? Math.round((done / tasks.length) * 100) : 0;
  const week = useMemo(
    () =>
      Array.from({ length: 7 }, (_, i) => {
        const d = new Date(now || 0);
        d.setHours(0, 0, 0, 0);
        const day = (d.getDay() + 6) % 7;
        d.setDate(d.getDate() - day + i);
        return {
          day: ["M", "T", "W", "T", "F", "S", "S"][i],
          name: [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday",
          ][i],
          today: now !== null && i === day,
          count: tasks.filter(
            (t) =>
              t.completedAt &&
              new Date(t.completedAt).toDateString() === d.toDateString(),
          ).length,
        };
      }),
    [tasks, now],
  );
  const weeklyDone = week.reduce((n, d) => n + d.count, 0);
  return (
    <div
      className="home-dashboard"
      data-chats-loaded={study.ready ? "true" : "false"}
    >
      <div className="home-heading">
        {research && <TerrainStudy/>}
        <div>
          <p className="eyebrow">{date || "YOUR WORKSPACE"}</p>
          <h1>
            {homeGreeting(now)}{session?.displayName ? ", " + session.displayName : ""}
          </h1>
        </div>
        <div className="home-actions">
        <a className="primary-action" aria-label="Start a chat" href={tutorUrl}>
          <Plus size={18} /> Start a chat
        </a>
        {research && <a className="home-read" href={destinations.reading}>Open reading <span aria-hidden="true">↗</span></a>}
        </div>
      </div>
      {offline && <div role="alert" className="study-notice glass">
        Workspace unavailable. <button className="text-button" onClick={()=>retry(n=>n+1)}>Try again</button>
      </div>}
      {!offline && <div className="study-grid">
        <StudyLibrary study={study} libraryUrl={libraryUrl} destinations={destinations}/>
        <StudySessions study={study} classroomUrl={classroomUrl} settingsUrl={settingsUrl} destinations={destinations}/>
        <div className="study-plan">
          <section
            className="plan-panel glass"
            id="your-plan"
            aria-labelledby="plan-title"
          >
            <div className="panel-heading">
              <div>
                <h2 id="plan-title">Your plan</h2>
              </div>
              {tasks.length > 0 && <span className="plan-ring">
                <svg viewBox="0 0 44 44" aria-hidden="true">
                  <circle cx="22" cy="22" r="18" />
                  <circle
                    className="ring-fill"
                    cx="22"
                    cy="22"
                    r="18"
                    pathLength="100"
                    strokeDasharray={`${percentage} 100`}
                  />
                </svg>
                <span>{percentage}%</span>
              </span>}
            </div>
            {tasks.length>0 && <div
              className="plan-tabs"
              role="group"
              aria-label="Filter your plan"
            >
              <button
                aria-pressed={filter === "all"}
                onClick={() => setFilter("all")}
              >
                All <span>{tasks.length}</span>
              </button>
              <button
                aria-pressed={filter === "open"}
                onClick={() => setFilter("open")}
              >
                To do <span>{pending}</span>
              </button>
              <button
                aria-pressed={filter === "done"}
                onClick={() => setFilter("done")}
              >
                Done <span>{done}</span>
              </button>
            </div>}
            <div className="plan-list">
              {taskReady && !tasks.length && <p className="study-placeholder">Add a task to plan your next study session.</p>}
              {tasks
                .filter(
                  (t) =>
                    filter === "all" ||
                    (filter === "done"
                      ? t.completedAt !== null
                      : t.completedAt === null),
                )
                .map((task) => (
                  <div
                    className={
                      "plan-item " +
                      (task.completedAt !== null ? "completed" : "")
                    }
                    key={task.id}
                  >
                    <button
                      className="task-check"
                      aria-label={
                        (task.completedAt !== null ? "Reopen " : "Complete ") +
                        task.text
                      }
                      aria-pressed={task.completedAt !== null}
                      onClick={() =>
                        save(
                          tasks.map((t) =>
                            t.id === task.id
                              ? {
                                  ...t,
                                  completedAt:
                                    t.completedAt !== null ? null : Date.now(),
                                }
                              : t,
                          ),
                        )
                      }
                    >
                      {task.completedAt !== null ? (
                        <Check size={14} />
                      ) : (
                        <Circle size={17} />
                      )}
                    </button>
                    <div>
                      <span>
                        {task.text}
                      </span>
                    </div>
                    <button
                      className="delete-task"
                      aria-label={"Delete " + task.text}
                      onClick={() =>
                        save(tasks.filter((t) => t.id !== task.id))
                      }
                    >
                      <X size={14} />
                    </button>
                  </div>
                ))}
              {tasks.length > 0 &&
                !tasks.some(
                  (t) =>
                    filter === "all" ||
                    (filter === "done"
                      ? t.completedAt !== null
                      : t.completedAt === null),
                ) && (
                  <p className="quiet-text">
                    {filter === "done"
                      ? "No completed tasks yet"
                      : "Your plan is clear"}
                  </p>
                )}
            </div>
            {owner && (
              <form className="add-task-form" onSubmit={addTask}>
                <Plus size={17} />
                <input
                  aria-label="Add a task"
                  placeholder="Add a task…"
                  maxLength={180}
                  value={taskText}
                  onChange={(e) => setTaskText(e.target.value)}
                  disabled={!taskReady}
                />
                <button
                  aria-label="Save task"
                  type="submit"
                  disabled={
                    !taskText.trim() || !taskReady || tasks.length >= 100
                  }
                >
                  <Check size={17} />
                </button>
              </form>
            )}
            <p className="plan-storage">
              <Clock3 size={12} />{" "}
              {taskReady ? "Saved on this device" : "Your personal study plan"}
            </p>
            {taskReady && tasks.length>=100 && <p className="quiet-text">Your plan has 100 tasks. Remove one before adding another.</p>}
            {tasks.length>0 && <details className="study-week" open={study.sessions.length>=4 && tasks.length<=2}>
              <summary>
                <span>Weekly activity · {weeklyDone} completed</span>
                <span className="study-week-preview" aria-hidden="true">
                  {week.map((day,index)=><i key={index} data-today={day.today} style={{height:day.count?8+14*day.count/Math.max(1,...week.map(d=>d.count)):3}}/>)}
                </span>
              </summary>
          <section
            className="activity-panel"
            id="weekly-activity"
            aria-label="Weekly activity"
          >
            <div className="activity-content">
              <div
                className="activity-chart"
                role="img"
                aria-label={
                  "Plan tasks completed this week: " +
                  week.map((d) => d.name + " " + d.count).join(", ")
                }
              >
                <div className="chart-grid" aria-hidden="true">
                  <i />
                  <i />
                  <i />
                </div>
                {week.map((day, i) => (
                  <div
                    className={"chart-column " + (day.today ? "today" : "")}
                    key={i}
                  >
                    <span className="bar-value">
                      {day.count > 0 ? day.count : ""}
                    </span>
                    <div className="bar-track">
                      <motion.div
                        initial={false}
                        animate={{
                          height: day.count
                            ? Math.max(
                                10,
                                (day.count /
                                  Math.max(3, ...week.map((d) => d.count))) *
                                  100,
                              ) + "%"
                            : "3px",
                        }}
                        transition={
                          reduce ? { duration: 0 } : { duration: 0.5 }
                        }
                        className="activity-bar"
                      />
                    </div>
                    <span>{day.day}</span>
                  </div>
                ))}
              </div>
            </div>
          </section>
            </details>}
          </section>
        </div>
      </div>}
      {error && (
        <div className="home-notice" role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
