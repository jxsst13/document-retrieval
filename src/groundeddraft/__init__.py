"""Finds the passages of one document that answer a question, and drafts documents from them.

Each folder uses only those after it: web, consent_form, drafting, finding, models. settings.py reads settings.toml and builds the models
it names, and workspace.py keeps the documents.
"""
