"""Tests for multilingual story-thread digest DTOs."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from n2s_api import StoryThreadMultilangDigest


def test_digest_rejects_empty_labels() -> None:
    with pytest.raises(ValidationError, match="empty label"):
        StoryThreadMultilangDigest.model_validate(
            {
                "en": {"label": "", "summary": "Summary."},
                "fr": {"label": "Titre", "summary": "Résumé."},
                "de": {"label": "Titel", "summary": "Zusammenfassung."},
            }
        )


def test_digest_requires_all_language_fields() -> None:
    with pytest.raises(ValidationError):
        StoryThreadMultilangDigest.model_validate(
            {
                "de": {"label": "Titel", "summary": "Zusammenfassung."},
            }
        )


def test_digest_to_localizations_orders_product_languages() -> None:
    digest = StoryThreadMultilangDigest.model_validate(
        {
            "en": {"label": "Title", "summary": "Summary."},
            "fr": {"label": "Titre", "summary": "Résumé."},
            "de": {"label": "Titel", "summary": "Zusammenfassung."},
        }
    )
    assert [row.language for row in digest.to_localizations()] == ["en", "fr", "de"]
    assert digest.localizations[0].label == "Title"
