# ADDENDUM: Unified Glass Desktop Experience & Interaction System

## 1. Core Product Vision

Build one cohesive desktop application that combines every feature and capability from DeepTutor and OpenMAIC, alongside all newly developed functionality, into a single unified UI/UX.

This must not feel like two applications embedded inside another application.

The user should experience one product, one design language, one navigation system, one settings system, one appearance engine, and one consistent interaction model.

Preserve the functionality of both upstream projects. Do not remove, simplify, or silently sacrifice existing capabilities to achieve visual consistency.

Use shared application infrastructure and chrome while retaining the underlying upstream functionality and service boundaries.

## 2. Visual Direction: Glassmorphic Desktop Environment

Use the uploaded Clack application screenshots as the primary aesthetic reference.

The intention is to capture the visual language, not recreate Clack's branding or copy its exact layout.

### Essential visual characteristics

- Dark, translucent glass surfaces throughout the application.
- A customizable photographic or artistic background image visible behind application windows and panels.
- Realistic backdrop blur and layered transparency.
- Subtle glass borders, inner highlights, reflections, and depth.
- Floating navigation elements and rounded glass controls.
- Carefully balanced lighting, gradients, and contrast.
- Smooth transitions between pages, panels, dialogs, and settings.
- A consistent material system across every feature.

The glass treatment must apply to:
- Application navigation and toolbars.
- Sidebars and workspace panels.
- Chat interfaces and message bubbles.
- Classroom interfaces.
- Skills Hub.
- Agent workspaces.
- Settings windows.
- Dialogs, dropdowns, menus, and popovers.
- Inputs, buttons, terminal panels, and other interactive elements.

Do not create a glass homepage with ordinary, unrelated interfaces everywhere else.

The entire product must feel like the same application.

## 3. Advanced Appearance Customization

Create a dedicated Appearance section in Settings.

### Themes
- Multiple professionally designed built-in themes.
- Theme selection through attractive visual preview cards.
- Create custom themes.
- Import and export themes.
- Duplicate, rename, and delete custom themes.
- Customize accent colors, surfaces, borders, text, and other design tokens.
- Persist selections across restarts.
- Apply themes consistently to all application modules and upstream interfaces.

### Custom Backgrounds
Users must be able to:
- Select a custom local background image.
- Replace or remove the current image.
- Preview changes before applying.
- Adjust background opacity and visibility.
- Adjust background blur.
- Adjust image positioning and scaling.
- Customize background tint and lighting treatment.

### Glass Customization

Expose controls for:
- Surface transparency.
- Backdrop blur intensity.
- Background brightness.
- Background tint.
- Glass surface appearance.
- Border and highlight intensity.

Changes should update the interface immediately, without requiring an application restart.

### Editor Appearance

Provide separate editor syntax themes, with an automatic option that follows the application theme.

All appearance settings must have sensible defaults and accessibility fallbacks.

## 4. Global Keyboard Shortcut System

Keyboard shortcuts must be a first-class part of the application, not an afterthought.

Implement a centralized shortcut registry shared by all application modules.

Initial default shortcuts:

| Shortcut | Action |
|---|---|
| Ctrl + , | Open Settings |
| Ctrl + Shift + P | Open Command Palette |
| Ctrl + P | Quick Open |
| Ctrl + Shift + F | Global Search |
| Ctrl + B | Toggle Sidebar |
| Ctrl + J | Toggle Terminal |
| Alt + Left | Navigate Back |
| Alt + Right | Navigate Forward |
| Escape | Close active dialog or overlay |
| Ctrl + / | Show Keyboard Shortcuts |

Use Cmd equivalents on macOS.

### Shortcut Settings

Create a dedicated Keyboard Shortcuts settings page.

It must support:
- Searching shortcuts by name or key combination.
- Viewing shortcuts grouped by category.
- Recording and assigning new shortcuts.
- Detecting conflicting shortcuts.
- Showing which commands are affected by conflicts.
- Resetting individual shortcuts.
- Restoring all default shortcuts.
- Persisting user-defined shortcuts.
- Displaying shortcuts beside their corresponding commands throughout the application.

### Global Command Palette

Create one application-wide command palette.

It should expose available application actions, including:
- Navigation.
- Opening settings.
- Switching workspaces.
- Starting chats.
- Creating classrooms.
- Accessing skills.
- Opening agents.
- Searching content.
- Running available commands.

Commands should be context-aware where appropriate.

Every feature should be discoverable through the command palette where a meaningful action exists.

Avoid intercepting normal typing or overriding important operating-system and browser shortcuts.

## 5. Unified Navigation and Interaction

All application functionality must be accessible through one coherent navigation structure.

Use a consistent application shell across:
- Home.
- Chat.
- Skills.
- Classroom.
- Library.
- Settings.
- Other feature workspaces.

Upstream interfaces must be rendered within the shared application chrome.

There must never be two competing navigation systems, two headers, or separate-looking applications.

Related features should be grouped into sensible workspaces rather than overwhelming the primary navigation.

The user must be able to move between features without losing the feeling of being in the same product.

## 6. Unified Settings Architecture

Settings must be centralized.

Avoid separate, duplicated settings pages for DeepTutor, OpenMAIC, and newly developed features.

Organize settings into understandable categories, including:
- General.
- Appearance.
- Keyboard Shortcuts.
- Connections & Models.
- Agents & Tools.
- Skills.
- Workspace.
- Privacy & Security.

Where upstream settings already exist, integrate their functionality into the unified settings experience without losing configuration options.

## 7. Technical Requirements

- Establish one shared design-token and theme system.
- Make the theme system available to all application modules.
- Keep upstream integrations compatible with their existing APIs.
- Avoid unnecessary modifications to upstream source code.
- Prefer shared components, upstream theme configuration, and proxy-level styling.
- Persist user preferences appropriately.
- Ensure background images and theme settings survive application restarts.
- Support Windows and macOS keyboard conventions.
- Provide reduced-transparency and reduced-motion alternatives.
- Maintain WCAG 2.2 AA accessibility.
- Avoid excessive backdrop-filter layers and unnecessary rendering costs.

## 8. Acceptance Criteria

The implementation is not complete until:

1. All DeepTutor and OpenMAIC functionality remains accessible.
2. All features operate within one consistent application shell.
3. Every application module uses the shared design system.
4. Custom backgrounds can be selected, adjusted, replaced, and removed.
5. Transparency and blur controls work in real time.
6. Built-in and custom themes persist correctly.
7. Keyboard shortcuts work across the application.
8. Users can customize shortcuts and resolve conflicts.
9. The command palette exposes real application actions.
10. Settings are centralized and functional.
11. No decorative controls or fake functionality are introduced.
12. Production screenshots demonstrate consistency across Home, Chat, Skills, Classroom, and Settings.

The Clack screenshots are the visual direction for the application material, customization experience, and overall aesthetic.

Do not treat this as a request to simply apply a dark theme or glass CSS to the existing interfaces.

**The objective is a complete, unified, customizable desktop application experience.**
## Traceability and references

Owner-approved 2026-11-30. Supplements UI-STANDARD.md; the Clack material reference takes precedence over the older Lyceum reference. Mandatory parity rows C39-C54 include the requirements here. Images: [workspace](design-reference/clack-1.png), [themes](design-reference/clack-2.png), [custom themes](design-reference/clack-3.png), [background controls](design-reference/clack-4.png). These images are design references only.
