"use client";
import { useEffect, useMemo, useState } from "react";
import { animate, motion, useReducedMotion } from "motion/react";
import {
  MessageCircle,
  Shapes,
  ListTodo,
  CircleCheck,
  Plus,
  BookOpen,
  Presentation,
  Brain,
  X,
  Check,
  NotebookPen,
  Clock3,
  Circle,
  ChevronRight,
} from "lucide-react";
import { gatewayGet } from "../lib/gateway.mjs";
import { readPlan } from "../lib/desktop.mjs";
import { homeGreeting } from "../lib/home-greeting.mjs";

function Count({ value }) {
  const reduce = useReducedMotion();
  const [display, setDisplay] = useState(value);
  useEffect(() => {
    if (typeof value !== "number" || reduce) {
      setDisplay(value);
      return;
    }
    const controls = animate(0, value, {
      duration: 0.55,
      ease: "easeOut",
      onUpdate: (n) => setDisplay(Math.round(n)),
    });
    return () => controls.stop();
  }, [value, reduce]);
  return <span>{display}</span>;
}
export function HomeDashboard({
  tutorUrl,
  classroomUrl,
  libraryUrl,
  settingsUrl,
}) {
  const [session, setSession] = useState(null);
  const [chats, setChats] = useState([]);
  const [chatsLoaded, setChatsLoaded] = useState(false);
  const [tasks, setTasks] = useState([]);
  const [taskText, setTaskText] = useState("");
  const [taskReady, setTaskReady] = useState(false);
  const [error, setError] = useState("");
  const [date, setDate] = useState("");
  const [now, setNow] = useState(null);
  const [filter, setFilter] = useState("all");
  const reduce = useReducedMotion();
  const owner = session?.authenticated ? session.ownerId : null;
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
    gatewayGet("/auth/session")
      .then(async (account) => {
        if (!alive) return;
        setSession(account);
        if (!account.authenticated) return;
        try {
          const result = await gatewayGet("/skill-chats");
          if (alive) {
            setChats(result.chats);
            setChatsLoaded(true);
          }
        } catch {
          if (alive)
            setError("Conversations could not be loaded. Reload to try again.");
        }
      })
      .catch(() => {
        if (alive) setError("Your workspace connection is unavailable.");
      });
    return () => {
      alive = false;
    };
  }, []);
  useEffect(() => {
    setTasks([]);
    setTaskReady(false);
    if (!owner) return;
    try {
      setTasks(
        readPlan(
          JSON.parse(
            localStorage.getItem("merge-kit.home-plan.v1:" + owner) || "[]",
          ),
        ),
      );
      setTaskReady(true);
    } catch {
      setError("Your plan could not be restored on this device.");
    }
  }, [owner]);
  function save(next) {
    if (!owner || !taskReady) return;
    try {
      localStorage.setItem(
        "merge-kit.home-plan.v1:" + owner,
        JSON.stringify(next),
      );
      setTasks(next);
      setNow(Date.now());
      setError("");
    } catch {
      setError(
        "Your plan could not be saved. Free browser storage and try again.",
      );
    }
  }
  function addTask(e) {
    e.preventDefault();
    if (!taskText.trim() || tasks.length >= 100) return;
    save([
      ...tasks,
      {
        id: crypto.randomUUID(),
        text: taskText.trim(),
        createdAt: Date.now(),
        completedAt: null,
      },
    ]);
    setTaskText("");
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
  const statCards = [
    {
      label: "Skill chats",
      value: chatsLoaded ? chats.length : "—",
      note: owner ? "Saved conversations" : "Sign in to continue",
      icon: MessageCircle,
      href: "/skill-chat",
    },
    {
      label: "Your plan",
      value: taskReady ? pending : "—",
      note: pending === 1 ? "Task to work through" : "Tasks to work through",
      icon: ListTodo,
      href: "#your-plan",
    },
    {
      label: "Completed",
      value: taskReady ? weeklyDone : "—",
      note: "Plan tasks this week",
      icon: CircleCheck,
      href: "#weekly-activity",
    },
  ];
  return (
    <div
      className="home-dashboard"
      data-chats-loaded={chatsLoaded ? "true" : "false"}
    >
      <div className="home-heading">
        <div>
          <p className="eyebrow">{date || "YOUR WORKSPACE"}</p>
          <h1>
            {homeGreeting(now)}{session?.displayName ? ", " + session.displayName : ""}
          </h1>
          <p className="greeting-detail">
            Chats, classrooms, and your study plan
          </p>
        </div>
        <a className="primary-action" href={tutorUrl}>
          <Plus size={18} /> Start a chat
        </a>
      </div>
      <div className="stats-grid">
        {statCards.map(({ label, value, note, icon: Icon, href }, i) => (
          <motion.a
            href={href}
            className="stat-card glass"
            key={label}
            initial={reduce ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.065, duration: 0.3 }}
            whileHover={reduce ? {} : { y: -3 }}
          >
            <div className="stat-top">
              <span className="icon-chip">
                <Icon size={19} />
              </span>
              <span>{label}</span>
              <ChevronRight size={15} />
            </div>
            <div className="stat-bottom">
              <strong className="stat-number">
                <Count value={value} />
              </strong>
              <span>{note}</span>
              <svg
                className="stat-decoration"
                viewBox="0 0 90 30"
                aria-hidden="true"
              >
                <path d="M2 26H88" />
                <path d="M2 22H20M26 22H44M50 22H68M74 22H88" />
              </svg>
            </div>
          </motion.a>
        ))}
      </div>
      <div className="home-columns">
        <div className="home-main-column">
          <section
            className="learning-launcher glass"
            aria-labelledby="session-title"
          >
            <div className="panel-heading">
              <div>
                <span className="eyebrow">YOUR NEXT SESSION</span>
                <h2 id="session-title">Learning tools</h2>
              </div>
              <span className="subtle-chip">
                <Brain size={14} /> Guided learning
              </span>
            </div>
            <p className="panel-description">
              Choose a guided chat, classroom, or reading session
            </p>
            <div className="launch-grid">
              <a className="launch-tile launch-socratic" href="/skill-chat?start=socratic">
                <span className="launch-icon">
                  <Brain size={24} />
                </span>
                <div>
                  <h3>Socratic tutor</h3>
                  <p>Work it out, one question at a time</p>
                </div>
                <span className="tile-action">
                  Start learning
                  <ChevronRight size={16} />
                </span>
              </a>
              <a
                className="launch-tile launch-classroom"
                href={classroomUrl}
                aria-label="Open classroom"
              >
                <span className="launch-icon">
                  <Presentation size={24} />
                </span>
                <div>
                  <h3>Classroom</h3>
                  <p>Turn a topic into an interactive lesson</p>
                </div>
                <span className="tile-action">
                  Create a lesson
                  <ChevronRight size={16} />
                </span>
              </a>
              <a className="launch-tile launch-library" href={libraryUrl}>
                <span className="launch-icon">
                  <BookOpen size={24} />
                </span>
                <div>
                  <h3>Your library</h3>
                  <p>Read, annotate, and connect ideas</p>
                </div>
                <span className="tile-action">
                  Open library
                  <ChevronRight size={16} />
                </span>
              </a>
            </div>
            <div className="launcher-footer">
              <span>
                <MessageCircle size={16} /> Have something specific in mind?
              </span>
              <a href={tutorUrl} aria-label="Open tutor">
                Ask in chat
                <ChevronRight size={15} />
              </a>
            </div>
          </section>
          <section
            className="activity-panel glass"
            id="weekly-activity"
            aria-labelledby="activity-title"
          >
            <div className="panel-heading">
              <div>
                <span className="eyebrow">THIS WEEK</span>
                <h2 id="activity-title">Weekly activity</h2>
              </div>
              <span className="subtle-chip">Mon – Sun</span>
            </div>
            <div className="activity-content">
              <div className="activity-summary">
                <div>
                  <strong>
                    <Count value={weeklyDone} />
                  </strong>
                  <span>plan tasks completed</span>
                </div>
                <p>
                  {weeklyDone
                    ? "Completed tasks in your personal plan"
                    : "Your completed plan tasks will appear here"}
                </p>
                <a className="text-link" href="#your-plan">
                  Open your plan
                  <ChevronRight size={14} />
                </a>
              </div>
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
        </div>
        <div className="home-side-column">
          <section
            className="plan-panel glass"
            id="your-plan"
            aria-labelledby="plan-title"
          >
            <div className="panel-heading">
              <div>
                <span className="eyebrow">PERSONAL STUDY</span>
                <h2 id="plan-title">Your plan</h2>
              </div>
              <span className="plan-ring">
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
              </span>
            </div>
            <div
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
            </div>
            <div className="plan-list">
              {tasks
                .filter(
                  (t) =>
                    filter === "all" ||
                    (filter === "done"
                      ? t.completedAt !== null
                      : t.completedAt === null),
                )
                .map((task, i) => (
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
                        <i
                          aria-hidden="true"
                          className={"category-marker marker-" + (i % 3)}
                        />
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
              {!tasks.length && (
                <div className="plan-empty">
                  <NotebookPen size={26} />
                  <strong>No tasks yet</strong>
                  <p>
                    {owner
                      ? "Add one thing you want to work on"
                      : "Sign in to keep a personal study plan"}
                  </p>
                  {!owner && (
                    <a href="/sign-in" className="text-link">
                      Sign in
                      <ChevronRight size={14} />
                    </a>
                  )}
                </div>
              )}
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
              {owner ? "Saved on this device" : "Your personal study plan"}
            </p>
          </section>
          <section
            className="recent-panel glass"
            aria-labelledby="recent-title"
          >
            <div className="panel-heading">
              <h2 id="recent-title">Your skill chats</h2>
              <a
                className="text-link"
                href="/skill-chat"
                aria-label="View all skill chats"
              >
                View all
              </a>
            </div>
            {chats.length > 0 ? (
              chats.slice(0, 2).map((chat, i) => (
                <a
                  href={"/skill-chat?id=" + encodeURIComponent(chat.chatId)}
                  className="recent-chat"
                  key={chat.chatId}
                >
                  <span className="recent-icon">
                    <Shapes size={19} />
                  </span>
                  <div>
                    <strong>Socratic tutor</strong>
                    <small>
                      {chat.nativeSessionId
                        ? "Continue your conversation"
                        : "Ready for your first question"}
                    </small>
                  </div>
                  <ChevronRight size={15} />
                </a>
              ))
            ) : (
              <div className="recent-empty">
                <MessageCircle size={22} />
                <div>
                  <strong>
                    {owner
                      ? "Start with a question"
                      : "Your saved conversations"}
                  </strong>
                  <p>
                    {owner
                      ? "Your saved skill chats will appear here"
                      : "Sign in to see your conversations"}
                  </p>
                </div>
              </div>
            )}
            <a className="recent-start" href="/skill-chat?start=socratic">
              <Plus size={15} /> Start a skill chat
            </a>
          </section>
        </div>
      </div>
      {error && (
        <div className="home-notice" role="alert">
          {error}
        </div>
      )}
      <div className="home-footnote">
        <span>Personal study</span>
        <a href={settingsUrl}>
          Connections & models
          <SettingsIcon />
        </a>
      </div>
    </div>
  );
}
function SettingsIcon() {
  return <ChevronRight size={14} />;
}
