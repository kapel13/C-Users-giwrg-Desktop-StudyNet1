"""Streamlit multi-page sub-modules (PR-UI-1).

Streamlit auto-discovers files in this directory and renders them as
multi-page navigation entries (alphabetical by filename prefix).
This `__init__.py` is empty by design — pages are NOT imported as Python
modules; Streamlit invokes each as a standalone script. The empty package
file exists so mypy + setuptools recognise the directory.

Page ordering convention: numeric prefix `N_<emoji>_<Title>.py` controls
sidebar nav order.
"""
