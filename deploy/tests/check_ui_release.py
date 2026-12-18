"""Run the production UI suite in one isolated test stack. No builds or owner sessions."""
import argparse
import os
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from check_combined_native_sso import main as exercise

INVENTORY_CHECKS = """
DIRECT_WORKSPACE_UI_CHECKS CONTINUOUS_NATIVE_CHECKS CONTINUOUS_OWNER_ADMIN_CHECKS
CONTINUOUS_FRONTEND_CHECKS CAPABILITY_READINESS_CHECKS MATERIAL_RESOLUTION_CHECKS
MATERIAL_SELECTION_CHECKS MATERIAL_CATALOG_CHECKS NATIVE_IDENTITY_CHECKS
"""

CHECKS = INVENTORY_CHECKS + """
NATIVE_SYSTEM_COPY_CHECKS CLASSROOM_IDENTITY_CHECKS SAVED_MASTERY_UI_CHECKS
SAVED_VIDEO_UI_CHECKS KNOWLEDGE_UI_CHECKS SAVED_BOOK_UI_CHECKS
CHAT_RECOVERY_CHECKS SETTINGS_SYNC_CHECKS CONTEXT_RESOLUTION_CHECKS
SELECTED_CONTEXT_CHECKS UI_CLASSROOM_CHECKS UI_AUDIT_CONTRAST
CONTINUOUS_STATE_CHECKS CONTINUOUS_APPEARANCE_CHECKS CONTINUOUS_WORK_CHECKS
CONTINUOUS_LIGHT_CHECKS CONTINUOUS_EXPIRY_CHECKS CONTINUOUS_ASSET_FAILURE_CHECKS
CONTINUOUS_SCROLL_CHECKS UI_COHERENCE_MOBILE_CHECKS UI_COHERENCE_RETRY_CHECKS
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    roles = ("shell", "classroom", "gateway", "tutor-api", "tutor-web")
    for role in roles:
        parser.add_argument("--" + role, required=True, help="Local sha256: image ID")
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--packaged-provider-only", action="store_true", help="Repeat the provider checks with the private packaged proxy and API")
    subset.add_argument("--provider-only", action="store_true", help="Exercise saved Partners, channel settings and Classroom role changes offline")
    subset.add_argument("--packaged-source-only", action="store_true", help="Repeat the document and media workflow with the private desktop runtime")
    subset.add_argument("--source-only", action="store_true", help="Exercise native ingestion, retrieval and citations with an offline provider")
    subset.add_argument("--home-only", action="store_true", help="Exercise library, saved work and plan recovery in the production Home")
    subset.add_argument("--settings-only", action="store_true",
                        help="Exercise shared Settings, native assignments, provider execution and chat recovery")
    subset.add_argument("--inventory-only", action="store_true",
                        help="Check routes, branding, layout and accessible names without the full workflow suite")
    opts = parser.parse_args()
    images = {"COMBINED_" + key.upper() + "_IMAGE": value
              for key, value in vars(opts).items() if key.replace("_", "-") in roles}
    if shutil.disk_usage(Path(os.environ.get("SystemDrive", "C:") + "/") if os.name == "nt" else "/").free < 12 * 2**30:
        raise RuntimeError("Keep at least 12 GiB free before starting the UI batch")
    checks = INVENTORY_CHECKS if opts.inventory_only else CHECKS
    providers = opts.provider_only or opts.packaged_provider_only
    sources = opts.source_only or opts.packaged_source_only
    if opts.home_only or sources or providers:
        checks = INVENTORY_CHECKS + " CLASSROOM_IDENTITY_CHECKS"
    if opts.settings_only:
        checks = INVENTORY_CHECKS + " CLASSROOM_IDENTITY_CHECKS SETTINGS_SYNC_CHECKS CHAT_RECOVERY_CHECKS"
    os.environ.update(dict.fromkeys(checks.split(), "1"))
    os.environ["UI_BRANDING_AUDIT"] = "acceptance"
    if providers:
        exercise(ui_images=images, provider_only=True, packaged_provider=opts.packaged_provider_only)
        return
    if sources:
        exercise(ui_images=images, source_only=True, packaged_provider=opts.packaged_source_only)
        return
    if opts.home_only:
        exercise(ui_images=images, home_only=True)
        return
    if opts.settings_only:
        exercise(ui_images=images, settings_only=True)
        return
    if not opts.inventory_only:
        os.environ.update(UI_COHERENCE_CHECKS="acceptance", UI_TOOL_PERMISSION_CHECKS="acceptance")
    exercise(ui_images=images)


if __name__ == "__main__":
    main()
