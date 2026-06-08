import os
import sys

sys.path.insert(0, os.path.abspath(".."))

project = "Contacts API (ДЗ #14)"
copyright = "2026"
author = "Student"
release = "1.0.0"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.viewcode",
    "sphinx.ext.napoleon",
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

language = "uk"
html_theme = "alabaster"
html_static_path = ["_static"]

autodoc_member_order = "bysource"
napoleon_google_docstring = True
