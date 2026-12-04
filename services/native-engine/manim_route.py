"""Opt-in deployment adapter around the unchanged original Manim pipeline.

The native pipeline still owns retries, repair prompts, visual/geometry review,
publication, paths and result models. Only render/probe execution moves across
the private worker boundary. Standalone upstream/CLI remains unchanged.
"""
import asyncio
import base64
from contextvars import ContextVar
import functools
import os
from pathlib import Path
import stat

from manim_transport import ContainedRenderError, RenderTransport, output_path
from manim_materials import private_component

_scope = ContextVar("camus_manim_workspace", default=None)
_installed = False


def snapshot_workspace(root):
    """Copy only the frozen native content workspace, never account/app data.

Private application/credential files and external symlinks are not inputs. A large workspace
fails explicitly rather than silently dropping a material. No input is mounted
in the worker, and no generated request can choose another root.
"""
    if root is None:
        return []
    root = Path(root).resolve(strict=True)
    if os.name != "posix" or os.open not in os.supports_dir_fd:
        raise ContainedRenderError("Workspace snapshots require the Linux container runtime")
    assets = []
    size = 0
    scanned = 0
    def open_relative(parts):
        fd=os.dup(directory_fd)
        try:
            for name in parts:
                child=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
                os.close(fd)
                fd=child
            return fd
        except BaseException:
            os.close(fd)
            raise
    def walk(current_fd, parts=(), ancestors=frozenset()):
        current=os.fstat(current_fd)
        identity=(current.st_dev,current.st_ino)
        if identity in ancestors:
            return
        ancestors=ancestors|{identity}
        nonlocal size, scanned
        for name in os.listdir(current_fd):
            scanned += 1
            if scanned > 10000:
                raise ContainedRenderError("Animation workspace scan exceeds 10000 entries; select a smaller workspace")
            relative = (*parts, name)
            if private_component(name):
                continue
            info = os.stat(name, dir_fd=current_fd, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                try:
                    resolved=root.joinpath(*relative).resolve(strict=True).relative_to(root)
                except (ValueError,RuntimeError,FileNotFoundError):
                    continue
                if any(private_component(part) for part in resolved.parts):
                    continue
                fd=open_relative(resolved.parts)
            else:
                flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
                fd = os.open(name, flags, dir_fd=current_fd)
            try:
                info = os.fstat(fd)
                if stat.S_ISDIR(info.st_mode):
                    walk(fd, relative, ancestors)
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise ContainedRenderError("A workspace material is not a regular file")
                size += info.st_size
                if size > 32*1024*1024 or len(assets) >= 1024:
                    raise ContainedRenderError("Animation materials exceed 32 MiB/1024 files; use a smaller content workspace")
                with os.fdopen(os.dup(fd), "rb") as handle:
                    data = handle.read(32*1024*1024+1)
                if len(data) != info.st_size:
                    raise ContainedRenderError("A workspace material changed during preparation; retry")
                assets.append({"path":"/".join(relative), "data":base64.b64encode(data).decode()})
            finally:
                os.close(fd)
    directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        walk(directory_fd)
    finally:
        os.close(directory_fd)
    return assets


def publish_files(base, files):
    base = Path(base).resolve()
    if os.name != "posix" or os.open not in os.supports_dir_fd:
        raise ContainedRenderError("Artifact publication requires the Linux container runtime")
    root_fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for relative, data in files.items():
            parts = output_path(relative).split("/")
            cursor_fd = os.dup(root_fd)
            temporary = ".camus-render-" + os.urandom(16).hex()
            try:
                for part in parts[:-1]:
                    try:
                        os.mkdir(part, dir_fd=cursor_fd)
                    except FileExistsError:
                        pass
                    child_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=cursor_fd)
                    os.close(cursor_fd)
                    cursor_fd = child_fd
                fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=cursor_fd)
                with os.fdopen(fd, "wb") as handle:
                    handle.write(data)
                os.replace(temporary, parts[-1], src_dir_fd=cursor_fd, dst_dir_fd=cursor_fd)
            finally:
                try:
                    os.unlink(temporary, dir_fd=cursor_fd)
                except FileNotFoundError:
                    pass
                os.close(cursor_fd)
    finally:
        os.close(root_fd)


def worker_code(code, root):
    if not root:
        return code
    # Native prompts use workspace-relative paths/the workspace handle. Honor
    # older physical references too, without mounting the physical API tree.
    root = Path(root).resolve()
    for prefix in sorted({str(root), root.as_posix(), str(root).replace("\\", "/")}, key=len, reverse=True):
        code = code.replace(prefix, "/job/workspace")
    return code


def install_contained_manim():
    global _installed
    endpoint = os.environ.get("CAMUS_MANIM_WORKER_URL", "")
    if not endpoint or _installed:
        return
    if endpoint != "http://manim-worker:8086":
        raise RuntimeError("The animation worker must use its dedicated private Compose service")
    from deeptutor.agents.math_animator import layout_probe
    from deeptutor.agents.math_animator.models import RenderResult, VisualReviewResult
    from deeptutor.agents.math_animator.pipeline import MathAnimatorPipeline
    from deeptutor.agents.math_animator.renderer import ManimRenderError, ManimRenderService, YON_IMAGE_PATTERN
    transport = RenderTransport(endpoint)
    original_pipeline = MathAnimatorPipeline.run_render

    @functools.wraps(original_pipeline)
    async def scoped_pipeline(self, **kwargs):
        token = _scope.set(self.workspace_root)
        try:
            return await original_pipeline(self, **kwargs)
        finally:
            _scope.reset(token)

    async def geometry(code):
        root = _scope.get()
        assets = await asyncio.to_thread(snapshot_workspace, root)
        try:
            value, _ = await transport.run(dict(operation="probe", code=worker_code(code, root), assets=assets))
        except (ContainedRenderError, TimeoutError) as exc:
            raise ManimRenderError("Contained animation review failed: " + str(exc)) from exc
        return VisualReviewResult.model_validate(value) if value is not None else None

    async def render(self, *, code, output_mode, quality):
        await self._emit_progress("Preparing animation in the isolated renderer.")
        assets = await asyncio.to_thread(snapshot_workspace, self.workspace_root)
        try:
            value, files = await transport.run(dict(operation="render", code=worker_code(code,self.workspace_root),
                            output_mode=output_mode, quality=quality, turn_id=self.turn_id, assets=assets), self._emit_progress)
            result = RenderResult.model_validate(value)
            # Keep original source bytes in the original native source path.
            source = "source/scene_image.py" if output_mode == "image" else "source/scene.py"
            if source not in files:
                raise ContainedRenderError("Contained renderer omitted its source")
            files[source] = code.encode("utf-8")
            if output_mode == "image":
                for index, match in enumerate(YON_IMAGE_PATTERN.finditer(code),start=1):
                    block=f"source/image_block_{index:02d}.py"
                    if block not in files:
                        raise ContainedRenderError("Contained renderer omitted an original image source block")
                    files[block]=match.group(2).strip().encode("utf-8")
            for artifact in result.artifacts:
                if Path(artifact.filename).name != artifact.filename or "artifacts/"+artifact.filename not in files:
                    raise ContainedRenderError("Contained renderer returned an invalid artifact")
            publish_files(self.base_dir, files)
            result.artifacts = [self._build_artifact(self.artifacts_dir/a.filename, a.type, a.content_type, a.label)
                                for a in result.artifacts]
            source_path = self.base_dir/source
            result.source_code_path = (source_path.relative_to(self.workspace_root).as_posix()
                                       if self.workspace_root is not None else str(source_path))
            return result
        except (ContainedRenderError, TimeoutError) as exc:
            raise ManimRenderError("Contained animation render failed: " + str(exc)) from exc

    ManimRenderService.render = render
    layout_probe.geometry_review = geometry
    MathAnimatorPipeline.run_render = scoped_pipeline
    _installed = True
