"""Sphinx configuration file for the Contacts REST API documentation."""

import os
import sys

# Add the project root to the path so autodoc can import the modules.
sys.path.insert(0, os.path.abspath(".."))

# ── Project information ──────────────────────────────────────────────────────

project = "Contacts REST API"
copyright = "2026, Contacts API Authors"
author = "Contacts API Authors"
release = "2.0.0"

# ── General configuration ────────────────────────────────────────────────────

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.viewcode",
    "sphinx.ext.napoleon",
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

autodoc_mock_imports = [
    "fastapi",
    "fastapi_mail",
    "sqlalchemy",
    "pydantic",
    "passlib",
    "jose",
    "cloudinary",
    "slowapi",
    "dotenv",
    "redis",
]

# ── HTML output ──────────────────────────────────────────────────────────────

html_theme = "sphinx_rtd_theme"
html_static_path = ["_static"]
