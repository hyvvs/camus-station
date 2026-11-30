'use client';

import { useState, useRef, useEffect, useCallback, useSyncExternalStore } from 'react';
import { Dialog, DialogContent, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { X, Settings, Boxes, CreditCard, GraduationCap, Sparkles } from 'lucide-react';
import { useI18n } from '@/lib/hooks/use-i18n';
import { useAgentRuntimeAvailable } from '@/lib/hooks/use-agent-runtime-available';
import { settingsSections } from '@/lib/model-settings/shape';
import { useModelSettingsView } from '@/lib/model-settings/use-model-settings';
import type { ApplyChange } from '@/lib/model-settings/client';
import { cn } from '@/lib/utils';
import { sandboxRequest } from '@/components/sandbox/client';
import { SandboxSettings } from './sandbox-settings';
import { GeneralSettings } from './general-settings';
import { SkillSettings } from './skill-settings';
import { TokenPlanSettings } from './token-plan-settings';
import { CourseModelMap } from './models';
import {
  ModelServicesPanel,
  SERVICE_TABS,
  SERVICE_TAB_DESCRIPTIONS,
  TAB_CAPABILITY,
  type ServiceTab,
} from './model-services';
import { ServerSettingsGate } from './server-settings';
import type { SettingsSection } from '@/lib/types/settings';

export { SERVICE_TAB_LABELS, type ServiceTab } from './model-services';

interface SettingsDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  initialSection?: SettingsSection;
}

const NAV: { id: SettingsSection; icon: typeof Settings; label: string }[] = [
  { id: 'token-plan', icon: CreditCard, label: 'settings.tokenPlan.nav' },
  { id: 'model-services', icon: Boxes, label: 'settings.modelServices.nav' },
  { id: 'course-models', icon: GraduationCap, label: 'settings.courseModels.nav' },
  { id: 'skills', icon: Sparkles, label: 'settings.skills.nav' },
  { id: 'sandbox', icon: Boxes, label: 'sandbox.settings.title' },
  { id: 'general', icon: Settings, label: 'settings.systemSettings' },
];

/**
 * The settings dialog. Token Plan, Model Services and Course Model show the
 * workspace's model configuration: it lives on the server, and every change
 * is written there as it is made. Token Plan and Model Services are listed
 * only where they can change something (see `settingsSections`); Course
 * Model always is. Skills and General are the user's own.
 */
export function SettingsDialog({ open, onOpenChange: changeOpen, initialSection }: SettingsDialogProps) {
  const { t } = useI18n();

  const integrated = useSyncExternalStore(() => () => {}, () => Boolean(document.documentElement.dataset.mergeNative), () => false);

  const [hostSaving, setHostSaving] = useState(0);
  const onOpenChange = (next: boolean) => { if (!integrated || !hostSaving || next) changeOpen(next); };
  const trackedSaves = useRef(new WeakMap<ApplyChange, ApplyChange>());
  const trackSave = (apply: ApplyChange): ApplyChange => {
    if (!integrated) return apply;
    let tracked = trackedSaves.current.get(apply);
    if (!tracked) { tracked = async (...args) => {
      setHostSaving(count => count + 1);
      try { return await apply(...args); } finally { setHostSaving(count => count - 1); }
    }; trackedSaves.current.set(apply, tracked); }
    return tracked;
  };
  useEffect(() => {
    if (!open || !integrated || !hostSaving) return;
    const guard = (event: MouseEvent) => {
      if (!event.button && !event.ctrlKey && !event.metaKey && (event.target as Element).closest?.('a[href]')) { event.preventDefault(); event.stopPropagation(); }
    };
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ''; };
    document.addEventListener('click', guard, true); window.addEventListener('beforeunload', warn);
    return () => { document.removeEventListener('click', guard, true); window.removeEventListener('beforeunload', warn); };
  }, [open, integrated, hostSaving]);

  // Navigation
  const [requestedSection, setActiveSection] = useState<SettingsSection>('token-plan');
  // Skills are served by the agent runtime (`/api/agent/skills` 404s without
  // it), so the section is offered only once the server says the runtime is
  // available. Until then — and on a deployment without it — the item is
  // hidden, and a request to open it lands on the first section instead.
  const skillsAvailable = useAgentRuntimeAvailable();
  const [sandboxSettingsAvailable, setSandboxSettingsAvailable] = useState(false);
  useEffect(() => {
    if (!open) return;
    let current = true;
    // The same server-side deployment/admin gate protects both discovery and writes.
    sandboxRequest('/api/sandbox/settings').then(
      () => {
        if (current) setSandboxSettingsAvailable(true);
      },
      () => {
        if (current) setSandboxSettingsAvailable(false);
      },
    );
    return () => {
      current = false;
    };
  }, [open]);
  // Until the model settings are read, every section is listed; each one
  // shows its own loading state.
  const modelView = useModelSettingsView();
  const sections = modelView ? settingsSections(modelView) : null;
  const serviceTabs = sections
    ? SERVICE_TABS.filter((tab) => sections.modelServices.includes(TAB_CAPABILITY[tab]))
    : SERVICE_TABS;
  const listed = (id: SettingsSection) =>
    id === 'sandbox'
      ? sandboxSettingsAvailable
      : id === 'skills'
        ? skillsAvailable
        : id === 'token-plan'
          ? !sections || sections.tokenPlan
          : id === 'model-services'
            ? serviceTabs.length > 0
            : true;
  const nav = NAV.filter(({ id }) => listed(id));
  // A section that is not listed (asked for, or the default) lands on the first one.
  const activeSection = listed(requestedSection) ? requestedSection : nav[0].id;
  // 「模型服务」分区内的服务 tab（沿用旧一级分区值）
  const [requestedTab, setServiceTab] = useState<ServiceTab>('providers');
  const serviceTab = serviceTabs.includes(requestedTab) ? requestedTab : serviceTabs[0];

  useEffect(() => {
    if (!open || !integrated) return;
    const navigate = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      if (detail?.engine !== 'classroom') return;
      if (hostSaving) { event.preventDefault(); return; }
      if (detail.close) { onOpenChange(false); event.preventDefault(); return; }
      const section = detail.section as SettingsSection;
      if (SERVICE_TABS.includes(section as ServiceTab)) { setServiceTab(section as ServiceTab); setActiveSection('model-services'); }
      else if (NAV.some(item => item.id === section)) setActiveSection(section);
      else return;
      event.preventDefault();
    };
    window.addEventListener('camus:settings-navigate', navigate);
    return () => window.removeEventListener('camus:settings-navigate', navigate);
  }, [open, integrated, hostSaving, serviceTabs.join(','), nav.map(item => item.id).join(',')]);

  // Navigate to initialSection when dialog opens
  useEffect(() => {
    if (open && initialSection) {
      if (SERVICE_TABS.includes(initialSection as ServiceTab)) {
        // eslint-disable-next-line react-hooks/set-state-in-effect -- Sync service tab from legacy section value
        setServiceTab(initialSection as ServiceTab);
        setActiveSection('model-services');
      } else {
        setActiveSection(initialSection);
      }
    }
  }, [open, initialSection]);

  // Resizable sidebar width
  const [sidebarWidth, setSidebarWidth] = useState(192);
  const [isResizing, setIsResizing] = useState(false);
  const resizeRef = useRef<{
    startX: number;
    startWidth: number;
  } | null>(null);

  const handleResizeStart = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      resizeRef.current = { startX: e.clientX, startWidth: sidebarWidth };
      setIsResizing(true);
    },
    [sidebarWidth],
  );

  useEffect(() => {
    if (!isResizing) return;

    const handleMouseMove = (e: MouseEvent) => {
      if (!resizeRef.current) return;
      const { startX, startWidth } = resizeRef.current;
      const delta = e.clientX - startX;
      const newWidth = Math.max(120, Math.min(360, startWidth + delta));
      setSidebarWidth(newWidth);
    };

    const handleMouseUp = () => {
      resizeRef.current = null;
      setIsResizing(false);
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
    document.body.style.userSelect = 'none';
    document.body.style.cursor = 'col-resize';

    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
      document.body.style.userSelect = '';
      document.body.style.cursor = '';
    };
  }, [isResizing]);

  // Get header content based on section
  const getHeaderContent = () => {
    switch (activeSection) {
      case 'model-services':
        return (
          <div>
            <h2 className="text-lg font-semibold">{t('settings.modelServices.nav')}</h2>
            <p className="text-xs text-muted-foreground">
              {t(SERVICE_TAB_DESCRIPTIONS[serviceTab])}
            </p>
          </div>
        );
      case 'course-models':
        return <h2 className="text-lg font-semibold">{t('settings.courseModels.nav')}</h2>;
      case 'sandbox':
        return <h2 className="text-lg font-semibold">{t('sandbox.settings.title')}</h2>;
      case 'general':
        return <h2 className="text-lg font-semibold">{t('settings.systemSettings')}</h2>;
      case 'skills':
        return (
          <>
            <Sparkles className="h-6 w-6 text-muted-foreground" />
            <h2 className="text-lg font-semibold">{t('settings.skills.title')}</h2>
          </>
        );
      case 'token-plan':
        return <h2 className="text-lg font-semibold">{t('settings.tokenPlan.nav')}</h2>;
      default:
        return null;
    }
  };

  const fillsHeight = activeSection === 'model-services' || activeSection === 'course-models';

  return (
    <Dialog open={open} onOpenChange={onOpenChange} modal={!integrated}>
      <DialogContent
        className="home-settings-dialog h-[85vh] p-0 gap-0 block max-sm:h-[100dvh] max-sm:max-w-none max-sm:rounded-none"
        data-camus-settings={integrated ? "true" : undefined}
        onInteractOutside={integrated ? event => event.preventDefault() : undefined}
        showCloseButton={false}
      >
        <DialogTitle className="sr-only">{t('settings.title')}</DialogTitle>
        <DialogDescription className="sr-only">{t('settings.description')}</DialogDescription>
        {/* Below `sm` the nav becomes a strip above the panel. */}
        <div className="flex h-full flex-col overflow-hidden sm:flex-row">
          <div data-merge-slot="settings-navigation" data-settings-engine="classroom" data-settings-busy={hostSaving ? "true" : undefined} data-settings-active={activeSection === 'model-services' ? serviceTab : activeSection} data-settings-available={JSON.stringify([...nav.map(item => item.id), ...serviceTabs])} />
          {/* Left Sidebar - Navigation */}
          <div
            className="flex flex-shrink-0 gap-1 overflow-x-auto border-b bg-muted/30 p-2 sm:block sm:w-[var(--settings-nav-width)] sm:space-y-1 sm:overflow-visible sm:border-b-0 sm:p-3"
            style={{ '--settings-nav-width': `${sidebarWidth}px` } as React.CSSProperties}
          >
            {nav.map(({ id, icon: Icon, label }) => (
              <button
                key={id}
                data-testid={`settings-nav-${id}`}
                onClick={() => setActiveSection(id)}
                className={cn(
                  'flex shrink-0 items-center gap-3 whitespace-nowrap px-3 py-2 text-sm rounded-lg transition-colors text-left min-w-0 sm:w-full sm:whitespace-normal',
                  activeSection === id
                    ? 'bg-primary/10 text-primary font-medium'
                    : 'hover:bg-muted',
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{t(label)}</span>
              </button>
            ))}
          </div>

          {/* Sidebar resize handle */}
          <div
            onMouseDown={(e) => handleResizeStart(e)}
            className="hidden flex-shrink-0 w-[5px] cursor-col-resize group sm:flex justify-center"
          >
            <div className="w-px h-full bg-border group-hover:bg-primary/50 transition-colors" />
          </div>

          {/* Right - Configuration Panel */}
          <div className="flex-1 flex flex-col overflow-hidden min-w-0">
            {/* Header */}
            <div className="flex items-center justify-between gap-3 border-b p-4 sm:p-5">
              <div className="flex items-center gap-3">{getHeaderContent()}</div>
              <div className="flex items-center gap-2">
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t('common.close')}
                  disabled={integrated && !!hostSaving}
                  onClick={() => onOpenChange(false)}
                >
                  <X className="h-4 w-4" />
                </Button>
              </div>
            </div>

            {/* Content */}
            <div
              className={cn(
                'p-3 sm:p-5',
                fillsHeight ? 'flex min-h-0 flex-1 flex-col pt-3' : 'flex-1 overflow-y-auto',
              )}
            >
              {activeSection === 'general' && <GeneralSettings />}
              {activeSection === 'sandbox' && <SandboxSettings />}

              {activeSection === 'skills' && <SkillSettings />}

              {activeSection === 'token-plan' && (
                <ServerSettingsGate>
                  {(view, apply) => <TokenPlanSettings view={view} apply={trackSave(apply)} />}
                </ServerSettingsGate>
              )}

              {activeSection === 'course-models' && (
                <ServerSettingsGate>
                  {(view, apply) => (
                    <CourseModelMap
                      view={view}
                      apply={trackSave(apply)}
                      onManageProviders={() => {
                        setServiceTab('providers');
                        setActiveSection('model-services');
                      }}
                    />
                  )}
                </ServerSettingsGate>
              )}

              {activeSection === 'model-services' && (
                <ServerSettingsGate>
                  {(view, apply) => (
                    <ModelServicesPanel
                      view={view}
                      apply={trackSave(apply)}
                      tabs={serviceTabs}
                      tab={serviceTab}
                      onTabChange={setServiceTab}
                    />
                  )}
                </ServerSettingsGate>
              )}
            </div>

            {/* Footer: every change is saved as it is made; only close here. */}
            <div className="flex items-center justify-end gap-3 px-5 py-3 border-t bg-muted/30">
              <Button variant="outline" size="sm" disabled={integrated && !!hostSaving} onClick={() => onOpenChange(false)}>
                {t('settings.close')}
              </Button>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
