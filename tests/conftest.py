"""Shared pytest configuration and markers."""


def pytest_configure(config):
    config.addinivalue_line("markers", "llm: tests requiring a running Ollama instance")
