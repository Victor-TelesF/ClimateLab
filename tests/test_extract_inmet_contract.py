"""Nomes e coordenação independentes do defeito de leitura do CSV realista."""

import logging
from pathlib import Path
from unittest.mock import call, patch

import pandas as pd
import pytest
from pandas.errors import EmptyDataError, ParserError

import climatelab.etl.extract as extract_module
from climatelab.exceptions.inmet_exception import (
    EmptyInmetFileError,
    InvalidInmetCsvStructureError,
    InvalidInmetDateError,
    InvalidInmetDateRangeError,
    InvalidInmetFilenameError,
    InmetYearMismatchError,
)


@pytest.mark.parametrize("station_name", ["SAO PAULO - MIRANTE", "SAO_PAULO_MIRANTE", "SÃO PAULO"])
@pytest.mark.parametrize("region", ["N", "SE"])
def test_filename_accepts_station_names_and_regions(extractor, station_name, region):
    path = Path(f"INMET_{region}_SP_A702_{station_name}_01-01-2024_A_31-12-2024.CSV")
    assert extractor._validate_filename(path) == "A702_2024"


@pytest.mark.parametrize(
    "name",
    [
        "A002.CSV",
        "INMET_SE_SP__TEST_01-01-2024_A_31-12-2024.CSV",
        "INMET_SE_SP_702_TEST_01-01-2024_A_31-12-2024.CSV",
        "INMET_SE_SP_A70_TEST_01-01-2024_A_31-12-2024.CSV",
        "INMET_SE_SP_a702_TEST_01-01-2024_A_31-12-2024.CSV",
        "INMET_SE_SP_A702__01-01-2024_A_31-12-2024.CSV",
        "INMET_SE_SP_A702_TEST.CSV",
        "INMET_SE_SP_A702_TEST_01-01-2024_A_invalid.CSV",
        "OTHER_SE_SP_A702_TEST_01-01-2024_A_31-12-2024.CSV",
        "INMET_SE_SP_A702_TEST_01-01-2024_A_31-12-2024_extra.CSV",
    ],
)
def test_filename_rejects_malformed_names(extractor, name):
    with pytest.raises(InvalidInmetFilenameError, match="Nome"):
        extractor._validate_filename(Path(name))


@pytest.mark.parametrize(
    ("start", "end", "error"),
    [
        ("31-02-2024", "31-12-2024", InvalidInmetDateError),
        ("01-01-2024", "31-04-2024", InvalidInmetDateError),
        ("29-02-2023", "31-12-2024", InvalidInmetDateError),
        ("01-01-2024", "31-13-2024", InvalidInmetDateError),
        ("31-12-2024", "01-01-2024", InvalidInmetDateRangeError),
        ("01-01-2023", "31-12-2023", InmetYearMismatchError),
        ("01-01-2024", "01-01-2025", InmetYearMismatchError),
    ],
)
def test_filename_rejects_dates_and_wrong_end_year(extractor, start, end, error):
    path = Path(f"INMET_SE_SP_A702_TEST_{start}_A_{end}.CSV")
    with pytest.raises(error) as caught:
        extractor._validate_filename(path)
    assert path.name in str(caught.value)
    if error is InvalidInmetDateError:
        assert isinstance(caught.value.__cause__, ValueError)


@pytest.mark.parametrize(
    ("start", "end"),
    [("29-02-2024", "29-02-2024"), ("31-12-2023", "01-01-2024")],
)
def test_filename_accepts_leap_day_and_uses_end_year(extractor, start, end):
    # O contrato fornecido usa o ano final, sem exigir que os dois anos coincidam.
    path = Path(f"INMET_SE_SP_A702_TEST_{start}_A_{end}.CSV")
    assert extractor._validate_filename(path) == "A702_2024"


def test_paths_skip_each_name_error_and_continue_in_order(
    extractor_factory, write_inmet, caplog,
):
    first = write_inmet(station="A001")
    bad_names = [
        ("INMET_SE_SP_A002_BAD.CSV", InvalidInmetFilenameError),
        ("INMET_SE_SP_A003_TEST_31-02-2024_A_31-12-2024.CSV", InvalidInmetDateError),
        ("INMET_SE_SP_A004_TEST_31-12-2024_A_01-01-2024.CSV", InvalidInmetDateRangeError),
        ("INMET_SE_SP_A005_TEST_01-01-2023_A_31-12-2023.CSV", InmetYearMismatchError),
    ]
    for name, _ in bad_names:
        write_inmet(name=name)
    last = write_inmet(station="A006")
    caplog.set_level(logging.WARNING, logger=extract_module.__name__)
    extractor = extractor_factory(2024)
    with patch.object(extractor, "inmet_dataframe") as reader:
        assert list(extractor.inmet_paths()) == [("A001_2024", first), ("A006_2024", last)]
        reader.assert_not_called()
    assert len(caplog.records) == 4
    for (name, error), record in zip(bad_names, caplog.records, strict=True):
        message = record.getMessage()
        assert name in message and error.__name__ in message
        assert record.levelno == logging.WARNING


def test_only_rejected_names_end_without_no_files_error(extractor_factory, write_inmet, caplog):
    write_inmet(name="bad.CSV")
    write_inmet(name="also_bad.CSV")
    extractor = extractor_factory(2024)
    with patch.object(extractor, "inmet_dataframe") as reader:
        assert list(extractor.inmet_dataframes()) == []
        reader.assert_not_called()
    assert len(caplog.records) == 2


@pytest.mark.parametrize("error_type", [EmptyInmetFileError, InvalidInmetCsvStructureError])
def test_batch_coordination_is_lazy_and_keeps_return_order(
    extractor_factory, write_inmet, metadata_rows, columns, observation_rows, caplog, error_type,
):
    first = write_inmet(station="A001")
    bad = write_inmet(station="A002")
    last = write_inmet(station="A003")
    extractor = extractor_factory(2024)
    first_data = pd.DataFrame(observation_rows, columns=columns)
    last_data = first_data.iloc[:1].copy()
    first_metadata = pd.DataFrame(metadata_rows)
    last_metadata = first_metadata.copy()
    failure = error_type("falha de leitura sintética")
    # Aqui isolamos somente o coordenador; os testes de leitura usam pandas real.
    with patch.object(extractor, "inmet_dataframe", side_effect=[
        (first_data, first_metadata), failure, (last_data, last_metadata),
    ]) as reader:
        iterator = extractor.inmet_dataframes()
        reader.assert_not_called()
        result = next(iterator)
        assert result[:2] == ("A001_2024", first)
        assert result[2] is first_metadata and result[3] is first_data
        assert reader.call_args_list == [call(first)]
        result = next(iterator)
        assert result[:2] == ("A003_2024", last)
        assert result[2] is last_metadata and result[3] is last_data
        assert reader.call_args_list == [call(first), call(bad), call(last)]
        with pytest.raises(StopIteration):
            next(iterator)
    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert caplog.records[0].levelno == logging.WARNING
    assert bad.name in message and error_type.__name__ in message and str(failure) in message


def test_all_csv_read_failures_end_with_one_warning_each(extractor_factory, write_inmet, caplog):
    paths = [write_inmet(station="A001"), write_inmet(station="A002")]
    extractor = extractor_factory(2024)
    with patch.object(extractor, "inmet_dataframe", side_effect=[
        EmptyInmetFileError("vazio"), InvalidInmetCsvStructureError("estrutura inválida"),
    ]) as reader:
        assert list(extractor.inmet_dataframes()) == []
        assert reader.call_args_list == [call(path) for path in paths]
    assert len(caplog.records) == 2
    for path, record in zip(paths, caplog.records, strict=True):
        assert path.name in record.getMessage()
        assert record.levelno == logging.WARNING


@pytest.mark.parametrize(
    ("parser_error", "expected"),
    [(EmptyDataError, EmptyInmetFileError), (ParserError, InvalidInmetCsvStructureError)],
)
def test_read_errors_are_translated_to_domain_errors(extractor, monkeypatch, parser_error, expected):
    error = parser_error("parser failure")
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(extract_module, "read_csv", fail)
    with pytest.raises(expected) as caught:
        extractor.inmet_dataframe(Path("source.CSV"))
    assert "source.CSV" in str(caught.value)
    if parser_error is ParserError:
        assert caught.value.__cause__ is error


def test_batch_does_not_hide_programming_errors(extractor_factory, write_inmet):
    write_inmet()
    extractor = extractor_factory(2024)
    error = RuntimeError("unexpected programming error")
    with patch.object(extractor, "inmet_dataframe", side_effect=error):
        with pytest.raises(RuntimeError) as caught:
            next(extractor.inmet_dataframes())
    assert caught.value is error
