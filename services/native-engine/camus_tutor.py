"""Opt-in deployment wrapper; all native source and routes remain intact."""
from deeptutor.api.main import app
from workspace_route import install_workspace_route

def native_auth():
    from deeptutor.services import auth
    return auth

install_workspace_route(app,native_auth)
