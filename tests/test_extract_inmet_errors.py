"""Erros de estrutura do CSV e continuidade do lote."""

import logging
import re
from unittest.mock import patch

import pytest

from climatelab.exceptions.inmet_exception import (
    EmptyInmetFileError,
    InvalidInmetCsvStructureError,
    InmetYearMismatchError,
)


@pytest.fixture
def batch_log(caplog):
    caplog.set_level(logging.DEBUG)
    return caplog


def assert_file_failure(log, path, reason):
    messages = []
    for record in log.records:
        message = record.getMessage()
        if record.exc_info:
            message = f"{message} {record.exc_info[1]}"
        if path.name in message and record.levelno >= logging.WARNING:
            messages.append(message.replace(path.name, ""))

    assert len(messages) == 1, log.text
    assert any(re.search(reason, message, re.IGNORECASE) for message in messages), (
        f"Esperado diagnóstico com {path.name!r} e motivo compatível com {reason!r}. "
        f"Registros capturados: {log.text!r}"
    )


def test_rejects_empty_file(extractor, write_inmet):
    path = write_inmet()
    path.write_bytes(b"")
    with pytest.raises(EmptyInmetFileError, match=re.escape(path.name)):
        extractor.read_inmet_csv(path)


def test_rejects_truncated_metadata(extractor, write_inmet, metadata_rows):
    path = write_inmet(metadata=metadata_rows[:-1])
    with pytest.raises(InvalidInmetCsvStructureError):
        extractor.read_inmet_csv(path)


@pytest.mark.parametrize("metadata_count", [0, 7, 8])
def test_metadata_without_table_is_empty(extractor, write_inmet, metadata_rows, metadata_count):
    path = write_inmet(metadata=metadata_rows[:metadata_count], header=[], rows=[])
    with pytest.raises(EmptyInmetFileError):
        extractor.read_inmet_csv(path)


def test_header_without_measurements_is_empty(extractor, write_inmet):
    with pytest.raises(EmptyInmetFileError):
        extractor.read_inmet_csv(write_inmet(rows=[]))


def test_rejects_extra_metadata_line(extractor, write_inmet, metadata_rows):
    path = write_inmet(metadata=[*metadata_rows, ["UNEXPECTED:", "extra"]])
    with pytest.raises(InvalidInmetCsvStructureError):
        extractor.read_inmet_csv(path)


@pytest.mark.parametrize(
    "replacement",
    [
        pytest.param(["UNEXPECTED:", "-23,496294"], id="missing_key"),
        pytest.param(["LONGITUDE:", "-23,496294"], id="duplicate_key"),
        pytest.param(["LATITUDE:"], id="missing_field"),
        pytest.param(["LATITUDE:", "-23,496294", "extra"], id="extra_field"),
    ],
)
def test_preserves_nonempty_metadata_records(extractor, write_inmet, metadata_rows, replacement):
    metadata_rows[4] = replacement
    metadata, _, _ = extractor.read_inmet_csv(write_inmet(metadata=metadata_rows))
    assert metadata == metadata_rows


def test_rejects_missing_observation_header(extractor, write_inmet):
    path = write_inmet()
    metadata_only = "\n".join(path.read_text(encoding="latin1").splitlines()[:8])
    path.write_text(metadata_only + "\n", encoding="latin1")
    with pytest.raises(EmptyInmetFileError):
        extractor.read_inmet_csv(path)


@pytest.mark.parametrize(
    "problem",
    ["missing_column", "missing_time_column", "mixed_time_labels", "extra_column"],
)
def test_rejects_invalid_observation_header(
    extractor, write_inmet, columns, observation_rows, problem,
):
    if problem == "missing_column":
        columns.pop(7)
        for row in observation_rows:
            row.pop(7)
    elif problem == "missing_time_column":
        columns[1] = "UNKNOWN TEMPORAL FIELD"
    elif problem == "mixed_time_labels":
        columns[0] = "DATA (YYYY-MM-DD)"
    else:
        columns.insert(-1, "EXTRA MEASUREMENT")
        for row in observation_rows:
            row.insert(-1, "1")
    path = write_inmet(header=columns, rows=observation_rows)
    with pytest.raises(InvalidInmetCsvStructureError):
        extractor.read_inmet_csv(path)


def test_rejects_wrong_delimiter(extractor, write_inmet):
    path = write_inmet(delimiter=",")
    with pytest.raises(InvalidInmetCsvStructureError):
        extractor.read_inmet_csv(path)


def test_preserves_repeated_measurement_labels(extractor, write_inmet, columns):
    columns[3] = columns[2]
    _, header, _ = extractor.read_inmet_csv(write_inmet(header=columns))
    assert header == columns


def test_preserves_value_in_trailing_unnamed_column(
    extractor, write_inmet, observation_rows,
):
    observation_rows[0][-1] = "42"
    _, _, observations = extractor.read_inmet_csv(write_inmet(rows=observation_rows))
    assert observations == observation_rows


@pytest.mark.parametrize("problem", ["too_many_fields", "too_few_fields"])
def test_rejects_inconsistent_observation_width(
    extractor, write_inmet, observation_rows, problem,
):
    if problem == "too_many_fields":
        observation_rows[1].append("unexpected")
    else:
        observation_rows[1].pop(-2)
    path = write_inmet(rows=observation_rows)
    with pytest.raises(InvalidInmetCsvStructureError):
        extractor.read_inmet_csv(path)


@pytest.mark.parametrize(
    ("problem", "error_type", "reason"),
    [
        ("row_width", InvalidInmetCsvStructureError, r"campo"),
        ("metadata", EmptyInmetFileError, r"metadados incompletos"),
    ],
)
def test_batch_continues_after_malformed_csv(
    extractor_factory, write_inmet, observation_rows, metadata_rows, batch_log,
    problem, error_type, reason,
):
    last = write_inmet(station="A003", rows=observation_rows[:1])
    first = write_inmet(station="A001")
    if problem == "row_width":
        observation_rows[1].append("unexpected")
    else:
        metadata_rows[4] = []
    metadata_rows[3][1] = "A002"
    corrupt = write_inmet(station="A002", rows=observation_rows, metadata=metadata_rows)
    extractor = extractor_factory(2024)

    results = [
        (identifier, path, [row[1] for row in observations])
        for identifier, path, _, _, observations in extractor.iter_file_records()
    ]

    assert results == [
        ("A001_2024", first, ["0000 UTC", "0100 UTC"]),
        ("A003_2024", last, ["0000 UTC"]),
    ]
    assert_file_failure(batch_log, corrupt, error_type.__name__)
    assert_file_failure(batch_log, corrupt, reason)


def test_batch_with_only_invalid_files_reports_each_failure(
    extractor_factory, write_inmet, batch_log,
):
    empty = write_inmet(station="A001")
    empty.write_bytes(b"")
    wrong_delimiter = write_inmet(station="A002", delimiter=",")

    assert list(extractor_factory(2024).iter_file_records()) == []

    assert_file_failure(batch_log, empty, r"metadados incompletos")
    assert_file_failure(
        batch_log, wrong_delimiter, r"InvalidInmetCsvStructureError"
    )
    assert_file_failure(
        batch_log, wrong_delimiter, r"delimit|separador|separator|cabeçalho|header|colun|column"
    )


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("A002.CSV", id="short_name"),
        pytest.param(
            "INMET_SE_RJ__TEST_01-01-2024_A_31-12-2024.CSV", id="missing_station"
        ),
        pytest.param("INMET_SE_SP_A002_TEST.CSV", id="missing_year"),
        pytest.param(
            "INMET_SE_SP_A002_TEST_01-01-2024_A_invalid.CSV", id="invalid_year"
        ),
    ],
)
def test_batch_continues_after_malformed_filename(
    extractor_factory, write_inmet, batch_log, name,
):
    invalid = write_inmet(station="A002", name=name)
    valid = write_inmet(station="A003")
    results = list(extractor_factory(2024).iter_file_records())

    assert [(identifier, path) for identifier, path, _, _, _ in results] == [
        ("A003_2024", valid),
    ]
    assert_file_failure(
        batch_log, invalid, r"nome|file\s*name|estaç[aã]o|station|identific|padr[aã]o|ano|year"
    )


def test_batch_rejects_filename_year_different_from_requested_year(
    extractor_factory, write_inmet, batch_log,
):
    valid = write_inmet(station="A003")
    misplaced = write_inmet(year=2023, station="A002")
    misplaced = misplaced.rename(valid.parent / misplaced.name)

    results = list(extractor_factory(2024).iter_file_records())

    assert [(identifier, path) for identifier, path, _, _, _ in results] == [
        ("A003_2024", valid),
    ]
    assert_file_failure(batch_log, misplaced, rf"\b{InmetYearMismatchError.__name__}\b")


def test_batch_preserves_distinct_files_with_same_station_year(
    extractor_factory, write_inmet, observation_rows, batch_log,
):
    # O identificador não é uma chave de deduplicação na camada Extract.
    first = write_inmet(
        station="A001", name="INMET_SE_SP_A001_TEST_01-01-2024_A_30-06-2024.CSV"
    )
    other = write_inmet(
        station="A001", name="INMET_SE_SP_A001_TEST_01-07-2024_A_31-12-2024.CSV",
        rows=[["2024/07/01", *observation_rows[1][1:]]],
    )
    unrelated = write_inmet(station="A002")
    results = list(extractor_factory(2024).iter_file_records())
    assert [(identifier, path) for identifier, path, _, _, _ in results] == [
        ("A001_2024", first), ("A001_2024", other), ("A002_2024", unrelated),
    ]
    assert results[0][4] == observation_rows
    assert results[1][4] == [["2024/07/01", *observation_rows[1][1:]]]
    assert not batch_log.records


@pytest.mark.parametrize(
    "expected_error",
    [
        pytest.param(FileNotFoundError, id="missing_year"),
        pytest.param(NotADirectoryError, id="year_is_a_file"),
    ],
)
def test_constructor_rejects_invalid_year_directory(extractor_factory, inmet_root, expected_error):
    if expected_error is NotADirectoryError:
        (inmet_root / "2024").write_text("not a directory")

    with pytest.raises(expected_error):
        extractor_factory(2024)


def test_batch_reads_on_demand_when_skipping_invalid_file(
    extractor_factory, write_inmet, batch_log,
):
    first = write_inmet(station="A001")
    empty = write_inmet(station="A002")
    empty.write_bytes(b"")
    last = write_inmet(station="A003")
    extractor = extractor_factory(2024)

    with patch.object(extractor, "read_inmet_csv", wraps=extractor.read_inmet_csv) as read:
        iterator = extractor.iter_file_records()
        read.assert_not_called()
        assert next(iterator)[:2] == ("A001_2024", first)
        read.assert_called_once_with(first)

        assert next(iterator)[:2] == ("A003_2024", last)
        assert read.call_args.args == (last,)
        assert_file_failure(batch_log, empty, r"metadados incompletos")
        with pytest.raises(StopIteration):
            next(iterator)
