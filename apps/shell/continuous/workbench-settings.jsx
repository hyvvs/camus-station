"use client";
import {useEffect} from "react";
import {SettingsDialog as NativeSettings} from "@classroom/components/settings";

// The workbench has no classic home gear. Use its actual open state so
// opening from Camus and opening from the account menu share one dialog.
export function SettingsDialog(props){
  const {open,onOpenChange}=props;
  useEffect(()=>{
    if(open)return;
    const show=event=>{
      if(!document.querySelector("#merge-native-content .ws-root"))return;
      event.preventDefault();
      onOpenChange(true);
    };
    window.addEventListener("camus:open-workbench-settings",show);
    window.dispatchEvent(new Event("camus:workbench-settings-ready"));
    return ()=>window.removeEventListener("camus:open-workbench-settings",show);
  },[open,onOpenChange]);
  return <NativeSettings {...props}/>;
}
