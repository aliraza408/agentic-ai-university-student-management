"""Every call to the backend goes through here. The frontend holds no rules of its own."""

import os

import httpx
import streamlit as st

# "localhost" is slow to resolve on Windows, so the address is used.
BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000")
TIMEOUT = 30
SLOW_TIMEOUT = 180  # answers written by Gemini, and rebuilding the policy index


class ApiError(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


def _message(response: httpx.Response) -> str:
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return f"The server could not complete that ({response.status_code})."
    if isinstance(detail, list):  # field errors from validation
        return "; ".join(f"{item['loc'][-1].replace('_', ' ').capitalize()}: {item['msg']}" for item in detail)
    return str(detail)


def request(method: str, path: str, *, json=None, params=None, timeout=TIMEOUT):
    token = st.session_state.get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = httpx.request(method, BASE_URL + path, json=json, params=params,
                                 headers=headers, timeout=timeout)
    except httpx.TimeoutException:
        raise ApiError("The server took too long to answer. Please try again.")
    except httpx.HTTPError:
        raise ApiError(f"The server at {BASE_URL} cannot be reached. Is the backend running?")
    if response.status_code == 401 and token:
        st.session_state.clear()
        st.session_state["login_notice"] = "Your session has ended. Please sign in again."
        st.rerun()
    if response.is_error:
        raise ApiError(_message(response), response.status_code)
    return response.json()


def get(path: str, **params):
    return request("GET", path, params={k: v for k, v in params.items() if v is not None} or None)


def post(path: str, json=None, timeout=TIMEOUT):
    return request("POST", path, json=json, timeout=timeout)


def put(path: str, json):
    return request("PUT", path, json=json)


def patch(path: str, json):
    return request("PATCH", path, json=json)
