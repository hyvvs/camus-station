"use client";
import {NativeRouteBoundary} from './native-route-boundary.jsx';
import {Activity} from 'react';
import {AppShellProvider} from '@tutor/context/AppShellContext';
import {I18nClientBridge} from '@tutor/i18n/I18nClientBridge';
import MotionProvider from '@tutor/components/common/MotionProvider';
import ToastViewport from '@tutor/components/common/ToastViewport';
import SettingsReturnTracker from '@tutor/components/settings/SettingsReturnTracker';
import {WorkspaceNavigation} from '@tutor/components/workspaces/WorkspaceNavigation';
import {AdaptiveProvider} from '@classroom/lib/adaptive/adaptive-provider';
import {ThemeProvider} from '@classroom/lib/hooks/use-theme';
import {I18nProvider} from '@classroom/lib/hooks/use-i18n';
import {WorkbenchShellExtensionsProvider} from '@classroom/lib/workbench/shell-extensions';
import {ModelSettingsInit} from '@classroom/components/model-settings-init';
import {AgentRegistryInit} from '@classroom/components/agent-registry-init';
import {StorageHealthNotice} from '@classroom/components/storage-health-notice';
import {AccessCodeGuard} from '@classroom/components/access-code-guard';
import {Toaster} from '@classroom/components/ui/sonner';

export function NativeProviders({engine,tutor,classroom,locale,resources,initialMobileLayout,tutorRoute,classroomRoute}){
 return <>
  <Activity mode={engine==='tutor'?'visible':'hidden'}><NativeRouteBoundary snapshot={tutorRoute}><AppShellProvider><SettingsReturnTracker/><WorkspaceNavigation/><MotionProvider><I18nClientBridge>{tutor}</I18nClientBridge></MotionProvider><ToastViewport/></AppShellProvider></NativeRouteBoundary></Activity>
  <Activity mode={engine==='classroom'?'visible':'hidden'}><NativeRouteBoundary snapshot={classroomRoute}><AdaptiveProvider initialMobileLayout={initialMobileLayout}><ThemeProvider><I18nProvider initialLocale={locale} initialResources={resources}><ModelSettingsInit/><AgentRegistryInit/><WorkbenchShellExtensionsProvider><AccessCodeGuard>{classroom}</AccessCodeGuard></WorkbenchShellExtensionsProvider><Toaster position="top-center"/><StorageHealthNotice/></I18nProvider></ThemeProvider></AdaptiveProvider></NativeRouteBoundary></Activity>
 </>;
}
