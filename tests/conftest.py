"""Offline unit/API tests must not contact deployed services or paid providers."""

import socket

import pytest


@pytest.fixture(autouse=True)
def prevent_external_connections(request, monkeypatch):
    if "/integration/" in str(request.fspath):
        return
    original = socket.socket.connect

    def connect(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            raise AssertionError("Offline test attempted a real network connection; mock this dependency")
        return original(sock, address)

    monkeypatch.setattr(socket.socket, "connect", connect)
