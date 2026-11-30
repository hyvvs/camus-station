import { tutorLink, classroomLink, navigation } from "../lib/navigation.mjs";
import { Desktop } from "./desktop.jsx";

export function Frame({ config, active = "home", children }) {
  const links = {
    home: "/",
    chat: tutorLink(config, "chat"),
    skills: "/skills",
    classroom: classroomLink(config),
    library: tutorLink(config, "learning"),
    settings: tutorLink(config, "settings"),
    socratic: "/skill-chat",
  };
  const tools = navigation.flatMap((section) =>
    section.entries.map((entry) => ({
      label: entry.label,
      href:
        section.app === "openmaic"
          ? classroomLink(
              config,
              entry.path === "/workspace" ? "workspace" : "home",
            )
          : tutorLink(
              config,
              {
                "/chat": "chat",
                "/learning": "learning",
                "/learning/reading": "reading",
                "/learning/books": "books",
                "/learning/practice": "practice",
                "/knowledge-bases": "knowledge",
                "/co-writer": "notebook",
                "/memory": "memory",
                "/kanban": "tasks",
                "/settings": "settings",
              }[entry.path],
            ),
    })),
  );
  return (
    <Desktop active={active} links={links} tools={tools}>
      {children}
    </Desktop>
  );
}
