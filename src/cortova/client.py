"""Cortova CRM API client.

    pip install cortova

    from cortova import Cortova
    ctv = Cortova(api_key="ctv_...")
    for company in ctv.companies.iter():
        print(company["name"])

The client is a thin wrapper over httpx with cursor-pagination helpers.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Iterator, Optional

import httpx


@dataclass
class Page:
    count: int
    items: list[dict]
    next_cursor: Optional[str]


class CortovaError(Exception):
    def __init__(self, status: int, body: Any, message: str):
        super().__init__(message)
        self.status = status
        self.body = body


class Cortova:
    def __init__(self, api_key: str | None = None, base_url: str = "https://app.cortova.ai/api/v1",
                 timeout: float = 30.0, http: httpx.Client | None = None):
        api_key = api_key or os.environ.get("CORTOVA_KEY")
        if not api_key:
            raise ValueError("Cortova: api_key is required (or set CORTOVA_KEY).")
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._http = http or httpx.Client(timeout=timeout, headers={
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": "cortova-py/0.1.0",
        })
        self.companies     = _CompaniesResource(self)
        self.leads         = _LeadsResource(self)
        self.opportunities = _OpportunitiesResource(self)
        self.activities    = _ActivitiesResource(self)
        self.tasks         = _TasksResource(self)
        self.pipelines     = _PipelinesResource(self)

    # ---- low-level ----

    def _request(self, method: str, path: str, json: Any = None, params: dict | None = None) -> Any:
        clean = {k: v for k, v in (params or {}).items() if v is not None}
        r = self._http.request(method, self._base_url + path, json=json, params=clean)
        try: body = r.json() if r.text else None
        except Exception: body = r.text
        if r.is_error:
            raise CortovaError(r.status_code, body, f"Cortova API {r.status_code} {method} {path}")
        return body

    def _iter(self, path: str, params: dict | None = None) -> Iterator[dict]:
        cursor: Optional[str] = None
        params = dict(params or {})
        while True:
            params["after"] = cursor
            params["limit"] = 200
            page = self._request("GET", path, params=params)
            for item in page.get("items", []):
                yield item
            cursor = page.get("nextCursor")
            if not cursor: return

    def close(self): self._http.close()
    def __enter__(self): return self
    def __exit__(self, *_): self.close()


# ---- resource classes ----

class _BaseResource:
    def __init__(self, client: Cortova):
        self._c = client

    def _page(self, body: dict) -> Page:
        return Page(count=body.get("count", 0), items=body.get("items", []), next_cursor=body.get("nextCursor"))


class _CompaniesResource(_BaseResource):
    def list(self, after: str | None = None, limit: int | None = None) -> Page:
        return self._page(self._c._request("GET", "/companies", params={"after": after, "limit": limit}))
    def get(self, id: str) -> dict: return self._c._request("GET", f"/companies/{id}")
    def create(self, **fields) -> dict: return self._c._request("POST", "/companies", json=fields)
    def iter(self) -> Iterator[dict]: return self._c._iter("/companies")

    def contacts(self, company_id: str, after: str | None = None, limit: int | None = None) -> Page:
        return self._page(self._c._request("GET", f"/companies/{company_id}/contacts",
                                            params={"after": after, "limit": limit}))
    def iter_contacts(self, company_id: str) -> Iterator[dict]:
        return self._c._iter(f"/companies/{company_id}/contacts")


class _LeadsResource(_BaseResource):
    def list(self, after: str | None = None, limit: int | None = None) -> Page:
        return self._page(self._c._request("GET", "/leads", params={"after": after, "limit": limit}))
    def get(self, id: str) -> dict: return self._c._request("GET", f"/leads/{id}")
    def create(self, **fields) -> dict: return self._c._request("POST", "/leads", json=fields)
    def iter(self) -> Iterator[dict]: return self._c._iter("/leads")


class _OpportunitiesResource(_BaseResource):
    def list(self, status: str | None = None, after: str | None = None, limit: int | None = None) -> Page:
        return self._page(self._c._request("GET", "/opportunities",
                                            params={"status": status, "after": after, "limit": limit}))
    def get(self, id: str) -> dict: return self._c._request("GET", f"/opportunities/{id}")
    def iter(self, status: str | None = None) -> Iterator[dict]:
        return self._c._iter("/opportunities", {"status": status})


class _ActivitiesResource(_BaseResource):
    def list(self, after: str | None = None, limit: int | None = None) -> Page:
        return self._page(self._c._request("GET", "/activities", params={"after": after, "limit": limit}))
    def iter(self) -> Iterator[dict]: return self._c._iter("/activities")


class _TasksResource(_BaseResource):
    def list(self, active_only: bool | None = None, after: str | None = None, limit: int | None = None) -> Page:
        return self._page(self._c._request("GET", "/tasks", params={
            "activeOnly": None if active_only is None else str(active_only).lower(),
            "after": after, "limit": limit,
        }))
    def get(self, id: str) -> dict: return self._c._request("GET", f"/tasks/{id}")
    def iter(self, active_only: bool | None = None) -> Iterator[dict]:
        return self._c._iter("/tasks", {"activeOnly": None if active_only is None else str(active_only).lower()})


class _PipelinesResource(_BaseResource):
    def list(self, after: str | None = None, limit: int | None = None) -> Page:
        return self._page(self._c._request("GET", "/pipelines", params={"after": after, "limit": limit}))
    def get(self, id: str) -> dict: return self._c._request("GET", f"/pipelines/{id}")
    def iter(self) -> Iterator[dict]: return self._c._iter("/pipelines")
