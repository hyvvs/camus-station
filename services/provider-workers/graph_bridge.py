"""Keep index publication and provider choice with the native Knowledge service."""
from contextlib import nullcontext
from dataclasses import fields, is_dataclass
import inspect
from pathlib import Path
from types import SimpleNamespace

from deeptutor.multi_user.context import get_current_user, set_current_user, reset_current_user
from deeptutor.multi_user.models import CurrentUser, UserScope
from deeptutor.services.embedding.config import EmbeddingConfig, embedding_config_scope, scoped_embedding_config
from deeptutor.services.llm.config import LLMConfig
from deeptutor.services.model_selection.llm import LLMSelection
from deeptutor.services.rag.pipelines.graphrag import config as graph_config, errors
from deeptutor.services.rag.pipelines.graphrag.pipeline import GraphRagPipeline
from deeptutor.services.rag.pipelines.lightrag import config as light_config
from deeptutor.services.rag.pipelines.lightrag.indexing_policy import IndexingLLMSnapshot, IndexingPolicySnapshot
from deeptutor.services.rag.pipelines.lightrag.pipeline import BatchOutcome, LightRagBatchError, LightRagPipeline

from worker import Worker, WorkerError, enabled


def plain(value):
    """Serialize only data. Never copy a live traffic controller, callable or client."""
    if isinstance(value, Path):
        return str(value)
    if is_dataclass(value):
        return {f.name: plain(getattr(value, f.name)) for f in fields(value) if f.name != "traffic_controller"}
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value


def owner(data):
    scope = data["scope"]
    return CurrentUser(**{**data, "scope": UserScope(**{**scope, "root": Path(scope["root"])})})


def policy(data):
    for role in ("extract", "vlm"):
        entry = data.get(role)
        if entry:
            entry["config"] = LLMConfig(**entry["config"])
            entry["owner"] = owner(entry["owner"])
            if entry["selection"]:
                entry["selection"] = LLMSelection(**entry["selection"])
            data[role] = IndexingLLMSnapshot(**entry)
    if data["embedding_config"]:
        data["embedding_config"] = EmbeddingConfig(**data["embedding_config"])
    return IndexingPolicySnapshot(**data)


def outcome(data):
    return BatchOutcome(**{**data, "processed": tuple(data["processed"]), "missing": tuple(data["missing"])})


async def remote(profile, method, callback=None, **args):
    async def receive(packet):
        if callback and packet["event"] == "progress":
            result = callback(*packet["args"])
            if inspect.isawaitable(result):
                await result

    args.update(user=get_current_user(), embedding=scoped_embedding_config())
    try:
        async with Worker(profile, receive) as worker:
            return await worker.request(method, **plain(args))
    except WorkerError as exc:
        if exc.kind == "LightRagBatchError" and exc.details:
            raise LightRagBatchError(outcome(exc.details)) from None
        # Native model exceptions have stable codes and retry flags. Only accept
        # classes declared in the typed error module. Some constructors require
        # private model parameters that must never travel back over the pipe.
        kind = vars(errors).get(exc.kind)
        if isinstance(kind, type) and issubclass(kind, errors.GraphRagPipelineError):
            failure = kind.__new__(kind)
            RuntimeError.__init__(failure, exc.details or "Check the selected graph provider in Settings.")
            raise failure from None
        raise


class GraphPipeline(GraphRagPipeline):
    async def _index(self, method, kb_name, file_paths, kwargs):
        return await remote("graph", method, kwargs.get("indexed_file_callback"),
                            base=self.kb_base_dir, kb=kb_name, paths=file_paths,
                            settings=graph_config.build_settings(),
                            receipt=bool(kwargs.get("indexed_file_callback")))

    async def initialize(self, kb_name, file_paths, **kwargs):
        return await self._index("initialize", kb_name, file_paths, kwargs)

    async def add_documents(self, kb_name, file_paths, **kwargs):
        return await self._index("add_documents", kb_name, file_paths, kwargs)

    async def search(self, query, kb_name, **kwargs):
        return await remote("graph", "search", base=self.kb_base_dir, kb=kb_name,
                            query=query, mode=self._resolve_mode(kb_name, kwargs),
                            query_config=graph_config.query_config_from_settings())


async def probe_completion_model(llm_cfg):
    # The catalog returns a runtime model, which need not be an LLMConfig.
    data = {field.name: getattr(llm_cfg, field.name) for field in fields(LLMConfig)
            if field.name != "traffic_controller" and hasattr(llm_cfg, field.name)}
    return await remote("graph", "probe", config=data)


class LightPipeline(LightRagPipeline):
    async def _run_indexing(self, working_dir, file_paths, progress_callback, snapshot=None, *,
                            embedding_config=None):
        from deeptutor.services.rag.pipelines.lightrag.indexing_policy import freeze_default_snapshot

        data = await remote("light", "index", progress_callback, base=self.kb_base_dir, root=working_dir,
                            paths=file_paths, snapshot=snapshot or freeze_default_snapshot(),
                            selected=embedding_config)
        return outcome(data)

    async def search(self, query, kb_name, **kwargs):
        from deeptutor.services.config import load_lightrag_settings
        from deeptutor.services.rag.pipelines.lightrag.roles import resolve_query_roles
        from deeptutor.services.rag.pipelines.lightrag.storage import latest_published_root
        from deeptutor.services.rag.kb_paths import resolve_kb_dir
        if not latest_published_root(resolve_kb_dir(self.kb_base_dir, kb_name)):
            return await super().search(query, kb_name, **kwargs)
        roles = resolve_query_roles()
        return await remote("light", "search", base=self.kb_base_dir, kb=kb_name, query=query,
                            mode=self._resolve_mode(kb_name, kwargs), settings=load_lightrag_settings(),
                            roles=roles)


def install():
    # The factory imports these classes lazily. Install before the app creates a pipeline.
    if enabled("graph") and not graph_config.is_graphrag_available():
        from deeptutor.services.rag.pipelines.graphrag import engine, pipeline
        pipeline.GraphRagPipeline = GraphPipeline
        graph_config.is_graphrag_available = lambda: True
        engine.probe_completion_model = probe_completion_model
    if enabled("light") and not light_config.is_lightrag_available():
        from importlib.metadata import distributions
        from deeptutor.services.rag.pipelines.lightrag import engine, pipeline
        from worker import ROOT
        version = next(d.version for d in distributions(path=[str(ROOT / "light")])
                       if d.name.lower().replace("_", "-") == engine.LIGHTRAG_DISTRIBUTION)
        if version != engine.LIGHTRAG_VERSION:
            raise RuntimeError("Incompatible LightRAG worker")
        pipeline.LightRagPipeline = LightPipeline
        light_config.is_lightrag_available = lambda: True
        engine.installed_version = lambda: version


class Session:
    """One native operation per child. Workspaces and accepted models are request-scoped."""
    def __init__(self, profile, emit):
        self.profile = profile
        self.emit = emit

    def progress(self, *args):
        self.emit({"event": "progress", "args": plain(args)})

    async def call(self, method, args):
        token = set_current_user(owner(args["user"]))
        try:
            binding = args["embedding"]
            with embedding_config_scope(EmbeddingConfig(**binding)) if binding else nullcontext():
                return await self.run(method, args)
        finally:
            reset_current_user(token)

    async def run(self, method, args):
        if self.profile == "graph":
            from deeptutor.services.rag.pipelines.graphrag import engine
            if method == "probe":
                return await engine.probe_completion_model(SimpleNamespace(**args["config"]))
            pipeline = GraphRagPipeline(kb_base_dir=args["base"])
            if method in ("initialize", "add_documents"):
                graph_config.build_settings = lambda **kw: args["settings"]
                operation = pipeline.initialize if method == "initialize" else pipeline.add_documents
                return await operation(args["kb"], args["paths"],
                                       indexed_file_callback=self.progress if args["receipt"] else None)
            engine.query_config_from_settings = lambda: graph_config.GraphRagQueryConfig(**args["query_config"])
        else:
            pipeline = LightRagPipeline(kb_base_dir=args["base"])
            if method == "index":
                return plain(await pipeline._run_indexing(
                    Path(args["root"]), args["paths"], self.progress, policy(args["snapshot"]),
                    embedding_config=EmbeddingConfig(**args["selected"]) if args["selected"] else None))
            from deeptutor.services import config
            from deeptutor.services.rag.pipelines.lightrag import roles
            resolved = {}
            for name, row in args["roles"].items():
                row.update(config=LLMConfig(**row["config"]), owner=owner(row["owner"]))
                resolved[name] = roles.RoleCall(**row)
            roles.resolve_query_roles = lambda: resolved
            config.load_lightrag_settings = lambda: args["settings"]
        if method != "search":
            raise ValueError("Invalid graph operation")
        result = await pipeline.search(args["query"], args["kb"], mode=args["mode"])
        if result.get("error_type") == "retrieval_error":
            result["answer"] = "Could not query this index. Check the selected models and retry."
        return result

    def failure(self, exc):
        if isinstance(exc, errors.GraphRagPipelineError):
            return str(exc)
        if isinstance(exc, LightRagBatchError):
            data = plain(exc.outcome)
            for key in ("failed", "preflight_failed"):
                data[key] = {name: "Document processing failed." for name in data[key]}
            return data
        return None

    async def close(self):
        pass
