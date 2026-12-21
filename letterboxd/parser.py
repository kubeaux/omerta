"""Lecture tolérante d'un CSV de films (format d'import/export de Letterboxd).

Les noms de colonnes sont reconnus sans tenir compte de la casse, des espaces ni de la
ponctuation (« Watched Date », « watched_date » et « WatchedDate » sont équivalents). Les
colonnes inconnues sont ignorées. Les noms exacts des exports Letterboxd n'ont pas pu être
vérifiés en ligne : en cas d'échec, l'erreur affiche les en-têtes trouvés.
"""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.utils import timezone

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000
MAX_TITLE = 300
MAX_REVIEW = 5000
MIN_YEAR, MAX_YEAR = 1880, 2100

ALIASES = {
    "title": {"title", "name", "filmtitle", "film"},
    "year": {"year", "releaseyear", "filmyear"},
    "rating": {"rating"},
    "rating10": {"rating10"},
    "watched_on": {"watcheddate", "datewatched"},
    "date": {"date"},
    "review": {"review"},
    "rewatch": {"rewatch"},
    "tmdb_id": {"tmdbid", "tmdb"},
}
TRUE_VALUES = {"yes", "true", "1", "y", "oui", "vrai", "x"}


class ParseError(Exception):
    pass


@dataclass
class ParsedFile:
    rows: list = field(default_factory=list)
    ignored: int = 0  # lignes vides ou sans titre
    headers: list = field(default_factory=list)


def _key(header):
    return re.sub(r"[^a-z0-9]", "", header.casefold())


def parse_year(value):
    value = (value or "").strip()
    if value.isdigit() and MIN_YEAR <= int(value) <= MAX_YEAR:
        return int(value)
    return None


def parse_tmdb_id(value):
    value = (value or "").strip()
    return int(value) if value.isdigit() and 0 < int(value) < 2**31 else None


def parse_rating(rating, rating10=""):
    """0,5 à 5 par demi-points ; à défaut, Rating10 (1 à 10) ramené sur 5. None si illisible."""
    try:
        if (rating or "").strip():
            value = Decimal(rating.strip().replace(",", "."))
            if Decimal("0.5") <= value <= 5 and (value * 2) % 1 == 0:
                return value.quantize(Decimal("0.1"))
            return None
        if (rating10 or "").strip():
            value = Decimal(rating10.strip().replace(",", "."))
            if 1 <= value <= 10:
                half_steps = int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                return (Decimal(half_steps) / 2).quantize(Decimal("0.1"))
    except InvalidOperation:
        return None
    return None


def parse_date(value):
    value = (value or "").strip()
    if not value:
        return None
    for candidate, fmt in ((value[:10], "%Y-%m-%d"), (value, "%d/%m/%Y")):
        try:
            return datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue
    return None


def parse(content, kind):
    if len(content) > MAX_BYTES:
        raise ParseError(f"Fichier trop gros (maximum {MAX_BYTES // (1024 * 1024)} Mo). Découpe-le en plusieurs fichiers.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ParseError("Le fichier doit être encodé en UTF-8.") from None

    reader = csv.reader(io.StringIO(text))
    try:
        headers = next(reader)
    except StopIteration:
        raise ParseError("Le fichier est vide.") from None

    columns = {}
    for index, header in enumerate(headers):
        key = _key(header)
        for name, aliases in ALIASES.items():
            if key in aliases and name not in columns:
                columns[name] = index
    if "title" not in columns:
        shown = ", ".join(h.strip() for h in headers[:12]) or "aucun"
        raise ParseError(f"Colonne du titre introuvable (« Title » ou « Name » attendue). En-têtes trouvés : {shown}.")

    def cell(row, name):
        index = columns.get(name)
        return row[index].strip() if index is not None and index < len(row) else ""

    result = ParsedFile(headers=[h.strip() for h in headers])
    today = timezone.localdate()
    try:
        for row in reader:
            title = cell(row, "title")[:MAX_TITLE]
            if not title:
                result.ignored += 1
                continue
            if len(result.rows) >= MAX_ROWS:
                raise ParseError(f"Trop de lignes (maximum {MAX_ROWS}). Découpe le fichier.")
            watched_on = parse_date(cell(row, "watched_on")) or parse_date(cell(row, "date"))
            if kind == "watched":
                watched_on = None  # « Date » de watched.csv / ratings.csv = date de saisie, pas de visionnage
            problem = ""
            if kind == "diary":
                if watched_on is None:
                    problem = "Date de visionnage manquante ou illisible."
                elif watched_on > today:
                    problem = "Date de visionnage dans le futur."
            result.rows.append(
                {
                    "line": reader.line_num,
                    "title": title,
                    "year": parse_year(cell(row, "year")),
                    "tmdb_id": parse_tmdb_id(cell(row, "tmdb_id")),
                    "rating": parse_rating(cell(row, "rating"), cell(row, "rating10")),
                    "watched_on": watched_on,
                    "review": cell(row, "review")[:MAX_REVIEW],
                    "rewatch": cell(row, "rewatch").casefold() in TRUE_VALUES,
                    "problem": problem,
                }
            )
    except csv.Error as exc:
        raise ParseError(f"CSV illisible à la ligne {reader.line_num} : {exc}") from None
    if not result.rows:
        raise ParseError("Aucune ligne exploitable dans ce fichier.")
    return result
