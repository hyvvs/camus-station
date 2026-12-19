"use client";
import {useState} from "react";
import ChatPage from "@tutor/app/(workspace)/chat/page";
import WorkspaceLayout from "@tutor/app/(workspace)/layout";
import {AppShellProvider} from "@tutor/context/AppShellContext";
import {I18nClientBridge} from "@tutor/i18n/I18nClientBridge";
import {ClassicHomePage} from "@classroom/app/classic-home";
import {AdaptiveProvider} from "@classroom/lib/adaptive/adaptive-provider";
import {ThemeProvider} from "@classroom/lib/hooks/use-theme";
import {I18nProvider} from "@classroom/lib/hooks/use-i18n";
import {WorkbenchShellExtensionsProvider} from "@classroom/lib/workbench/shell-extensions";
export default function Probe() {
 const [view,setView]=useState("tutor");
 return <div><nav><button onClick={()=>setView("tutor")}>Chat</button><button onClick={()=>setView("classroom")}>Classroom</button></nav>
 {view==="tutor"?<AppShellProvider><I18nClientBridge><WorkspaceLayout><ChatPage/></WorkspaceLayout></I18nClientBridge></AppShellProvider>:
 <AdaptiveProvider initialMobileLayout={false}><ThemeProvider><I18nProvider><WorkbenchShellExtensionsProvider><ClassicHomePage/></WorkbenchShellExtensionsProvider></I18nProvider></ThemeProvider></AdaptiveProvider>}
 </div>;
}
