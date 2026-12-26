"""Opt-in deployment wrapper; all native source and routes remain intact."""
from deeptutor.api.main import app
from workspace_route import install_workspace_route

def native_auth():
    from deeptutor.services import auth
    return auth

install_workspace_route(app,native_auth)

# Use the original native auth/learning guard and request-scoped path service.
from deeptutor.api.routers.auth import require_learning_surface
from deeptutor.services.path_service import get_path_service
from deeptutor.learning.models import ReadingLearningRecords
from progress_route import install_progress_route
install_progress_route(app,lambda:get_path_service().get_workspace_dir()/"learning",require_learning_surface,
                       lambda value:ReadingLearningRecords.model_validate(value).model_dump(mode="json"),lambda:native_auth().AUTH_ENABLED)

# Preserve the actual native configuration handlers, not a parallel settings store.
from deeptutor.api.routers.memory import router as native_memory_router
from settings_routes import install_memory_settings, install_memory_editor
install_memory_editor(app,require_learning_surface,lambda:native_auth().AUTH_ENABLED)
install_memory_settings(app,native_memory_router,require_learning_surface,lambda:native_auth().AUTH_ENABLED)

from deeptutor.api.routers.auth import require_admin
from deeptutor.api.routers.video_learning import settings_router as native_video_settings
from deeptutor.api.routers.settings import router as native_settings
from settings_routes import install_native_settings, VIDEO_CONTRACTS, PARSING_CONTRACTS
install_native_settings(app,native_video_settings,"/api/settings/video-learning",VIDEO_CONTRACTS,require_admin,lambda:native_auth().AUTH_ENABLED)
install_native_settings(app,native_settings,"/api/settings",PARSING_CONTRACTS,require_admin,lambda:native_auth().AUTH_ENABLED)

from catalog_writes import install_catalog_writes
install_catalog_writes(app, require_admin, lambda: native_auth().AUTH_ENABLED)

from skill_chat_route import install_skill_chat_route
install_skill_chat_route(app,require_learning_surface,lambda:native_auth().AUTH_ENABLED)

# Explicit deployment-only execution boundary; original standalone code stays intact.
from manim_route import install_contained_manim
install_contained_manim()

from document_word import install as install_word_structure
install_word_structure()

from document_routes import install_document_routes
install_document_routes(app, require_learning_surface, lambda: native_auth().AUTH_ENABLED)

from source_chat import install_source_chat
install_source_chat(app, require_learning_surface, lambda: native_auth().AUTH_ENABLED)

from os import environ
if environ.get("CAMUS_LOCAL_WORKSPACE") == "1":
    from teaching_privacy import install as install_teaching_privacy
    install_teaching_privacy()
